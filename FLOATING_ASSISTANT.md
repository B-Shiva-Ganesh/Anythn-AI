# JARVIS Floating Screen Assistant

## What it does

This is a separate, local-first floating study/productivity assistant added alongside the existing Anytihn project. Screen capture happens only after **Analyze Screen**, **Select Region**, **Attach Image**, or **ATQ** is clicked. The **FOCP** button opens the Free Online Certification Plan workflow; it uses a separate visible Playwright browser for public course research and user-approved course actions. A global Windows shortcut, **Ctrl+Shift+Space**, hides/shows the panel.

The app uses the installed Python Tkinter UI, Pillow capture, Windows Media OCR plus RapidOCR, the existing local llama.cpp server and GGUF text models. Before capturing, it hides its always-on-top window so its own answers do not cover or contaminate the screen. A new capture adds evidence to the current chat. Screen text and follow-up chat are sent only to the local llama.cpp endpoint at `127.0.0.1:8080`. Course search uses the visible local browser and public web pages; the local model makes the plan from page evidence. No cloud AI service is used.

## Run

Double click the Windows desktop shortcut `JARVIS Floating Assistant`, `start_jarvis_overlay.bat`, or run:

```powershell
.\.venv\Scripts\python.exe .\float_assistant.py
```

Use **Analyze Screen** for all displays, **Select Region** to drag a rectangle, or **Attach Image** to choose a local image. Each capture is added to the current chat; it does not clear previous questions, answers, or captured text. Type a question and use the visible **Send Question** button or press Enter (Shift+Enter adds a line). **ATQ** captures the full screen, answers the visible task, and pastes complete code into a detected code editor without running or submitting it. It only auto-pastes when OCR finds a programming-language label and a nearby code line, and the captured image dimensions match the primary display; otherwise the answer is copied to the clipboard and stays in chat. **New Chat** clears the displayed conversation, saved chat/context, and assistant screenshot cache. The selected local llama.cpp model starts automatically when the overlay opens. **Stop AI** closes the overlay, stops this project's local llama.cpp process, and clears the session chat/context plus generated screenshot cache. Closing the window stops the assistant and its local model but preserves the saved chat. Configure model, theme, local history, screenshot saving, and privacy mode from ⚙. The existing `start_agent.bat` continues to launch the legacy full dashboard.

## FOCP: Free Online Certification Plan

1. Click **FOCP**, enter a subject or goal such as `AI`, `machine learning`, `cybersecurity`, or `cloud computing`, then click **Search & plan**.
2. JARVIS searches public pages in a visible browser, prefers recognized provider domains when available, reads candidate course pages, lists the sources and prepares a staged plan locally. It can search beyond the providers in its catalog. Unknown issuers are labeled unverified.
3. Price phrases are only search signals. Learning access, enrollment, assessments, subscriptions, and certificates are each left **not verified** until you inspect the official page; JARVIS will not call a credential fully free from a keyword alone. Select a result and open its page to inspect it.
4. Only after research does the sign-in panel appear. Enter credentials in its masked local fields, inspect the browser page and approve the sign-in action. Credentials are held in memory for that action and are not sent to the local model, chat, database, or logs. JARVIS stops for CAPTCHA, MFA, and identity checks. **Clear saved sign-in** removes the FOCP browser's local cookies and site data.
5. Course enrollment and certificate downloads require a separate approval. Use **Track selected course** to add it to the local certification database. Mark completion only after you independently satisfy the course requirements; certificate files are downloaded only from the selected provider page, checked by file signature, and stored under `%USERPROFILE%\JARVIS\Certifications`.

JARVIS can teach concepts and help with practice exercises. It does not take, answer, fill, or submit graded, restricted, certification, or proctored exams; you complete those independently. FOCP finds and plans candidate courses, but cannot guarantee a certificate from every website: course fees and rules vary, sites may block automation, and credentials may require learner work or a paid exam. No purchases or subscriptions are made.

## Privacy and limits

- Nothing captures continuously. The screen assistant has no camera or microphone. Website access is limited to FOCP's visible Playwright browser; it does not take over arbitrary desktop input.
- Privacy mode avoids persisting overlay chat, OCR context, and screenshots. When off, history is stored under `data/overlay_history.json`; an optional last screenshot and accumulated capture context are stored under `data/`.
- The coding helper is instructed to identify online versus local compilation from evidence, diagnose the exact compiler/runtime/test error, and give a concrete fix without inventing environment details.
- Existing text GGUF models support OCR-grounded text answers. No image-capable model is installed, so diagrams, visual math, charts, and image-only content cannot be reliably interpreted beyond OCR. The UI reports this instead of claiming vision understanding.
- OCR combines Windows.Media.Ocr through `tools/win_ocr.ps1` and RapidOCR 1.4.4. They can recover small option labels missed by either engine alone.
- A deterministic arithmetic check verifies clearly detected array/target multiple-choice questions such as Two Sum. Other reasoning is still provided by a small 3B local model and can be wrong; review answers before relying on them.
- Browser, OCR, and learning workflows depend on site layout and text. Site changes, anti-automation barriers, stale pricing, missing assessment labels, or unsupported certificate formats can require manual review. Assessment detection is a safety aid, not a perfect classifier.
- The shortcut works on Windows only. Region selection uses a screenshot canvas across monitors; mixed DPI scaling and unusual monitor arrangements need live user verification.
- The llama.cpp server uses the existing `127.0.0.1:8080` configuration. Existing project server processes can conflict. There is no benchmark yet, and the 3B models are CPU-oriented on this 16 GB integrated-graphics machine.
- Voice input, TTS, and wake word are not included in this MVP.

## Architecture

```text
User-triggered Tkinter overlay
        ├── Screen / region / attached image (Pillow, in memory)
        ├── Local OCR (Windows Media OCR; RapidOCR optional)
        ├── Session screen context + privacy-controlled local history
        └── Local llama.cpp text inference (GGUF, loopback only)
FOCP ──> visible Playwright browser ──> public course pages / approved sign-in,
        user-approved enrollment and certificate download ──> local SQLite/files
```

## Recovery

The new overlay is independent of the existing dashboard. Its latest source, launcher, and guide backup are listed in `data/floating_assistant_test_results.json`; earlier backups are under `backups/`. The desktop shortcut is `%USERPROFILE%\Desktop\JARVIS Floating Assistant.lnk`. The settings file is `data/overlay_settings.json`. If the overlay fails, close it and use the existing `start_agent.bat`; no existing files were replaced by this overlay.
