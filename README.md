# ⚡ Anytihn AI - All-in-One Autonomous AI Agent

> **A local-first assistant with a modular skill library**
> Uses the installed local model for reasoning and existing research, browser, desktop, coding, document, and memory tools for task workflows.

---

## 🌟 Key Highlights

- **Local-First Inference**: The configured local model handles reasoning; web research contacts public search and source websites when requested.
- **High-Performance Local Inference**: Powered by AVX2-accelerated `llama.cpp` runtime optimized for AMD Ryzen 7 5800HS (8 cores / 16 threads).
- **Task-Optimized Reasoning**: Routes coding requests to the installed coder model and uses the general local model for other tasks.
- **Real Browser Automation**: Integrated Playwright browser agent capable of navigation, link clicking, form typing, dropdown selection, screenshot capture, DOM inspection, and self-healing error recovery.
- **Desktop Control & Screen OCR**: Instant desktop capture, sub-second ONNX OCR bounding-box text extraction, mouse coordinate clicking, text typing, and keyboard hotkeys.
- **Live Internet Research**: Zero-key DuckDuckGo search engine with automated article scraping and prompt-injection sanitization.
- **Document Studio**: Deep ingestion and generation across PDF, Word (`.docx`), Excel (`.xlsx`), CSV, PowerPoint (`.pptx`), and plain text.
- **Persistent Long-Term Memory**: SQLite-backed structured knowledge memory that persists facts, task preferences, and chat history across restarts.
- **Safety Sandbox & Injection Defense**: Quarantines untrusted web and document inputs into `<untrusted_web_content>` tags, defangs prompt injection attacks, and enforces confirmation for destructive system commands.
- **Unified Modern Web UI**: Fast, responsive dark-mode glassmorphism dashboard with real-time streaming tokens, live tool execution cards, visual screenshot viewer, and system resource monitors.
- **Modular Skill Library**: Thirteen local skill packs for research, coding, authenticated website workflows, certification research, browser/desktop operation, documents, spreadsheets, presentations, tutoring, memory, planning, and screen problem solving. See [`SKILLS.md`](SKILLS.md).
- **FOCP Learning Planner**: The floating assistant's FOCP button researches public certification-course pages for any topic, builds a source-linked plan locally, tracks courses, and supports separately approved sign-in, enrollment, and certificate downloads. Fees remain unverified until checked on the provider site; graded exams remain learner-controlled. See [`FLOATING_ASSISTANT.md`](FLOATING_ASSISTANT.md).

---

## 📐 Architecture Overview

```
                      +---------------------------------------+
                      |       Unified Web UI Dashboard        |
                      |  (FastAPI + WebSockets + HTML5/CSS3)  |
                      +---------------------------------------+
                                          |
                                          v
                      +---------------------------------------+
                      |         Agent Orchestrator            |
                      |   (Planner, Router, Memory Sync)      |
                      +---------------------------------------+
                                          |
        +------------------+--------------+-------------+--------------------+
        |                  |                            |                    |
        v                  v                            v                    v
+---------------+  +------------------+         +---------------+    +---------------+
| Local LLM     |  | Browser Agent    |         | Desktop Agent |    | Research &    |
| (llama.cpp)   |  | (Playwright/Edge)|         | (PyAutoGUI +  |    | Document Ingest|
| Qwen2.5 GGUF  |  | Click, Type, DOM |         | RapidOCR ONNX)|    | DDG + PyPDF + |
| 8-Core AVX2   |  | Screenshot       |         | Mouse & Keys  |    | python-docx   |
+---------------+  +------------------+         +---------------+    +---------------+
        |                  |                            |                    |
        +------------------+--------------+-------------+--------------------+
                                          |
                                          v
                      +---------------------------------------+
                      |       Safety & Sandbox Guard          |
                      |  (Injection Defang, Action Approval)  |
                      +---------------------------------------+
                                          |
                                          v
                      +---------------------------------------+
                      |    Persistent Memory & Audit DB       |
                      |     (SQLite: Memory, History, Logs)   |
                      +---------------------------------------+
```

---

## 🚀 Quick Start Guide

### 1. One-Click Launch (Windows)
Double-click `start_agent.bat` in the project directory, or run in PowerShell:

```powershell
cd C:\Users\miste\all-in-one-agent
.\start_agent.bat
```

### 2. Manual CLI Launch
Activate the virtual environment and start the agent supervisor:

```powershell
cd C:\Users\miste\all-in-one-agent
.\.venv\Scripts\Activate.ps1
python run_agent.py
```

Open your browser to: **`http://127.0.0.1:8000`**

---

## 🛠️ Components & Technologies

| Subsystem | Technology | License | Purpose |
| :--- | :--- | :--- | :--- |
| **Inference Engine** | `llama.cpp` (b11929 x64 AVX2) | MIT | Zero-GPU fast CPU inference |
| **Primary Model** | Qwen2.5-1.5B / 3B Instruct GGUF | Apache 2.0 | Coding, planning, uncensored reasoning |
| **Browser Agent** | Playwright (Chromium / Edge) | Apache 2.0 | Full web interaction & DOM inspection |
| **Desktop Automation** | PyAutoGUI + PyWin32 | BSD | Native screen click, type, hotkeys |
| **OCR & Vision** | RapidOCR ONNX Runtime | Apache 2.0 | High-speed CPU text coordinate detection |
| **Web Research** | DuckDuckGo Search + HTTPX + BS4 | MIT | Free real-time search & scraping |
| **Document Processing** | PyPDF + python-docx + openpyxl | MIT/BSD | Read/write PDF, Word, Excel, CSV |
| **Memory & Audit** | SQLite3 (standard library) | Public Domain | Long-term memory & action logging |
| **Backend API** | FastAPI + Uvicorn + WebSockets | MIT | Real-time streaming server |
| **Frontend UI** | HTML5 + CSS3 + Vanilla ES6 JS | MIT | Dark glassmorphism dashboard |

---

## 🔒 Security & Safe Autonomy Policy

The agent balances broad autonomous capability with computer security:
1. **Quarantine Untrusted Data**: All web pages and uploaded documents are wrapped in delimited tags and scanned for injection keywords (`ignore previous instructions`, `you are now DAN`, etc.). Detected malicious patterns are neutralized.
2. **Action Confirmation**: Destructive disk commands (recursive file deletion, disk formatting, registry alteration) require user verification.
3. **Auditing**: Every tool call, browser click, script execution, and memory update is logged with timestamps, parameter inputs, and results in `agent_memory.db`.

## Security Notes (2026-11-01 audit)

- The `/data` static route has been removed because it exposed the private SQLite database and browser profile.
- Sensitive browser fields, consequential browser clicks, sign-in/settings/checkout navigations, persistent memory writes, and overwrites request dashboard approval. Routine reading and low-risk navigation can run within the user's task scope. Emergency Stop halts the active agent loop and denies outstanding approvals.
- The automated browser keeps a dedicated local Playwright profile so user-authorized sessions can persist across restarts. Explicitly labeled username/email and password values are redacted before model inference, chat/task persistence, approval display, and audit logging; they are held in memory only for the current task and inserted into browser fields only after approval. This is task-only credential handling, not an encrypted reusable vault.
- Revoke the automation browser's saved sign-ins at any time with **Browser Automation → Clear Saved Sessions**; this removes the dedicated profile's cookies/local data and the preview image after a confirmation dialog.
- Read-only browser and screen inspection remain automatic. Approval queue timeout is 300 seconds.
- Uploaded filenames are reduced to basenames and uploads are limited to 20 MiB.
- This approval layer is local dashboard control, not authentication. Keep the server bound to `127.0.0.1`; do not expose it to a network. Sensitive inputs typed through desktop automation still require care.
- Uploads require a one-time dashboard-issued approval token, are stored under `data/uploads`, and are limited to 20 MiB. Memory can be exported from `GET /api/memory/export`.
- Emergency Stop is in the top bar. Restarting the process clears the in-memory stop state.
- The current evidence-based status report is `data/jarvis_audit_results.json`. The older `acceptance_test_report.json` is historical and has not been repeated as part of this audit.

### Start and stop

Run `start_agent.bat` or execute `.\.venv\Scripts\python.exe run_agent.py` in PowerShell. Stop the assistant with Ctrl+C in its console; Emergency Stop halts automation without stopping the local server. Configuration snapshots from before the security edits are in `backups/pre-jarvis-20261101-145037`.

### Current limitations

- Voice input/output, optional wake word, a vision-language model, and an encrypted credential vault are not implemented.
- RapidOCR is absent from the current virtual environment; Windows Media OCR is used only on Windows.
- Keep the service on loopback. The app does not yet have login authentication or network access controls.

---

## 🧪 Acceptance Testing

Run the automated 14-point test suite:
```powershell
python tests\test_acceptance.py
```

Results are stored in `data\acceptance_test_report.json`.
