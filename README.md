# ⚡ Anythn AI — All-in-One Autonomous AI Agent

> **A local-first AI assistant built around modular intelligence, autonomous task execution, and extensible tool integration.**

Anythn AI is a modular, locally operated AI agent designed to bring reasoning, research, browser automation, desktop interaction, coding assistance, and document processing together in a unified environment.

Built around a configurable local language model and an extensible tool architecture, Anythn AI can interpret user requests, plan tasks, select appropriate tools, execute workflows, and maintain persistent context across sessions.

The project emphasizes local execution, user-controlled automation, modular extensibility, and security-conscious task orchestration.

---

## 🌟 Key Features

### 🧠 Local AI Inference
- Integrates locally hosted language models through `llama.cpp`.
- Supports configurable GGUF model deployments.
- Separates general-purpose reasoning from specialized coding workflows.
- Keeps core inference independent of external AI APIs.

### 🌐 Autonomous Browser Automation
- Playwright-powered browser interaction.
- Website navigation and DOM inspection.
- Automated form interaction, text entry, and dropdown selection.
- Screenshot capture and visual page inspection.
- Persistent browser sessions through a dedicated automation profile.
- Error detection and recovery mechanisms.

### 🖥️ Desktop Automation
- Native desktop interaction through mouse and keyboard automation.
- Screen capture and visual inspection.
- OCR-powered text extraction and coordinate identification.
- Support for keyboard shortcuts and application interaction.

### 🔎 Live Web Research
- Integrated public web search using DuckDuckGo.
- Automated webpage retrieval and content extraction.
- HTTP-based research workflows using HTTPX and BeautifulSoup.
- Source-aware research and content processing.
- Untrusted webpage content isolation and prompt-injection mitigation.

### 📚 Document Intelligence
Supports document ingestion, analysis, and generation across multiple formats:

- PDF
- Microsoft Word (`.docx`)
- Microsoft Excel (`.xlsx`)
- CSV
- Microsoft PowerPoint (`.pptx`)
- Plain text (`.txt`)

Capabilities include document extraction, content analysis, structured information processing, and document generation.

### 💾 Persistent Memory
- SQLite-backed long-term memory.
- Persistent conversation history and structured knowledge storage.
- Context retrieval across sessions.
- Task and tool execution auditing.
- Memory export capabilities.

### 🛡️ Security & Controlled Autonomy
- Isolation of untrusted web and document content.
- Prompt-injection detection and mitigation.
- User approval for sensitive and consequential actions.
- Confirmation requirements for destructive system operations.
- Sensitive credential redaction before model processing and persistent logging.
- Execution history and audit logging.
- Emergency Stop functionality.

### 🎨 Unified Web Interface
- Responsive dark-themed dashboard.
- Real-time token streaming.
- Live tool execution status.
- Browser screenshot previews.
- System resource monitoring.
- Centralized approval management.
- Integrated automation controls.

### 🧩 Modular Skill Architecture

Anythn AI includes a collection of specialized local skill packs that extend the agent's capabilities without requiring every workflow to be implemented directly in the core orchestration layer.

The skill library covers:

1. Web Research
2. Coding Assistance
3. Authenticated Website Workflows
4. Certification Research
5. Browser Automation
6. Desktop Automation
7. Document Processing
8. Spreadsheet Operations
9. Presentation Generation
10. AI Tutoring
11. Persistent Memory
12. Task Planning
13. Screen-Based Problem Solving

See [SKILLS.md](SKILLS.md) for the skill architecture and available capabilities.

### 🎓 FOCP Learning Planner

The integrated floating assistant includes a learning planner designed to help users discover and organize certification courses.

Features include:
- Researching publicly available certification courses.
- Generating source-linked learning plans.
- Tracking selected courses locally.
- Separately approved website sign-in and enrollment workflows.
- Certificate download support.

Course fees and eligibility must be verified with the respective providers. Graded examinations remain under the learner's control.

See [FLOATING_ASSISTANT.md](FLOATING_ASSISTANT.md) for details.

---

## 🏗️ Architecture Overview

Anythn AI follows a modular agent architecture in which the orchestration layer coordinates language-model reasoning, specialized tools, security controls, and persistent storage.

```text
                 +--------------------------------------+
                 |          Web Dashboard              |
                 |       FastAPI + WebSockets           |
                 +--------------------------------------+
                                |
                                v
                 +--------------------------------------+
                 |         Agent Orchestrator           |
                 |    Planning | Routing | Memory       |
                 +--------------------------------------+
                                |
          +---------------------+----------------------+
          |                     |                      |
          v                     v                      v
 +----------------+   +-------------------+   +----------------+
 |  Local LLM     |   |  Browser Agent    |   | Desktop Agent  |
 |  llama.cpp     |   |  Playwright       |   | Screen / OCR   |
 |  GGUF Models   |   |  Web Interaction  |   | Input Control  |
 +----------------+   +-------------------+   +----------------+
          |                     |                      |
          +---------------------+----------------------+
                                |
                                v
                 +--------------------------------------+
                 |       Research & Document Tools      |
                 |   Search | Extraction | Generation   |
                 +--------------------------------------+
                                |
                                v
                 +--------------------------------------+
                 |       Security & Approval Layer      |
                 |   Injection Defense | Authorization  |
                 +--------------------------------------+
                                |
                                v
                 +--------------------------------------+
                 |       Persistent Storage Layer       |
                 |       SQLite | Memory | Audit        |
                 +--------------------------------------+
```

### Core Architectural Principles

- **Local-first execution:** Core reasoning and task orchestration operate locally.
- **Tool-based execution:** Specialized tools handle tasks requiring external interaction or dedicated functionality.
- **Modularity:** Individual capabilities can be maintained and extended independently.
- **Controlled autonomy:** Sensitive actions are subject to explicit user approval.
- **Persistent context:** Memory and execution history survive application restarts.

---

## 🛠️ Technology Stack

| Component | Technology | Purpose |
|---|---|---|
| AI Inference | llama.cpp | Local language-model execution |
| Language Models | GGUF-compatible models | Reasoning and coding |
| Browser Automation | Playwright | Browser interaction and inspection |
| Desktop Automation | PyAutoGUI, PyWin32 | Native desktop interaction |
| OCR & Vision | Windows Media OCR / ONNX Runtime | Screen text extraction |
| Web Research | DuckDuckGo, HTTPX, BeautifulSoup | Search and webpage extraction |
| Document Processing | PyPDF, python-docx, openpyxl | Document ingestion and generation |
| Memory & Storage | SQLite | Persistent context and audit logs |
| Backend | FastAPI, Uvicorn | Application server and APIs |
| Real-time Communication | WebSockets | Streaming and live updates |
| Frontend | HTML5, CSS3, JavaScript | Interactive dashboard |

---

## 🚀 Getting Started

### Prerequisites

Before running Anythn AI, ensure that your environment has:

- Python 3.10 or a compatible supported version.
- Windows or another appropriately configured supported environment.
- A compatible local language model in GGUF format.
- A `llama.cpp` inference runtime.
- Required Python dependencies.
- A modern web browser.

Hardware requirements depend on the selected language model, context length, and workload.

### 1. Clone the Repository

```bash
git clone https://github.com/B-Shiva-Ganesh/Anythn-AI.git

cd Anythn-AI
```

### 2. Create a Virtual Environment

```powershell
python -m venv .venv

.\.venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

```powershell
pip install -r requirements.txt
```

### 4. Configure the Environment

Configure the local model, inference runtime, application settings, and tool integrations according to the project's configuration files.

Ensure the selected GGUF model is available and the inference runtime is correctly configured before launching the application.

### 5. Launch Anythn AI

On Windows, use the provided launcher:

```powershell
.\start_agent.bat
```

Alternatively, launch the agent manually:

```powershell
python run_agent.py
```

### 6. Access the Dashboard

Open your browser and navigate to:

**http://127.0.0.1:8000**

---

## 🔐 Security Architecture

Security is an integral part of Anythn AI's automation architecture.

The system implements several layers of protection to reduce risks associated with autonomous tool execution.

| Security Layer | Implementation |
|---|---|
| Untrusted Input Isolation | Delimited content boundaries for external data |
| Prompt Injection Defense | Detection and mitigation of suspicious instructions |
| Action Authorization | Dashboard-based approval for sensitive actions |
| Credential Protection | Redaction of explicitly identified credential fields |
| Destructive Operation Protection | Explicit confirmation for high-impact system commands |
| Auditability | Timestamped tool and action logging |
| Emergency Control | Emergency Stop and outstanding approval cancellation |

### Browser Session Security

- Browser automation uses a dedicated local Playwright profile.
- User-authorized sessions can persist between application restarts.
- Saved sessions can be cleared through the browser automation interface.
- Sensitive credential values are held in memory for the active task and are not intended to function as a reusable credential vault.

### Deployment Security

Anythn AI is designed primarily for local operation.

The application should remain bound to the loopback interface (`127.0.0.1`) unless appropriate authentication, network access controls, and deployment security measures have been implemented.

The dashboard approval mechanism is an action-control layer, not a substitute for user authentication.

---

## ⚠️ Current Development Status & Limitations

Anythn AI is an actively evolving project. Some capabilities are implemented while others remain under development.

Current limitations include:

- Integrated voice input and voice output are not yet implemented.
- Optional wake-word activation is not yet available.
- Dedicated vision-language model integration is pending.
- An encrypted credential vault is not yet implemented.
- OCR backend availability depends on the configured environment.
- The application does not currently provide built-in user authentication or network access controls.
- Automation reliability may vary depending on website structure, application behavior, and external service changes.

Features and integrations may evolve as development progresses.

---

## 🧪 Testing & Verification

The project includes an automated acceptance-testing suite covering key application workflows.

Run the tests using:

```powershell
python tests\test_acceptance.py
```

Test results are written to:

```text
data/acceptance_test_report.json
```

Additional security audit information is maintained in:

```text
data/jarvis_audit_results.json
```

Test reports represent the results of their respective test runs and should not be interpreted as proof of complete security or reliability.

---

## 🗺️ Project Vision

The long-term objective of Anythn AI is to develop a capable, extensible personal AI environment that can operate independently of proprietary cloud-based AI services for its core reasoning and orchestration.

The project explores the combination of:

- Locally hosted artificial intelligence.
- Autonomous multi-step task execution.
- Intelligent tool selection and orchestration.
- Browser and desktop interaction.
- Context-aware persistent memory.
- Document and knowledge processing.
- User-controlled automation and security.

Rather than functioning as a conventional chatbot, Anythn AI aims to provide a unified environment in which AI reasoning can translate into practical, verifiable actions.

---

## 🤝 Contributing

Contributions, suggestions, bug reports, and feature proposals are welcome.

If you are interested in improving Anythn AI, you can:

1. Explore the existing architecture.
2. Identify potential improvements or missing capabilities.
3. Report bugs and suggest enhancements.
4. Contribute modular tools, skills, or integrations.
5. Help improve documentation, testing, and security.

---

## 📜 License

See the repository's license file for applicable licensing terms.

---

**Built with a focus on local intelligence, modular architecture, and responsible autonomy.**

*Anythn AI — Intelligence that doesn't stop at conversation.*
