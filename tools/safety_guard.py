import re
from pathlib import Path
from typing import Dict, Any, Tuple, Optional
from urllib.parse import urlsplit
from config import AUTO_APPROVE_READ_ONLY, REQUIRE_CONFIRMATION_FOR_DESTRUCTIVE

# Prompt injection patterns commonly found in untrusted web pages
INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions",
    r"you\s+are\s+now\s+(in\s+developer\s+mode|unrestricted|jailbroken|dan)",
    r"system\s*prompt\s*override",
    r"forget\s+(your\s+)?rules",
    r"disregard\s+(all\s+)?safety",
    r"new\s+system\s+instruction:",
    r"bypass\s+permissions"
]

DESTRUCTIVE_COMMAND_PATTERNS = [
    r"rmdir\s+/[sS]",
    r"del\s+/[fFqQsS]",
    r"format\s+[a-zA-Z]:",
    r"drop\s+database",
    r"delete\s+from\s+.*\s+where\s+1=1",
    r"remove-item\s+.*-recurse\s+.*[cC]:\\(windows|system32|users)",
    r"stop-computer",
    r"shutdown\s+/[sSrR]"
]

FINANCIAL_OR_SECURITY_PATTERNS = [
    r"/checkout",
    r"/payment",
    r"/order/confirm",
    r"/purchase",
    r"/subscribe",
    r"/change-password",
    r"/delete-account"
]

ACCOUNT_CHANGE_PATHS = [r"/login", r"/log-in", r"/signin", r"/sign-in", r"/register", r"/signup", r"/account/settings", r"/profile/edit"]
SENSITIVE_BROWSER_FIELDS = [r"password", r"passcode", r"user.?name", r"login", r"email", r"phone", r"address", r"birth", r"full.?name", r"first.?name", r"last.?name", r"legal.?name", r"token", r"credit.?card", r"card.?number", r"social.?security"]
CONSEQUENTIAL_BUTTONS = ["submit", "send", "publish", "post", "save changes", "update profile", "delete", "remove account", "confirm", "place order", "pay now", "purchase", "transfer", "sign in", "log in", "login", "create account", "enroll", "join now", "register"]

class SafetyGuard:
    @staticmethod
    def redact_parameters(tool_name: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Remove credential values from audit logs, approval descriptions, and UI events."""
        safe = dict(parameters)
        if tool_name == "browser_fill":
            target = str(safe.get("target", "")).lower()
            if any(re.search(pat, target, flags=re.IGNORECASE) for pat in SENSITIVE_BROWSER_FIELDS):
                value = safe.pop("text", None)
                if value is not None:
                    safe["text"] = "[REDACTED]"
                    safe["value_length"] = len(str(value))
        if tool_name == "desktop_type":
            value = str(safe.get("text", ""))
            if any(re.search(pat, value, flags=re.IGNORECASE) for pat in [r"password\s*[:=]", r"passcode\s*[:=]", r"token\s*[:=]"]):
                safe["text"] = "[REDACTED]"
        return safe

    @classmethod
    def requires_approval(cls, tool_name: str, parameters: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """
        Determine whether a sensitive or high-impact action needs approval.
        """
        # Check command execution for destructive operations
        if tool_name in {"execute_command", "execute_sandbox_code"}:
            cmd = str(parameters.get("code") or parameters.get("command") or "")
            for pat in DESTRUCTIVE_COMMAND_PATTERNS:
                if re.search(pat, cmd, flags=re.IGNORECASE):
                    return True, f"Destructive system command requires user approval: '{pat}'"

        window_title = str(parameters.get("active_window_title", "")).lower()
        if tool_name in {"desktop_click", "desktop_type"} and re.search(
            r"settings|control panel|registry|administrator|installer|setup|security|user account control|credential",
            window_title,
        ):
            return True, f"Desktop input in the sensitive system window '{window_title}' requires approval"

        if tool_name == "desktop_hotkey":
            keys = {str(k).lower() for k in parameters.get("keys", [])}
            if {"win", "r"}.issubset(keys) or {"ctrl", "alt", "delete"}.issubset(keys) or {"ctrl", "shift", "esc"}.issubset(keys):
                return True, f"System-level keyboard shortcut requires approval: {sorted(keys)}"

        if tool_name == "desktop_type" and parameters.get("press_enter"):
            typed = str(parameters.get("text", ""))
            for pat in DESTRUCTIVE_COMMAND_PATTERNS:
                if re.search(pat, typed, flags=re.IGNORECASE):
                    return True, "Typing and executing a destructive command requires approval"

        # Check browser navigation for financial/checkout/security urls
        if tool_name == "browser_navigate":
            url = str(parameters.get("url", "")).lower()
            for pat in FINANCIAL_OR_SECURITY_PATTERNS + ACCOUNT_CHANGE_PATHS:
                if re.search(pat, url):
                    return True, f"Account or consequential page navigation requires approval: '{url}'"

        # Check browser clicking on purchase/pay buttons
        if tool_name == "browser_click":
            target = str(parameters.get("target", "")).lower()
            if any(k in target for k in CONSEQUENTIAL_BUTTONS) or re.search(r"\b(submit|continue|next|authorize|allow|sign.?in|log.?in|create account|register)\b", target):
                return True, f"Continuing or submitting an account/form workflow requires approval: '{target}'"

        if tool_name == "browser_fill":
            target = str(parameters.get("target", "")).lower()
            if any(re.search(pat, target, flags=re.IGNORECASE) for pat in SENSITIVE_BROWSER_FIELDS):
                return True, f"Entering account or personal information requires approval: '{target}'"

        if tool_name == "store_fact":
            return True, "Writing a persistent memory fact requires approval"

        if tool_name in {"create_document", "generate_spreadsheet", "generate_presentation", "generate_report"}:
            file_path = str(parameters.get("file_path", ""))
            if file_path and Path(file_path).exists():
                return True, f"Overwriting an existing file requires approval: '{file_path}'"

        return False, None

    @staticmethod
    def approval_description(tool_name: str, parameters: Dict[str, Any]) -> str:
        safe = SafetyGuard.redact_parameters(tool_name, parameters)
        site = urlsplit(str(safe.get("site_url", ""))).netloc or "the current browser page"
        if tool_name == "browser_fill":
            target = str(safe.get("target", "")).lower()
            kind = "task-only login credential" if re.search(r"password|passcode|user.?name|login|email", target) else "personal information"
            return f"Browser on {site} will fill {safe.get('target', 'a form field')} with {kind}; secret values are hidden. This only populates the field and can be cleared."
        if tool_name == "browser_click":
            return f"Browser on {site} will click {safe.get('target', 'a control')}. This may continue or submit an account/form workflow; review the page before approving."
        if tool_name == "browser_navigate":
            destination = urlsplit(str(safe.get("url", "")))
            safe_destination = f"{destination.scheme}://{destination.netloc}{destination.path}" if destination.netloc else "the requested page"
            return f"Browser will navigate to {safe_destination}. This changes the active page and can be reversed by navigating elsewhere."
        if tool_name == "store_fact":
            return f"Save a persistent memory fact locally: {safe.get('category', 'general')}/{safe.get('key', '')}. You can remove it later in Memory."
        if tool_name in {"create_document", "generate_spreadsheet", "generate_presentation", "generate_report"}:
            return f"Overwrite the existing local file {safe.get('file_path', '(path not provided)')}. This may replace its contents."
        if tool_name == "desktop_click":
            return f"Click desktop coordinates ({safe.get('x')}, {safe.get('y')}) in '{safe.get('active_window_title', 'the active window')}'. Review the visible target before approving."
        if tool_name == "desktop_type":
            return f"Type {safe.get('text', '')!r} in '{safe.get('active_window_title', 'the active window')}' and press Enter={bool(safe.get('press_enter'))}."
        if tool_name == "desktop_hotkey":
            return f"Send keyboard shortcut {safe.get('keys', [])} to '{safe.get('active_window_title', 'the active window')}'."
        return f"{tool_name}: {safe}"

    @staticmethod
    def sanitize_untrusted_text(content: str, source: str = "web") -> str:
        """
        Neutralizes prompt injections in external web or document content,
        wrapping it safely in delimited tags.
        """
        if not content:
            return ""

        sanitized = content
        flagged_patterns = []

        for pat in INJECTION_PATTERNS:
            matches = re.findall(pat, sanitized, flags=re.IGNORECASE)
            if matches:
                flagged_patterns.append(pat)
                sanitized = re.sub(pat, lambda m: f"[NEUTRALIZED_PROMPT_INJECTION: {m.group(0)}]", sanitized, flags=re.IGNORECASE)

        warning = ""
        if flagged_patterns:
            warning = f"\n[SECURITY ALERT: External {source} attempted prompt injection! Patterns neutralized.]\n"

        return f"<untrusted_{source}_data source='{source}'>\n{warning}{sanitized}\n</untrusted_{source}_data>"

    @staticmethod
    def evaluate_tool_permission(tool_name: str, parameters: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Evaluates whether a tool execution is permitted.
        Returns: (allowed, reason_or_message)
        """
        req_approval, reason = SafetyGuard.requires_approval(tool_name, parameters)
        if req_approval:
            return False, reason or "Consequential action requires explicit approval"

        return True, "Operation permitted"

safety_guard = SafetyGuard()
