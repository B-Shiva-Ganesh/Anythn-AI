// Anytihn AI Agent Frontend Application

let currentSessionId = "default";
let ws = null;

// Initialize
document.addEventListener("DOMContentLoaded", () => {
  initTabs();
  initWebSocket();
  initChatInput();
  initSystemMetrics();
  initBrowserControls();
  initDesktopControls();
  initDocumentUpload();
  initMemory();
  initAuditLogs();
  initApprovals();
  initSkills();
  initLearning();
});

function initApprovals() {
  const refresh = async () => {
    try {
      const items = await (await fetch('/api/approvals')).json();
      const panel = document.getElementById('approvalPanel');
      const box = document.getElementById('approvalItems');
      panel.classList.toggle('hidden', items.length === 0);
      box.replaceChildren();
      items.forEach(item => {
        const row = document.createElement('div'); row.style.margin = '8px 0';
        const label = document.createElement('span'); label.textContent = item.description + ' ';
        const accept = document.createElement('button'); accept.textContent = 'Approve'; accept.onclick = () => resolve(item.id, true);
        const reject = document.createElement('button'); reject.textContent = 'Reject'; reject.onclick = () => resolve(item.id, false);
        row.append(label, accept, reject); box.append(row);
      });
    } catch (_) {}
  };
  async function resolve(id, approved) { await fetch(`/api/approvals/${id}`, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({approved})}); refresh(); }
  document.getElementById('emergencyStopBtn').onclick = async () => { await fetch('/api/system/emergency-stop',{method:'POST'}); alert('Automation stopped.'); };
  setInterval(refresh, 1000); refresh();
}

// Tab Navigation
function initTabs() {
  const navItems = document.querySelectorAll(".nav-item");
  const tabPanes = document.querySelectorAll(".tab-pane");

  navItems.forEach(item => {
    item.addEventListener("click", () => {
      const tabId = item.getAttribute("data-tab");
      navItems.forEach(n => n.classList.remove("active"));
      tabPanes.forEach(p => p.classList.remove("active"));

      item.classList.add("active");
      const targetPane = document.getElementById(tabId);
      if (targetPane) targetPane.classList.add("active");

      // Load specific tab data when activated
      if (tabId === "memoryTab") loadMemory();
      if (tabId === "auditTab") loadAuditLogs();
      if (tabId === "skillsTab") loadSkills();
      if (tabId === "learningTab") loadLearningDashboard();
    });
  });

  document.getElementById("newSessionBtn").addEventListener("click", () => {
    currentSessionId = "session_" + Date.now();
    addSessionToSidebar(currentSessionId, "New Session");
    document.getElementById("chatMessages").innerHTML = "";
  });
}

function addSessionToSidebar(id, title) {
  const list = document.getElementById("sessionList");
  const div = document.createElement("div");
  div.className = "session-item active";
  div.textContent = title;
  div.dataset.id = id;
  div.addEventListener("click", () => {
    document.querySelectorAll(".session-item").forEach(s => s.classList.remove("active"));
    div.classList.add("active");
    currentSessionId = id;
    loadSessionHistory(id);
  });
  list.prepend(div);
}

// WebSocket Chat Connection
function initWebSocket() {
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const wsUrl = `${protocol}//${window.location.host}/ws/chat`;

  ws = new WebSocket(wsUrl);

  ws.onopen = () => {
    console.log("[WS] Connected to agent backend");
  };

  ws.onmessage = (event) => {
    try {
      const msg = JSON.parse(event.data);
      handleAgentEvent(msg);
    } catch (e) {
      console.error("[WS] Parse error:", e);
    }
  };

  ws.onclose = () => {
    console.warn("[WS] Disconnected, reconnecting in 3s...");
    setTimeout(initWebSocket, 3000);
  };
}

function handleAgentEvent(event) {
  const activity = document.getElementById("activityIndicator");
  const actTitle = document.getElementById("activityTitle");
  const actSub = document.getElementById("activitySubtext");

  switch (event.type) {
    case "start":
      activity.classList.remove("hidden");
      actTitle.textContent = "Agent is reasoning...";
      actSub.textContent = "Analyzing task and planning tool actions";
      break;

    case "thought":
      actTitle.textContent = "Agent Thought:";
      actSub.textContent = event.content;
      break;

    case "skills_activated":
      activity.classList.remove("hidden");
      actTitle.textContent = `Skills active: ${event.skills.map(s => s.title).join(" · ")}`;
      actSub.textContent = "Applying the matching skill workflows and their tool scope";
      break;

    case "tool_call":
      activity.classList.remove("hidden");
      actTitle.textContent = `Executing Tool: ${event.tool}`;
      actSub.textContent = JSON.stringify(event.parameters);
      appendToolCard(event.tool, event.parameters);
      break;

    case "tool_result":
      updateLastToolCard(event.result);
      break;

    case "final_answer":
      activity.classList.add("hidden");
      appendMessage("assistant", event.content);
      break;

    case "done":
      activity.classList.add("hidden");
      break;

    case "error":
      activity.classList.add("hidden");
      appendMessage("system", `Error: ${event.error}`);
      break;
  }
}

let installedSkills = [];

function initSkills() {
  const search = document.getElementById("skillSearch");
  const refresh = document.getElementById("reloadSkillsBtn");
  if (search) search.addEventListener("input", renderSkills);
  if (refresh) refresh.addEventListener("click", loadSkills);
}

async function loadSkills() {
  const status = document.getElementById("skillsStatus");
  if (!status) return;
  status.textContent = "Loading installed skills…";
  try {
    const response = await fetch("/api/skills");
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    installedSkills = data.skills || [];
    status.textContent = `${installedSkills.length} skill packs ready` + (data.load_errors?.length ? ` · ${data.load_errors.length} need attention` : "");
    renderSkills();
  } catch (error) {
    status.textContent = `Could not load skills: ${error.message}`;
  }
}

function renderSkills() {
  const grid = document.getElementById("skillsGrid");
  if (!grid) return;
  const query = (document.getElementById("skillSearch")?.value || "").toLowerCase().trim();
  const matches = installedSkills.filter(skill => `${skill.name} ${skill.title} ${skill.description} ${(skill.triggers || []).join(" ")}`.toLowerCase().includes(query));
  grid.replaceChildren();
  matches.forEach(skill => {
    const card = document.createElement("article");
    card.className = "card skill-card";
    const title = document.createElement("h3");
    title.textContent = skill.title;
    const command = document.createElement("code");
    command.className = "skill-command";
    command.textContent = `/${skill.name}`;
    const description = document.createElement("p");
    description.textContent = skill.description;
    const toolsTitle = document.createElement("strong");
    toolsTitle.textContent = "Tools";
    const tools = document.createElement("p");
    tools.className = "skill-tool-list";
    tools.textContent = (skill.tools || []).join(" · ");
    const triggerTitle = document.createElement("strong");
    triggerTitle.textContent = "Activates for";
    const triggers = document.createElement("p");
    triggers.className = "skill-tool-list";
    triggers.textContent = (skill.triggers || []).slice(0, 6).join(" · ");
    card.append(title, command, description, toolsTitle, tools, triggerTitle, triggers);
    grid.append(card);
  });
  if (!matches.length) {
    const empty = document.createElement("p");
    empty.className = "empty-hint";
    empty.textContent = query ? "No skills match this search." : "No skill packs are installed.";
    grid.append(empty);
  }
}

let learningCourses = [];
let learningProviders = [];
let currentLearningBrowserUrl = "";

function initLearning() {
  const category = document.getElementById("learningCategoryFilter");
  const status = document.getElementById("learningStatusFilter");
  document.getElementById("discoverCoursesBtn")?.addEventListener("click", discoverLearningCourses);
  document.getElementById("openLearningBrowserBtn")?.addEventListener("click", openLearningBrowser);
  document.getElementById("browserVisibleBtn")?.addEventListener("click", openLearningBrowser);
  document.getElementById("refreshLearningBtn")?.addEventListener("click", loadLearningDashboard);
  category?.addEventListener("change", loadLearningDashboard);
  status?.addEventListener("change", loadLearningDashboard);
  document.getElementById("runStudyBtn")?.addEventListener("click", runLearningStudy);
  document.getElementById("refreshLoginTargetBtn")?.addEventListener("click", refreshLearningLoginTarget);
  document.getElementById("fillLearningCredentialsBtn")?.addEventListener("click", fillLearningCredentials);
  document.getElementById("downloadLearningCertificateBtn")?.addEventListener("click", downloadLearningCertificate);
  document.getElementById("importLearningCertificateBtn")?.addEventListener("click", importLearningCertificate);
  document.getElementById("buildLearningPlanBtn")?.addEventListener("click", buildLearningPlan);
  loadLearningProviders();
}

async function learningFetch(url, options = {}) {
  const response = await fetch(url, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || data.error || `Request failed (${response.status})`);
  return data;
}

async function loadLearningProviders() {
  try {
    const data = await learningFetch("/api/learning/providers");
    learningProviders = data.providers || [];
    const providerSelect = document.getElementById("learningProvider");
    learningProviders.forEach(provider => {
      const option = document.createElement("option");
      option.value = provider.name;
      option.textContent = provider.name;
      providerSelect.append(option);
    });
    const categorySelects = [document.getElementById("learningCategoryFilter")];
    categorySelects.forEach(select => (data.categories || []).forEach(label => {
      const option = document.createElement("option");
      option.value = label;
      option.textContent = label;
      select?.append(option);
    }));
    await loadLearningDashboard();
  } catch (error) {
    const status = document.getElementById("learningStatus");
    if (status) status.textContent = `Learning tracker unavailable: ${error.message}`;
  }
}

async function loadLearningDashboard() {
  const status = document.getElementById("learningStatus");
  if (!status) return;
  try {
    const params = new URLSearchParams();
    const category = document.getElementById("learningCategoryFilter")?.value || "";
    const courseStatus = document.getElementById("learningStatusFilter")?.value || "";
    if (category) params.set("category", category);
    if (courseStatus) params.set("status", courseStatus);
    const [courseData, recordData] = await Promise.all([
      learningFetch(`/api/learning/courses?${params}`),
      learningFetch("/api/learning/records"),
    ]);
    learningCourses = courseData.courses || [];
    status.textContent = `${learningCourses.length} course${learningCourses.length === 1 ? "" : "s"} in this view · local SQLite tracker`;
    renderLearningDashboard(recordData.records || []);
  } catch (error) {
    status.textContent = `Could not load learning data: ${error.message}`;
  }
}

function renderLearningDashboard(records) {
  const all = learningCourses;
  const completed = all.filter(course => course.status === "completed").length;
  const certs = all.filter(course => Number(course.certificate_available)).length;
  const average = all.length ? Math.round(all.reduce((sum, course) => sum + Number(course.progress_percent || 0), 0) / all.length) : 0;
  const stats = document.getElementById("learningStats");
  stats.innerHTML = [
    ["Tracked courses", all.length], ["Completed (self-reported)", completed], ["Certificates saved", certs], ["Average progress", `${average}%`]
  ].map(([label, value]) => `<div class="learning-stat"><span>${escapeHtml(String(label))}</span><strong>${escapeHtml(String(value))}</strong></div>`).join("");

  renderLearningCourses();
  refreshLearningCourseSelects();
  renderLearningPlanSelection();
  renderLearningRecords(records);
}

function renderLearningCourses() {
  const body = document.getElementById("learningCoursesBody");
  body.replaceChildren();
  if (!learningCourses.length) {
    body.innerHTML = '<tr><td colspan="9" class="learning-empty">No tracked courses yet. Search an official provider site above and choose “Track course”.</td></tr>';
    return;
  }
  learningCourses.forEach(course => {
    const tr = document.createElement("tr");
    const statusLabel = course.status.replaceAll("_", " ");
    let evidence = [];
    try { evidence = typeof course.source_evidence === "string" ? JSON.parse(course.source_evidence) : (course.source_evidence || []); } catch (_) {}
    const freeStatus = [course.learning_free, course.enrollment_free, course.assessment_free, course.certificate_cost]
      .map(value => String(value || "not_verified").replaceAll("_", " ")).join(" / ");
    tr.innerHTML = `
      <td><a href="${escapeHtml(course.official_url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(course.course_name)}</a><small>${escapeHtml(statusLabel)} · ${Number(course.progress_percent || 0)}%</small></td>
      <td>${escapeHtml(course.provider)}</td>
      <td>${escapeHtml(course.category)}</td>
      <td>${escapeHtml(course.difficulty)}<small>${escapeHtml(course.estimated_duration)}</small></td>
      <td title="${escapeHtml(evidence.map(item => item.snippet || "").join(" · "))}">${escapeHtml(freeStatus)}</td>
      <td><div class="learning-progress"><span style="width:${Math.max(0, Math.min(100, Number(course.progress_percent || 0)))}%"></span></div><div class="learning-progress-edit"><input aria-label="Progress percent" type="number" min="0" max="99" value="${Math.min(99, Number(course.progress_percent || 0))}" ${course.status === "completed" ? "disabled" : ""}><select aria-label="Course status" ${course.status === "completed" ? "disabled" : ""}><option value="planned" ${course.status === "planned" ? "selected" : ""}>Planned</option><option value="in_progress" ${course.status === "in_progress" ? "selected" : ""}>In progress</option><option value="on_hold" ${course.status === "on_hold" ? "selected" : ""}>On hold</option></select><button class="btn-sm" data-update="${course.id}" ${course.status === "completed" ? "disabled" : ""}>Save</button></div></td>
      <td>${escapeHtml(String(course.assessment_status || "not_started").replaceAll("_", " "))}</td>
      <td>${Number(course.certificate_available) ? `Saved<small>${escapeHtml(course.certificate_path || "")}</small>` : "Not collected"}</td>
      <td><button class="btn-sm" data-complete="${course.id}" ${course.status === "completed" ? "disabled" : ""}>Confirm complete</button></td>`;
    const update = tr.querySelector("[data-update]");
    update?.addEventListener("click", () => updateCourseProgress(course.id, tr));
    const complete = tr.querySelector("[data-complete]");
    complete?.addEventListener("click", () => confirmLearningCompletion(course));
    body.append(tr);
  });
}

function refreshLearningCourseSelects() {
  const select = document.getElementById("studyCourseSelect");
  const certificateSelect = document.getElementById("certificateCourseSelect");
  if (!select || !certificateSelect) return;
  const oldStudy = select.value;
  const oldCertificate = certificateSelect.value;
  select.replaceChildren(new Option("Not linked to a tracked course", ""));
  certificateSelect.replaceChildren(new Option("Select a completed course", ""));
  learningCourses.forEach(course => {
    const option = new Option(`${course.course_name} — ${course.provider}`, course.id);
    select.add(option.cloneNode(true));
    if (course.status === "completed") certificateSelect.add(new Option(`${course.course_name} — ${course.provider}`, course.id));
  });
  if ([...select.options].some(option => option.value === oldStudy)) select.value = oldStudy;
  if ([...certificateSelect.options].some(option => option.value === oldCertificate)) certificateSelect.value = oldCertificate;
}

function renderLearningPlanSelection() {
  const panel = document.getElementById("learningPlanCourseList");
  if (!panel) return;
  if (!learningCourses.length) { panel.textContent = "Search and track course pages first, then select them here."; return; }
  panel.innerHTML = learningCourses.map(course => `<label class="learning-plan-choice"><input type="checkbox" value="${Number(course.id)}" checked><span><strong>${escapeHtml(course.course_name)}</strong><small>${escapeHtml(course.provider)} · issuer: ${escapeHtml(course.issuer_status || "not_verified")} · costs not verified</small></span></label>`).join("");
}

function renderLearningRecords(records) {
  const panel = document.getElementById("learningRecords");
  if (!records.length) { panel.textContent = "No saved study records. Use the checkbox above when you want to keep a local record."; return; }
  panel.innerHTML = records.slice(0, 12).map(record => `<article class="learning-record"><strong>${escapeHtml(record.activity_type.replaceAll("_", " "))}</strong><small>${escapeHtml(record.source_title || "No source title")} · ${escapeHtml(record.created_at || "")}</small><p>${escapeHtml(record.response || "")}</p>${record.source_url ? `<a href="${escapeHtml(safeLinkUrl(record.source_url))}" target="_blank" rel="noopener noreferrer">Open lesson source</a>` : ""}</article>`).join("");
}

async function discoverLearningCourses() {
  const query = document.getElementById("learningQuery").value.trim();
  if (query.length < 2) { alert("Enter a course subject or search phrase first."); return; }
  const status = document.getElementById("learningStatus");
  const resultsBox = document.getElementById("courseDiscoveryResults");
  const button = document.getElementById("discoverCoursesBtn");
  button.disabled = true;
  status.textContent = "Opening the visible local browser and reading official provider pages…";
  resultsBox.textContent = "Searching only approved provider domains. The emergency stop interrupts the workflow between pages.";
  try {
    const data = await learningFetch("/api/learning/discover", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ query, provider: document.getElementById("learningProvider").value }) });
    resultsBox.replaceChildren();
    if (!data.success || !data.results?.length) {
      resultsBox.textContent = data.error || "No course pages were read.";
      return;
    }
    data.results.forEach(result => {
      const card = document.createElement("article");
      card.className = "learning-result-card";
      const evidence = (result.evidence || []).slice(0, 4).map(item => `<li>${escapeHtml(item)}</li>`).join("");
      card.innerHTML = `<div class="learning-result-title"><div><h4>${escapeHtml(result.title)}</h4><small>${escapeHtml(result.provider)} · ${escapeHtml(result.issuer_status || "issuer not verified")} · ${escapeHtml(result.status)}</small></div><a href="${escapeHtml(safeLinkUrl(result.url))}" target="_blank" rel="noopener noreferrer">Source page ↗</a></div><label class="learning-result-course-name">Course title<input class="course-title-value" value="${escapeHtml(result.title || "Course page")}"></label><p>${escapeHtml(result.excerpt || result.error || "No readable page excerpt.")}</p><div class="free-check"><strong>Page signal: ${escapeHtml(result.free_check?.page_signal || "not_verified")}</strong><span>Learning, enrollment, assessment, and certificate costs: not verified</span></div>${evidence ? `<details><summary>Evidence found on this page</summary><ul>${evidence}</ul></details>` : ""}<button class="btn-sm track-course-btn">Track course</button>`;
      card.querySelector(".track-course-btn")?.addEventListener("click", () => trackDiscoveredCourse(result, card.querySelector(".course-title-value").value));
      resultsBox.append(card);
    });
    status.textContent = `Read ${data.results.length} provider page${data.results.length === 1 ? "" : "s"}. Price signals are clues only; no course was called free without separate evidence.`;
  } catch (error) {
    resultsBox.textContent = `Course search failed: ${error.message}`;
    status.textContent = "Course discovery stopped with an error.";
  } finally { button.disabled = false; }
}

async function trackDiscoveredCourse(result, editableTitle) {
  try {
    const data = await learningFetch("/api/learning/courses", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        course_name: (editableTitle || result.title || "Course page").slice(0, 240), provider: result.provider, official_url: result.url,
        category: document.getElementById("learningCategoryFilter").value || "Other IT subjects",
        difficulty: "Not stated", estimated_duration: "Not stated",
        learning_free: "not_verified", enrollment_free: "not_verified", assessment_free: "not_verified",
        certificate_type: "Not verified", certificate_cost: "not_verified", status: "planned", progress_percent: 0,
        notes: `Discovery page signal: ${result.free_check?.page_signal || "not verified"}. Review separate costs and certificate terms on the official page.`,
        source_evidence: (result.evidence || []).slice(0, 4).map(snippet => ({ url: result.url, snippet }))
      })
    });
    document.getElementById("learningStatus").textContent = `Added “${data.course.course_name}” to your local tracker; prices remain unverified.`;
    await loadLearningDashboard();
  } catch (error) { alert(`Could not track course: ${error.message}`); }
}

async function updateCourseProgress(courseId, row) {
  const progress = Number(row.querySelector('input[type="number"]').value);
  const status = row.querySelector("select").value;
  if (!Number.isInteger(progress) || progress < 0 || progress > 99) { alert("Enter progress from 0 to 99. Use Confirm complete after you independently finish the course."); return; }
  try {
    await learningFetch(`/api/learning/courses/${courseId}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ progress_percent: progress, status }) });
    await loadLearningDashboard();
  } catch (error) { alert(error.message); }
}

async function confirmLearningCompletion(course) {
  if (!window.confirm(`Confirm that you independently completed all requirements for “${course.course_name}” from ${course.provider}? JARVIS will record this as self-reported.`)) return;
  try {
    await learningFetch(`/api/learning/courses/${course.id}/complete`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ user_confirmed: true, completion_date: new Date().toISOString().slice(0, 10) }) });
    await loadLearningDashboard();
  } catch (error) { alert(error.message); }
}

async function openLearningBrowser() {
  const status = document.getElementById("learningStatus");
  try {
    const result = await learningFetch("/api/browser/visible", { method: "POST" });
    status.textContent = result.success ? "Visible Learning Browser opened with the local saved profile. You remain in control of sign-in, MFA, CAPTCHA, and submissions." : `Browser could not open: ${result.error}`;
    await refreshLearningLoginTarget();
  } catch (error) { status.textContent = `Browser could not open: ${error.message}`; }
}

async function refreshLearningLoginTarget() {
  const target = document.getElementById("learningLoginTarget");
  try {
    const data = await learningFetch("/api/browser/dom");
    const page = data.data || {};
    currentLearningBrowserUrl = page.url || "";
    target.textContent = `${page.title || "Untitled page"} · ${page.url || "no URL"}`;
  } catch (error) { target.textContent = error.message; }
}

async function fillLearningCredentials() {
  const usernameEl = document.getElementById("learningUsername");
  const passwordEl = document.getElementById("learningPassword");
  const username = usernameEl.value;
  const password = passwordEl.value;
  if (!username || !password) { alert("Enter both fields here. Do not paste credentials into ordinary chat."); return; }
  const target = document.getElementById("learningLoginTarget").textContent;
  let approvedHost = "";
  try { approvedHost = new URL(currentLearningBrowserUrl).hostname; } catch (_) {}
  if (!approvedHost) { alert("Refresh the current page and confirm that it is an HTTPS login page first."); return; }
  if (!window.confirm(`Approve filling the visible username and password fields on ${approvedHost}?\n\n${target}\n\nJARVIS will not submit the form or save these values.`)) return;
  try {
    const data = await learningFetch("/api/learning/login-fill", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ username, password, approved: true, approved_host: approvedHost }) });
    document.getElementById("learningStatus").textContent = data.success ? `Login fields filled on ${data.host}. Review the page and submit it yourself.` : (data.error || "Login fields were not filled.");
  } catch (error) { document.getElementById("learningStatus").textContent = `Sign-in assistance stopped: ${error.message}`; }
  finally { usernameEl.value = ""; passwordEl.value = ""; }
}

async function runLearningStudy() {
  const button = document.getElementById("runStudyBtn");
  const output = document.getElementById("studyOutput");
  button.disabled = true;
  output.textContent = "Using the configured local model…";
  try {
    const data = await learningFetch("/api/learning/study", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        action: document.getElementById("studyAction").value,
        source_kind: document.getElementById("studySourceKind").value,
        source_text: document.getElementById("studySourceText").value,
        source_title: "Learning workspace source",
        course_id: document.getElementById("studyCourseSelect").value ? Number(document.getElementById("studyCourseSelect").value) : null,
        assessment_mode: document.getElementById("studyAssessmentMode").value,
        question: document.getElementById("studyQuestion").value,
        save_record: document.getElementById("saveStudyRecord").checked
      })
    });
    output.innerHTML = `${formatMarkdown(data.answer)}${data.source_url ? `<p><small>Source: <a target="_blank" rel="noopener noreferrer" href="${escapeHtml(safeLinkUrl(data.source_url))}">${escapeHtml(data.source_title)} ↗</a></small></p>` : ""}`;
    if (data.record) await loadLearningDashboard();
  } catch (error) { output.textContent = `Study request failed: ${error.message}`; }
  finally { button.disabled = false; }
}

async function downloadLearningCertificate() {
  const courseId = Number(document.getElementById("certificateCourseSelect").value);
  const linkText = document.getElementById("certificateLinkText").value.trim();
  const course = learningCourses.find(item => item.id === courseId);
  if (!course || !linkText) { alert("Choose a completed course and enter the exact certificate download link label."); return; }
  let approvedHost = "";
  try { approvedHost = new URL(currentLearningBrowserUrl).hostname; } catch (_) {}
  if (!approvedHost) { alert("Refresh the current browser page first."); return; }
  if (!window.confirm(`Approve clicking “${linkText}” on ${approvedHost} and saving the downloaded certificate locally for “${course.course_name}”?`)) return;
  try {
    const result = await learningFetch("/api/learning/certificates/download", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ course_id: courseId, link_text: linkText, approved: true, approved_host: approvedHost }) });
    document.getElementById("learningStatus").textContent = `Certificate saved and verified (${result.size_bytes} bytes): ${result.file_path}`;
    await loadLearningDashboard();
  } catch (error) { document.getElementById("learningStatus").textContent = `Certificate download stopped: ${error.message}`; }
}

async function importLearningCertificate() {
  const courseId = document.getElementById("certificateCourseSelect").value;
  const file = document.getElementById("certificateImportFile").files[0];
  if (!courseId || !file) { alert("Select a completed course and a PDF or image certificate file."); return; }
  if (!window.confirm(`Save “${file.name}” into the local certification folder for the selected completed course?`)) return;
  const form = new FormData();
  form.append("course_id", courseId);
  form.append("file", file);
  try {
    const result = await learningFetch("/api/learning/certificates/import", { method: "POST", body: form });
    document.getElementById("learningStatus").textContent = `Certificate stored locally (${result.size_bytes} bytes): ${result.file_path}`;
    document.getElementById("certificateImportFile").value = "";
    await loadLearningDashboard();
  } catch (error) { document.getElementById("learningStatus").textContent = `Certificate import failed: ${error.message}`; }
}

async function buildLearningPlan() {
  const goal = document.getElementById("learningPlanGoal").value.trim();
  const ids = [...document.querySelectorAll("#learningPlanCourseList input[type=checkbox]:checked")].map(input => Number(input.value));
  const output = document.getElementById("learningPlanOutput");
  if (goal.length < 2) { alert("Enter your learning or certification goal first."); return; }
  if (!ids.length) { alert("Search and select at least one course page before building the plan."); return; }
  output.textContent = "Building a staged plan with the local model…";
  try {
    const data = await learningFetch("/api/learning/plan", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ goal, course_ids: ids }) });
    output.innerHTML = formatMarkdown(data.plan);
    await loadLearningDashboard();
  } catch (error) { output.textContent = `Could not build the local plan: ${error.message}`; }
}

function initChatInput() {
  const input = document.getElementById("chatInput");
  const sendBtn = document.getElementById("sendBtn");

  const send = () => {
    const text = input.value.trim();
    if (!text) return;
    if (!ws || ws.readyState !== WebSocket.OPEN) {
      alert("Backend connection not ready. Please wait.");
      return;
    }

    appendMessage("user", redactCredentialText(text));
    ws.send(JSON.stringify({ session_id: currentSessionId, message: text }));
    input.value = "";
  };

  sendBtn.addEventListener("click", send);
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      send();
    }
  });

  // Attach button for quick doc injection
  document.getElementById("attachBtn").addEventListener("click", () => {
    document.getElementById("fileInputHidden").click();
  });

  document.getElementById("fileInputHidden").addEventListener("change", async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    await uploadAndInjectDoc(file);
  });

  // Snap Desktop button in chat
  document.getElementById("snapScreenBtn").addEventListener("click", async () => {
    const text = "Please capture my desktop screen, inspect visible elements with OCR, and describe what is visible.";
    appendMessage("user", text);
    ws.send(JSON.stringify({ session_id: currentSessionId, message: text }));
  });
}

function redactCredentialText(text) {
  return text.replace(/\b(password|passcode|username|user\s*name|email)\s*(?:is|=|:)\s*(?:"[^"]+"|'[^']+'|[^\s,;]+)/gi,
    match => match.replace(/(?:is|=|:)\s*(?:"[^"]+"|'[^']+'|[^\s,;]+)/i, "[provided securely for this task]"));
}

function appendMessage(role, content) {
  const container = document.getElementById("chatMessages");
  const msgDiv = document.createElement("div");
  msgDiv.className = `message ${role}`;

  const avatar = document.createElement("div");
  avatar.className = "avatar";
  avatar.textContent = role === "user" ? "👤" : (role === "system" ? "⚠️" : "⚡");

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.innerHTML = formatMarkdown(content);

  msgDiv.appendChild(avatar);
  msgDiv.appendChild(bubble);
  container.appendChild(msgDiv);
  container.scrollTop = container.scrollHeight;
}

function appendToolCard(toolName, params) {
  const container = document.getElementById("chatMessages");
  const card = document.createElement("div");
  card.className = "tool-card pending";
  card.id = "activeToolCard";

  card.innerHTML = `
    <div class="tool-header">
      <span>🛠️ Tool: <strong>${escapeHtml(toolName)}</strong></span>
    </div>
    <div class="tool-body">
      <strong>Parameters:</strong> ${escapeHtml(JSON.stringify(params, null, 2))}
      <div class="tool-status">Running...</div>
    </div>
  `;
  container.appendChild(card);
  container.scrollTop = container.scrollHeight;
}

function updateLastToolCard(result) {
  const card = document.getElementById("activeToolCard");
  if (!card) return;
  card.removeAttribute("id");
  card.classList.remove("pending");

  const statusDiv = card.querySelector(".tool-status");
  if (statusDiv) {
    statusDiv.innerHTML = `
      <hr style="margin: 6px 0; border: none; border-top: 1px solid rgba(255,255,255,0.1);">
      <strong>Result:</strong>
      <pre style="margin-top: 4px; max-height: 120px; overflow-y: auto;">${escapeHtml(JSON.stringify(result, null, 2))}</pre>
    `;
  }
}

// System Metrics & Status
async function initSystemMetrics() {
  const updateMetrics = async () => {
    try {
      const res = await fetch("/api/system/status");
      const data = await res.json();

      document.getElementById("cpuVal").textContent = `${data.cpu_percent}%`;
      document.getElementById("ramVal").textContent = `${data.memory.used_gb} / ${data.memory.total_gb} GB`;

      const badge = document.getElementById("llmStatusBadge");
      const badgeText = document.getElementById("llmStatusText");

      if (data.llm_running) {
        badge.style.borderColor = "rgba(52, 211, 153, 0.4)";
        badge.style.backgroundColor = "rgba(52, 211, 153, 0.1)";
        badgeText.textContent = `Online: ${data.active_model}`;
      } else {
        badge.style.borderColor = "rgba(248, 113, 113, 0.4)";
        badge.style.backgroundColor = "rgba(248, 113, 113, 0.1)";
        badgeText.textContent = "Engine Starting / Offline";
      }

      // Populate models dropdown
      const select = document.getElementById("modelSelect");
      if (select.children.length === 0 && data.available_models) {
        data.available_models.forEach(m => {
          const opt = document.createElement("option");
          opt.value = m;
          opt.textContent = m;
          if (m === data.active_model) opt.selected = true;
          select.appendChild(opt);
        });

        select.addEventListener("change", async () => {
          const newModel = select.value;
          await fetch("/api/system/switch-model", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ model_name: newModel })
          });
        });
      }
    } catch (e) {
      console.error("Metrics error:", e);
    }
  };

  updateMetrics();
  setInterval(updateMetrics, 5000);
}

// Browser Tab Controls
function initBrowserControls() {
  const urlInput = document.getElementById("browserUrlInput");
  const navBtn = document.getElementById("browserNavBtn");
  const shotBtn = document.getElementById("browserShotBtn");
  const domBtn = document.getElementById("browserDomBtn");
  const clickBtn = document.getElementById("browserClickBtn");
  const clearSessionsBtn = document.getElementById("browserClearSessionBtn");
  const clickTarget = document.getElementById("browserClickTarget");
  const shotImg = document.getElementById("browserShotImg");
  const domPre = document.getElementById("browserDomPre");

  navBtn.addEventListener("click", async () => {
    const url = urlInput.value.trim();
    if (!url) return;
    navBtn.textContent = "Loading...";
    const res = await fetch("/api/browser/navigate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url })
    });
    const data = await res.json();
    navBtn.textContent = "Navigate";
    domPre.textContent = JSON.stringify(data, null, 2);
    // Auto take screenshot
    shotBtn.click();
  });

  shotBtn.addEventListener("click", async () => {
    shotBtn.textContent = "Capturing...";
    const res = await fetch("/api/browser/screenshot", { method: "POST" });
    const data = await res.json();
    shotBtn.textContent = "Take Screenshot";
    if (data.preview_url) {
      shotImg.src = data.preview_url;
    }
  });

  domBtn.addEventListener("click", async () => {
    domBtn.textContent = "Inspecting...";
    const res = await fetch("/api/browser/dom");
    const data = await res.json();
    domBtn.textContent = "Inspect DOM";
    domPre.textContent = JSON.stringify(data, null, 2);
  });

  clickBtn.addEventListener("click", async () => {
    const target = clickTarget.value.trim();
    if (!target) return;
    const res = await fetch("/api/browser/click", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ target })
    });
    const data = await res.json();
    domPre.textContent = JSON.stringify(data, null, 2);
    shotBtn.click();
  });

  clearSessionsBtn.addEventListener("click", async () => {
    const confirmed = window.confirm("Clear JARVIS's saved website sessions, cookies, local browser profile data, and browser preview? This signs the assistant out of websites in its dedicated automation browser.");
    if (!confirmed) return;
    clearSessionsBtn.disabled = true;
    clearSessionsBtn.textContent = "Clearing...";
    try {
      const response = await fetch("/api/browser/session/clear", { method: "POST" });
      const data = await response.json();
      domPre.textContent = data.message || data.error || JSON.stringify(data, null, 2);
      if (data.success) {
        shotImg.removeAttribute("src");
        domPre.textContent = "Saved website sessions cleared. JARVIS is signed out of its automation browser.";
      }
    } catch (error) {
      domPre.textContent = `Could not clear saved sessions: ${error.message}`;
    } finally {
      clearSessionsBtn.disabled = false;
      clearSessionsBtn.textContent = "Clear Saved Sessions";
    }
  });
}

// Desktop & OCR Controls
function initDesktopControls() {
  const snapBtn = document.getElementById("desktopSnapBtn");
  const ocrBtn = document.getElementById("desktopOcrBtn");
  const shotImg = document.getElementById("desktopShotImg");
  const ocrList = document.getElementById("ocrElementsList");
  const clickBtn = document.getElementById("clickCoordBtn");
  const typeBtn = document.getElementById("typeTextBtn");

  snapBtn.addEventListener("click", async () => {
    snapBtn.textContent = "Capturing...";
    const res = await fetch("/api/desktop/screenshot", { method: "POST" });
    const data = await res.json();
    snapBtn.textContent = "Capture Desktop";
    if (data.preview_url) {
      shotImg.src = data.preview_url;
    }
  });

  ocrBtn.addEventListener("click", async () => {
    ocrBtn.textContent = "Scanning OCR...";
    const res = await fetch("/api/desktop/ocr", { method: "POST" });
    const data = await res.json();
    ocrBtn.textContent = "Run Screen OCR";

    if (data.success && data.elements) {
      ocrList.innerHTML = "";
      data.elements.forEach(elem => {
        const item = document.createElement("div");
        item.className = "ocr-item";
        item.innerHTML = `
          <span class="text">${escapeHtml(elem.text)}</span>
          <span class="coords">(${elem.center[0]}, ${elem.center[1]}) [conf: ${elem.confidence}]</span>
        `;
        item.addEventListener("click", () => {
          document.getElementById("coordX").value = elem.center[0];
          document.getElementById("coordY").value = elem.center[1];
        });
        ocrList.appendChild(item);
      });
    }
  });

  clickBtn.addEventListener("click", async () => {
    const x = parseInt(document.getElementById("coordX").value);
    const y = parseInt(document.getElementById("coordY").value);
    if (isNaN(x) || isNaN(y)) return;
    await fetch("/api/desktop/click", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ x, y })
    });
  });

  typeBtn.addEventListener("click", async () => {
    const text = document.getElementById("typeTextInput").value;
    if (!text) return;
    await fetch("/api/desktop/type", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, press_enter: true })
    });
    document.getElementById("typeTextInput").value = "";
  });
}

// Document Processing
function initDocumentUpload() {
  const dropZone = document.getElementById("dropZone");
  const docInput = document.getElementById("docUploadInput");

  dropZone.addEventListener("click", () => docInput.click());
  docInput.addEventListener("change", (e) => {
    if (e.target.files.length > 0) uploadDocument(e.target.files[0]);
  });

  dropZone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropZone.style.borderColor = "var(--accent-cyan)";
  });
  dropZone.addEventListener("dragleave", () => {
    dropZone.style.borderColor = "var(--border-color)";
  });
  dropZone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropZone.style.borderColor = "var(--border-color)";
    if (e.dataTransfer.files.length > 0) uploadDocument(e.dataTransfer.files[0]);
  });
}

async function uploadDocument(file) {
  const formData = new FormData();
  formData.append("file", file);

  const pre = document.getElementById("docContentPre");
  const badge = document.getElementById("docMetaBadge");
  pre.textContent = "Extracting document contents...";

  const res = await fetch("/api/documents/upload", {
    method: "POST",
    body: formData
  });
  const data = await res.json();

  if (data.success) {
    badge.classList.remove("hidden");
    badge.textContent = `File: ${data.meta.filename} | Type: ${data.meta.extension} | Characters: ${data.length_chars}`;
    pre.textContent = data.content;
  } else {
    pre.textContent = `Error: ${data.error}`;
  }
}

async function uploadAndInjectDoc(file) {
  const formData = new FormData();
  formData.append("file", file);
  const res = await fetch("/api/documents/upload", { method: "POST", body: formData });
  const data = await res.json();
  if (data.success) {
    const prompt = `I uploaded document '${file.name}'. Here is its extracted content:\n\n${data.content}\n\nPlease analyze this document and summarize the key findings.`;
    appendMessage("user", prompt);
    ws.send(JSON.stringify({ session_id: currentSessionId, message: prompt }));
  }
}

// Long-Term Memory
function initMemory() {
  document.getElementById("saveMemBtn").addEventListener("click", async () => {
    const category = document.getElementById("memCategory").value.trim() || "general";
    const key = document.getElementById("memKey").value.trim();
    const value = document.getElementById("memVal").value.trim();
    if (!key || !value) return;

    await fetch("/api/memory", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ category, key, value })
    });

    document.getElementById("memKey").value = "";
    document.getElementById("memVal").value = "";
    loadMemory();
  });
}

async function loadMemory() {
  const tbody = document.getElementById("memoryTableBody");
  tbody.innerHTML = "<tr><td colspan='5'>Loading facts...</td></tr>";
  const res = await fetch("/api/memory");
  const facts = await res.json();

  tbody.innerHTML = "";
  if (facts.length === 0) {
    tbody.innerHTML = "<tr><td colspan='5' style='color: var(--text-muted);'>No facts stored yet.</td></tr>";
    return;
  }

  facts.forEach(f => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td><strong>${escapeHtml(f.category)}</strong></td>
      <td>${escapeHtml(f.key)}</td>
      <td>${escapeHtml(f.value)}</td>
      <td>${f.updated_at}</td>
      <td><button class="btn-sm" style="color: var(--accent-red);" onclick="deleteFact(${f.id})">Delete</button></td>
    `;
    tbody.appendChild(tr);
  });
}

window.deleteFact = async function(id) {
  await fetch(`/api/memory/${id}`, { method: "DELETE" });
  loadMemory();
};

// Audit Logs
function initAuditLogs() {
  document.getElementById("refreshLogsBtn").addEventListener("click", loadAuditLogs);
}

async function loadAuditLogs() {
  const tbody = document.getElementById("auditTableBody");
  tbody.innerHTML = "<tr><td colspan='6'>Loading audit log entries...</td></tr>";
  const res = await fetch("/api/audit-logs");
  const logs = await res.json();

  tbody.innerHTML = "";
  if (logs.length === 0) {
    tbody.innerHTML = "<tr><td colspan='6' style='color: var(--text-muted);'>No actions logged yet.</td></tr>";
    return;
  }

  logs.forEach(l => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${l.timestamp}</td>
      <td>${escapeHtml(l.action_type)}</td>
      <td><strong>${escapeHtml(l.tool_name)}</strong></td>
      <td><span class="status-tag ${l.status}">${l.status}</span></td>
      <td>${Math.round(l.duration_ms)} ms</td>
      <td><pre style="max-height: 40px; overflow: hidden; font-size: 11px;">${escapeHtml(l.output)}</pre></td>
    `;
    tbody.appendChild(tr);
  });
}

// Utilities
function escapeHtml(str) {
  if (typeof str !== "string") str = JSON.stringify(str);
  return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

function safeLinkUrl(value) {
  try { const url = new URL(value, window.location.origin); return url.protocol === "https:" ? url.href : "#"; }
  catch (_) { return "#"; }
}

function formatMarkdown(text) {
  if (!text) return "";
  let out = escapeHtml(text);
  // Code blocks
  out = out.replace(/```([\s\S]*?)```/g, '<pre class="code-box"><code>$1</code></pre>');
  // Inline code
  out = out.replace(/`([^`]+)`/g, '<code style="background: rgba(255,255,255,0.1); padding: 2px 4px; border-radius: 4px;">$1</code>');
  // Bold
  out = out.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
  // Linebreaks
  out = out.replace(/\n/g, '<br>');
  return out;
}
