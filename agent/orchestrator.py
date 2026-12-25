import re
import json
import ast
import time
import asyncio
from typing import Dict, Any, List, Optional, AsyncGenerator

from config import MODELS_DIR
from database import db
from agent.prompts import AGENT_SYSTEM_PROMPT
from agent.skills import skill_registry
from agent.llm_client import llm_manager
from tools.safety_guard import safety_guard
from tools.web_search import web_searcher
from tools.browser_agent import browser_agent
from tools.desktop_agent import desktop_agent
from tools.document_processor import doc_processor
from tools.code_sandbox import sandbox
from learning import COURSE_CATEGORIES, PROVIDERS, discover_course_pages

_CREDENTIAL_FIELD = re.compile(
    r'''(?ix)\b(?P<label>password|passcode|username|user\s*name|email)\s*(?:is|=|:)\s*(?:"(?P<double>[^"]+)"|'(?P<single>[^']+)'|(?P<bare>[^\s,;]+))'''
)


def extract_task_credentials(message: str) -> tuple[str, Dict[str, str]]:
    """Remove explicitly labeled credentials from text before it reaches the model or DB."""
    credentials: Dict[str, str] = {}

    def replace(match: re.Match[str]) -> str:
        label = re.sub(r"\s+", "", match.group("label")).lower()
        key = "username" if label in {"username", "email"} else "password"
        value = match.group("double") or match.group("single") or match.group("bare") or ""
        credentials[key] = value
        return f"{match.group('label')}=[provided securely for this task]"

    return _CREDENTIAL_FIELD.sub(replace, message), credentials

class AgentOrchestrator:
    def __init__(self):
        self.max_steps = 8

    def route_model(self, user_prompt: str) -> str:
        """
        Dynamically routes between models based on task requirements:
        - Coding, math, syntax, algorithms -> qwen2.5-coder-3b-instruct-q4_k_m.gguf
        - General, research, and creative -> dolphin3.0-qwen2.5-3b-q4_k_m.gguf
        """
        lower = user_prompt.lower()
        coder_keywords = [
            "code", "def ", "class ", "function", "script", "algorithm",
            "execute_sandbox_code", "debug", "syntax", "refactor", "regex",
            "sql query", "sandbox", "compile error", "runtime error", "source code"
        ]
        is_coding = any(k in lower for k in coder_keywords)
        available = llm_manager.list_available_models()

        if is_coding and "qwen2.5-coder-3b-instruct-q4_k_m.gguf" in available:
            return "qwen2.5-coder-3b-instruct-q4_k_m.gguf"
        elif "dolphin3.0-qwen2.5-3b-q4_k_m.gguf" in available:
            return "dolphin3.0-qwen2.5-3b-q4_k_m.gguf"
        elif available:
            return available[0]
        return llm_manager.active_model_name

    def parse_tool_call(self, text: str) -> Optional[Dict[str, Any]]:
        """Extracts JSON tool call block from LLM output if present."""
        decoder = json.JSONDecoder()
        for match in re.finditer(r"\{\s*\"(?:thought|tool)\"", text):
            try:
                parsed, _ = decoder.raw_decode(text[match.start():])
                if isinstance(parsed, dict) and "tool" in parsed:
                    return self._normalize_tool_call(parsed)
            except (json.JSONDecodeError, TypeError):
                continue
        return None

    @staticmethod
    def _normalize_tool_call(parsed: Dict[str, Any]) -> Dict[str, Any]:
        """Normalize a model's function-style tool string without executing it."""
        raw_tool = str(parsed.get("tool", "")).strip()
        match = re.fullmatch(r"/?([a-zA-Z_][a-zA-Z0-9_]*)\s*(?:\((.*)\))?", raw_tool, re.S)
        if not match:
            return parsed

        name, argument_text = match.group(1), match.group(2)
        parameters = parsed.get("parameters")
        if not isinstance(parameters, dict):
            parameters = {}
        if argument_text and not parameters:
            try:
                call = ast.parse(f"_tool({argument_text})", mode="eval").body
                if isinstance(call, ast.Call):
                    for keyword in call.keywords:
                        if keyword.arg:
                            parameters[keyword.arg] = ast.literal_eval(keyword.value)
                    positional = {
                        "web_search": ["query", "max_results"],
                        "scrape_url": ["url"],
                        "research_topic": ["query", "max_sources"],
                        "browser_navigate": ["url"],
                        "browser_click": ["target"],
                        "browser_fill": ["target", "text"],
                    }.get(name, [])
                    for index, value in enumerate(call.args):
                        if index < len(positional):
                            parameters.setdefault(positional[index], ast.literal_eval(value))
            except (SyntaxError, ValueError, TypeError):
                pass
        parsed["tool"] = name
        parsed["parameters"] = parameters
        return parsed

    async def execute_tool(
        self,
        tool_name: str,
        parameters: Dict[str, Any],
        approval_callback: Any = None,
        credential_values: Optional[Dict[str, str]] = None,
        stop_event: Any = None,
    ) -> Dict[str, Any]:
        """Dispatches tool execution with safety checks and logging."""
        start_t = time.time()
        parameters = dict(parameters)
        if tool_name in {"desktop_click", "desktop_type", "desktop_hotkey"}:
            try:
                active_window = desktop_agent.get_active_window()
                parameters["active_window_title"] = active_window.get("title", "") if active_window.get("success") else ""
            except Exception:
                parameters["active_window_title"] = ""
        audit_parameters = safety_guard.redact_parameters(tool_name, parameters)
        requires_approval, reason = safety_guard.requires_approval(tool_name, parameters)
        if requires_approval:
            approved = bool(approval_callback and await approval_callback(tool_name, parameters))
            if approved:
                reason = None
        if requires_approval and not approved:
            res = {"success": False, "error": f"Approval denied or unavailable: {reason}", "requires_approval": True}
            approval_id = f"appr_{int(time.time()*1000)}"
            if not approval_callback:
                db.create_pending_approval(approval_id, "active_task", "consequential_action", tool_name, reason, audit_parameters)
            db.log_action("tool_call_blocked", tool_name, audit_parameters, res, "APPROVAL_REQUIRED", 0.0)
            return res

        if tool_name == "browser_fill":
            text = str(parameters.get("text", ""))
            credential_match = re.fullmatch(r"\{\{credential:(username|password)\}\}", text.strip(), re.I)
            if credential_match:
                field = credential_match.group(1).lower()
                secret = (credential_values or {}).get(field)
                if not secret:
                    return {"success": False, "error": f"No task-only {field} was provided. Ask the user to provide it in a labeled field or use an authenticated session.", "verified": False}
                parameters["text"] = secret

        try:
            if tool_name == "web_search":
                q = parameters.get("query", "")
                n = int(parameters.get("max_results", 5))
                res = web_searcher.search(q, max_results=n)

            elif tool_name == "scrape_url":
                url = parameters.get("url", "")
                res = web_searcher.scrape_url(url)

            elif tool_name == "research_topic":
                q = parameters.get("query", "")
                n = int(parameters.get("max_sources", 3))
                res = web_searcher.research_topic(q, max_sources=n)

            elif tool_name == "browser_navigate":
                url = parameters.get("url", "")
                res = await browser_agent.navigate(url)

            elif tool_name == "browser_click":
                target = parameters.get("target", "")
                res = await browser_agent.click(target)

            elif tool_name == "browser_fill":
                target = parameters.get("target", "")
                val = parameters.get("text", "")
                res = await browser_agent.fill(target, val)

            elif tool_name == "browser_screenshot":
                fn = parameters.get("filename", "browser_shot.png")
                res = await browser_agent.take_screenshot(fn)

            elif tool_name == "browser_get_dom":
                res = await browser_agent.get_interactive_dom()

            elif tool_name == "browser_scroll":
                direction = str(parameters.get("direction", "down"))
                amount = int(parameters.get("amount", 500))
                res = await browser_agent.scroll(direction=direction, amount=amount)

            elif tool_name == "screen_capture":
                fn = parameters.get("filename", "screen.png")
                res = desktop_agent.capture_screen(fn)

            elif tool_name == "screen_ocr":
                res = desktop_agent.inspect_screen_ocr()

            elif tool_name == "desktop_click":
                x = int(parameters.get("x", 0))
                y = int(parameters.get("y", 0))
                dc = bool(parameters.get("double_click", False))
                res = desktop_agent.click_coordinate(x, y, double_click=dc)

            elif tool_name == "desktop_type":
                text = parameters.get("text", "")
                enter = bool(parameters.get("press_enter", False))
                res = desktop_agent.type_text(text, press_enter=enter)

            elif tool_name == "desktop_hotkey":
                keys = parameters.get("keys", [])
                res = desktop_agent.hotkey(keys)

            elif tool_name == "get_active_window":
                res = desktop_agent.get_active_window()

            elif tool_name == "read_document":
                fp = parameters.get("file_path", "")
                res = doc_processor.read_document(fp)

            elif tool_name == "create_document":
                fp = parameters.get("file_path", "")
                cnt = parameters.get("content", "")
                res = doc_processor.create_document(fp, cnt)

            elif tool_name == "generate_spreadsheet":
                fp = parameters.get("file_path", "data/output.xlsx")
                sheets = parameters.get("sheets_data", [])
                title = parameters.get("title", "")
                res = doc_processor.generate_spreadsheet(fp, sheets, title)

            elif tool_name == "generate_presentation":
                fp = parameters.get("file_path", "data/presentation.pptx")
                slides = parameters.get("slides_data", [])
                title = parameters.get("title", "Presentation")
                res = doc_processor.generate_presentation(fp, slides, title)

            elif tool_name == "generate_report":
                fp = parameters.get("file_path", "data/report.docx")
                title = parameters.get("title", "Report")
                sections = parameters.get("sections", [])
                res = doc_processor.generate_report(fp, title, sections)

            elif tool_name == "execute_sandbox_code":
                lang = parameters.get("language", "python")
                code = parameters.get("code", "")
                t_sec = int(parameters.get("timeout_seconds", 15))
                res = sandbox.execute_code(lang, code, timeout_seconds=t_sec)

            elif tool_name == "store_fact":
                cat = parameters.get("category", "general")
                k = parameters.get("key", "")
                v = parameters.get("value", "")
                db.store_fact(cat, k, v)
                res = {"success": True, "stored": f"{cat}/{k}"}

            elif tool_name == "list_memory":
                res = {"success": True, "facts": db.get_all_facts()}

            elif tool_name == "learning_discover_courses":
                query = str(parameters.get("query", "")).strip()[:300]
                provider = str(parameters.get("provider", "All websites (issuer to verify)"))
                if not query:
                    res = {"success": False, "error": "A course subject or sector is required."}
                else:
                    res = await discover_course_pages(query, provider, browser_agent, stop_event, max_results=4)

            elif tool_name == "learning_list_courses":
                category = str(parameters.get("category", ""))
                if category and category not in COURSE_CATEGORIES:
                    res = {"success": False, "error": "Unknown course category."}
                else:
                    courses = db.list_learning_courses(category=category)[:30]
                    res = {"success": True, "courses": [{
                        "id": c["id"], "course_name": c["course_name"], "provider": c["provider"],
                        "issuer_status": c.get("issuer_status", "not_verified"), "official_url": c["official_url"],
                        "category": c["category"], "progress_percent": c["progress_percent"],
                        "status": c["status"], "learning_free": c["learning_free"],
                        "enrollment_free": c["enrollment_free"], "assessment_free": c["assessment_free"],
                        "certificate_cost": c["certificate_cost"],
                    } for c in courses]}

            elif tool_name == "learning_update_progress":
                try:
                    course_id = int(parameters.get("course_id"))
                    progress = int(parameters.get("progress_percent"))
                except (TypeError, ValueError):
                    res = {"success": False, "error": "Provide a numeric course_id and progress_percent."}
                else:
                    course = db.get_learning_course(course_id)
                    status = str(parameters.get("status", "in_progress"))
                    if not course:
                        res = {"success": False, "error": "Course not found in the local tracker."}
                    elif course["status"] == "completed":
                        res = {"success": False, "error": "Completion is self-confirmed in the Learning dashboard and cannot be changed by the agent."}
                    elif not 0 <= progress <= 99 or status not in {"planned", "in_progress", "on_hold"}:
                        res = {"success": False, "error": "Progress must be 0–99 and status must be planned, in_progress, or on_hold."}
                    else:
                        updated = db.update_learning_course(course_id, {"progress_percent": progress, "status": status})
                        res = {"success": True, "course_id": course_id, "progress_percent": updated["progress_percent"], "status": updated["status"], "self_reported": True}
                        db.log_action("learning_progress_updated", "agent", {"course_id": course_id, "progress_percent": progress, "status": status}, {"success": True}, "SUCCESS")

            else:
                res = {"success": False, "error": f"Unknown tool: {tool_name}"}

            dur = (time.time() - start_t) * 1000.0
            db.log_action("tool_call", tool_name, audit_parameters, res, "SUCCESS" if res.get("success", True) else "FAILURE", dur)
            return res

        except Exception as e:
            dur = (time.time() - start_t) * 1000.0
            res = {"success": False, "error": str(e)}
            db.log_action("tool_call_error", tool_name, audit_parameters, res, "ERROR", dur)
            return res

    async def run_agent_loop(
        self,
        session_id: str,
        user_message: str,
        task_id: Optional[str] = None,
        approval_callback: Any = None,
        stop_event: Any = None
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Runs the autonomous agent reasoning loop with step verification and state checkpointing.
        """
        if not task_id:
            task_id = f"task_{session_id}_{int(time.time())}"

        yield {"type": "start", "session_id": session_id, "task_id": task_id}

        if stop_event and stop_event.is_set():
            yield {"type": "error", "error": "Operation aborted: Emergency stop is active"}
            return

        safe_user_message, credential_values = extract_task_credentials(user_message)
        active_skills = skill_registry.select(safe_user_message)
        allowed_tools = skill_registry.allowed_tools(active_skills)
        if active_skills:
            yield {"type": "skills_activated", "skills": [s.public_info() for s in active_skills]}

        # 1. Check Model Routing
        target_model = self.route_model(safe_user_message)
        if target_model != llm_manager.active_model_name:
            yield {"type": "model_routing", "model": target_model, "reason": "Optimized model routed for task domain"}
            llm_manager.switch_model(target_model)

        # 2. Store user message in DB
        db.add_message(session_id, "user", safe_user_message)

        # 3. Build conversation and task context
        past_msgs = db.get_messages(session_id, limit=12)
        facts = db.get_all_facts()
        memory_str = "\n".join([f"- [{f['category']}] {f['key']}: {f['value']}" for f in facts]) if facts else "None"

        active_names = ", ".join(f"/{s.name}" for s in active_skills) or "none"
        tool_scope = ("Preferred tools for the activated skills: " + ", ".join(sorted(allowed_tools)) + ". Use another system-listed tool when the objective needs it; the app's permission checks still apply.") if active_skills else "Use only tools listed in the system prompt and needed for the task."
        skill_content = skill_registry.skill_instructions(active_skills)
        credential_note = (
            "The user supplied task-only login credentials. Never ask for or repeat their values. "
            "When filling a browser username/email field, use text exactly {{credential:username}}; "
            "for a password field use text exactly {{credential:password}}. The app inserts the value "
            "only after its approval check. These values exist only in this task's memory and are not saved."
            if credential_values else
            "No task-only credentials were supplied. Use an existing authenticated browser session if available; otherwise direct the user to Learning & Certificates secure fields. Never ask for a password in ordinary chat."
        )
        sys_content = (
            f"{AGENT_SYSTEM_PROMPT}\n\nAvailable Skill Catalog:\n{skill_registry.catalog_prompt()}"
            f"\n\nActivated skills for this task ({active_names}):\n{skill_content}"
            f"\n\nTool scope: {tool_scope}"
            f"\n\nCredential handling: {credential_note}"
            f"\n\nStored Long-Term Memory Facts:\n{memory_str}\n\nCurrent Task ID: {task_id}"
        )

        llm_messages = [{"role": "system", "content": sys_content}]
        for m in past_msgs:
            content = m["content"]
            if m["role"] == "user":
                content, _ = extract_task_credentials(content)
            llm_messages.append({"role": m["role"], "content": content})
        llm_messages[-1] = {"role": "user", "content": safe_user_message}

        current_step = 0
        final_answer = ""
        action_history = []

        # Checkpoint initial task state
        db.save_task_state(
            task_id=task_id,
            session_id=session_id,
            objective=safe_user_message,
            status="in_progress",
            step_index=0,
            max_steps=self.max_steps,
            history=action_history
        )

        # Certification requests begin with a current visible-browser search.
        # No course can move to enrollment until the user has reviewed the evidence and plan.
        certification_task = any(skill.name == "certification" for skill in active_skills)
        has_research_evidence = False
        certification_sources: List[Dict[str, Any]] = []
        if certification_task:
            lower_request = safe_user_message.casefold()
            requested_provider = next(
                (p["name"] for p in PROVIDERS if p["name"].casefold() in lower_request or p["name"].split()[0].casefold() in lower_request),
                "All websites (issuer to verify)",
            )
            research_params = {"query": safe_user_message[:300], "provider": requested_provider}
            yield {"type": "tool_call", "tool": "learning_discover_courses", "parameters": research_params}
            research_result = await self.execute_tool(
                "learning_discover_courses", research_params,
                approval_callback=approval_callback, stop_event=stop_event,
            )
            yield {"type": "tool_result", "tool": "learning_discover_courses", "result": research_result}
            action_history.append({
                "step": 1, "tool": "learning_discover_courses", "parameters": research_params,
                "result_success": bool(isinstance(research_result, dict) and research_result.get("success")),
                "timestamp": time.time(),
            })
            current_step = 1
            pages = research_result.get("results", []) if isinstance(research_result, dict) else []
            has_research_evidence = bool(
                isinstance(research_result, dict) and research_result.get("success")
                and research_result.get("pages_read", 0) and pages
            )
            if has_research_evidence:
                certification_sources = [
                    {"citation": f"[{i}]", "title": page.get("title", "Course page"), "url": page.get("url", ""),
                     "issuer_status": page.get("issuer_status", "not_verified"),
                     "free_check": page.get("free_check", {})}
                    for i, page in enumerate(pages, start=1) if page.get("url")
                ]
            research_feedback = json.dumps(research_result, ensure_ascii=False)
            if len(research_feedback) > 10000:
                research_feedback = research_feedback[:10000] + "... [truncated for context size]"
            llm_messages.append({
                "role": "user",
                "content": (
                    "[MANDATORY CURRENT COURSE DISCOVERY RESULT]\n" + research_feedback +
                    "\nUse only these captured pages and URLs. An issuer on the known-provider domain list is only domain-matched, not a guarantee of a particular credential. An unfamiliar issuer is unverified. Page words such as ‘free’ are clues only: keep learning, enrollment, assessment, subscription, and certificate costs separate and mark unsupported details not verified. First present a source-linked comparison and staged plan. Do not register, log in, accept terms, or enroll now; wait for the learner's choice and explicit approval. Never purchase or subscribe."
                ),
            })
            db.save_task_state(
                task_id=task_id, session_id=session_id, objective=safe_user_message,
                status="in_progress", step_index=current_step, history=action_history,
            )
            if not has_research_evidence:
                final_answer = (
                    "I searched through the local visible browser, but could not read a usable course page. "
                    "I won't guess which providers or certificates are free. No account was created and no enrollment was attempted. "
                    "If the site showed a CAPTCHA, sign-in, or access restriction, handle it in the browser and ask me to retry."
                )
                yield {"type": "final_answer", "content": final_answer}
                db.add_message(session_id, "assistant", final_answer)
                db.save_task_state(
                    task_id=task_id, session_id=session_id, objective=safe_user_message,
                    status="completed", step_index=current_step, history=action_history,
                )
                yield {"type": "done", "final_answer": final_answer, "steps_taken": current_step, "task_id": task_id}
                return
        while current_step < self.max_steps:
            current_step += 1

            # Get LLM generation
            try:
                response = await asyncio.to_thread(
                    llm_manager.chat_completion,
                    messages=llm_messages,
                    temperature=0.6,
                    max_tokens=1500
                )
                assistant_text = response["choices"][0]["message"]["content"]
            except Exception as e:
                err_msg = f"Inference engine notice: {e}"
                yield {"type": "error", "error": err_msg}
                final_answer = f"Error during inference: {e}"
                break

            tool_call = self.parse_tool_call(assistant_text)

            if not tool_call:
                # LLM finished without tool calling, stream or emit final answer
                final_answer = assistant_text
                if certification_task and certification_sources:
                    source_lines = [
                        f"- {source.get('citation', '')} {source.get('title', 'Source')} — {source.get('url', '')}"
                        for source in certification_sources if source.get("url")
                    ]
                    if source_lines:
                        final_answer += "\n\nPages fetched successfully (check certificate pricing and eligibility on the provider page before enrolling):\n" + "\n".join(source_lines)
                yield {"type": "final_answer", "content": final_answer}
                db.add_message(session_id, "assistant", final_answer)
                break

            # Tool call detected!
            thought = tool_call.get("thought", "")
            tool_name = tool_call.get("tool", "")
            params = tool_call.get("parameters", {})

            if thought:
                yield {"type": "thought", "content": thought}

            yield {"type": "tool_call", "tool": tool_name, "parameters": safety_guard.redact_parameters(tool_name, params)}

            # Execute tool
            tool_res = await self.execute_tool(
                tool_name, params, approval_callback=approval_callback, credential_values=credential_values,
                stop_event=stop_event,
            )
            yield {"type": "tool_result", "tool": tool_name, "result": tool_res}

            action_record = {
                "step": current_step,
                "tool": tool_name,
                "parameters": params,
                "result_success": tool_res.get("success", True) if isinstance(tool_res, dict) else True,
                "timestamp": time.time()
            }
            action_history.append(action_record)

            # Checkpoint task state to SQLite
            db.save_task_state(
                task_id=task_id,
                session_id=session_id,
                objective=user_message,
                status="in_progress",
                step_index=current_step,
                history=action_history
            )

            # Append to prompt history for next step
            llm_messages.append({"role": "assistant", "content": assistant_text})

            # Check if tool execution had a recoverable error
            res_str = json.dumps(tool_res)
            if len(res_str) > 8000:
                res_str = res_str[:8000] + "... [truncated for context size]"

            tool_prompt_feedback = f"[TOOL RESULT for {tool_name}]:\n{res_str}\n\n"
            if isinstance(tool_res, dict) and not tool_res.get("success", True):
                tool_prompt_feedback += f"Note: Tool reported an error: '{tool_res.get('error')}'. Analyze what failed and retry with corrected parameters or an alternative strategy."
            else:
                tool_prompt_feedback += "Continue with the next planned step or provide your final answer if the objective is achieved."

            llm_messages.append({
                "role": "user",
                "content": tool_prompt_feedback
            })

        # Final task checkpoint
        db.save_task_state(
            task_id=task_id,
            session_id=session_id,
            objective=user_message,
            status="completed" if final_answer else "stopped",
            step_index=current_step,
            history=action_history
        )

        yield {"type": "done", "final_answer": final_answer, "steps_taken": current_step, "task_id": task_id}

orchestrator = AgentOrchestrator()
