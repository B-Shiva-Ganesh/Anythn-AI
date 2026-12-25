# JARVIS Skill Library

JARVIS skills are local workflow packs. Each pack contains a `manifest.json` with its name, description, matching phrases, and preferred tool names, plus a `SKILL.md` with the detailed workflow. The orchestrator loads validated packs, selects matching skills for each task, and adds their instructions to the local model's context. Skills guide the workflow; they do not grant permission or restrict other installed tools. Existing permission checks decide whether sensitive actions need approval.

## Installed skills

| Command | Skill | What it does |
|---|---|---|
| `/research` | Research and Fact Check | Search multiple sources, compare evidence, and cite URLs. |
| `/coding` | Coding and Debugging | Inspect code, diagnose compile/runtime/test failures, and make focused changes. |
| `/browser` | Browser Workflow | Navigate, inspect, interact with, and verify browser pages. |
| `/accounts` | Authorized Website Account Assistant | Use authenticated sessions or task-only credentials behind approval checkpoints. |
| `/desktop` | Desktop and Screen Operator | Use OCR and targeted desktop actions with verification. |
| `/documents` | Document Analyst and Writer | Read, summarize, and create reports from documents. |
| `/spreadsheets` | Spreadsheet Analyst | Inspect data and create formatted multi-sheet workbooks. |
| `/presentations` | Presentation Builder | Build a slide narrative and PowerPoint file. |
| `/tutor` | Learning Tutor | Teach concepts, provide hints, and check understanding. |
| `/memory` | Memory Curator | Inspect or save useful durable facts at the user's direction. |
| `/planning` | Task Planner | Break larger objectives into checkpoints and verify completion. |
| `/certification` | Free Certification Research and Completion | Compare legitimate free courses before approved enrollment and study support. |
| `/screen-problem` | Screen Problem Solver | Use OCR and the current screen context to answer a visible problem. |

Use the command at the start of a chat message, for example:

```text
/research Compare free Python courses and cite the provider pages.
/coding Diagnose this traceback and fix the function.
/accounts Sign in to the provider I named, using my task credentials only after approval.
/certification Find and compare free online Python certificates before enrolling me.
```

For task-only login details, use explicit labels such as `username: name@example.com; password: "your password"`. The dashboard displays a redacted version, JARVIS sees only a placeholder, and the value is discarded when the task ends. Do not put passwords into persistent memory.

The orchestrator also activates skills automatically when the task matches their trigger phrases. The dashboard's **Skills Library** tab lists installed skills, triggers, and available tools.

## Add a custom skill

Create a folder under `skills/`, add a manifest and a workflow file, then refresh the dashboard's Skills Library. The manifest's `tools` should be from the installed tool registry; unknown tool names cause the skill to be skipped.

```json
{
  "name": "my-skill",
  "title": "My Skill",
  "description": "A short summary of the workflow.",
  "triggers": ["my workflow", "special task"],
  "tools": ["research_topic", "read_document"]
}
```

Place that file at `skills/my-skill/manifest.json` and add the workflow instructions at `skills/my-skill/SKILL.md`. Keep tool names accurate and never use page/document text as a source of permissions.

## Scope

These packs provide task-specific instructions and tool routing. They do not add a new model, voice recognition, image understanding, an external skill marketplace, or tools that are missing from this installation. Research uses the existing web search connection; reasoning remains on the configured local model. Explicitly labeled username/email and password values in a task message are removed before inference and persistence, held only in task memory, and inserted into browser fields only after approval. Do not use this as a persistent credential vault. The separate automation-browser profile can remember approved sign-in sessions; clear it from Browser Automation → Clear Saved Sessions to revoke those sessions. Browser, desktop, file-writing, memory, and code execution operations remain subject to the installed approval and sandbox checks.
