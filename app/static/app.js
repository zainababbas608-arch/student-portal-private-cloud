const STORAGE_KEY = "portal.student";
const $ = (sel) => document.querySelector(sel);

const els = {
  auth: $("#auth-area"),
  workspace: $("#workspace"),
  session: $("#session"),
  who: $("#who"),
  logout: $("#logout-btn"),
  registerForm: $("#register-form"),
  loginForm: $("#login-form"),
  applicationForm: $("#application-form"),
  applicationList: $("#application-list"),
  refresh: $("#refresh-btn"),
  statusCard: $("#status-card"),
  statusId: $("#status-id"),
  statusBadge: $("#status-badge"),
  statusProgram: $("#status-program"),
  statusDate: $("#status-date"),
  documentList: $("#document-list"),
  uploadForm: $("#upload-form"),
  fileInput: $("#file-input"),
  closeStatus: $("#close-status"),
  serviceStatus: $("#service-status"),
  toast: $("#toast"),
};

let student = readStudent();
let activeApplication = null;
let toastTimer = null;

function readStudent() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
  } catch {
    return null;
  }
}

function saveStudent(value) {
  student = value;
  if (value) localStorage.setItem(STORAGE_KEY, JSON.stringify(value));
  else localStorage.removeItem(STORAGE_KEY);
}

async function api(path, options = {}) {
  const response = await fetch(path, options);
  const type = response.headers.get("content-type") || "";
  const body = type.includes("application/json") ? await response.json() : await response.text();
  if (!response.ok) {
    let detail = body && body.detail !== undefined ? body.detail : body;
    if (Array.isArray(detail)) detail = detail.map((d) => d.msg || JSON.stringify(d)).join("; ");
    throw new Error(detail || `Request failed (HTTP ${response.status})`);
  }
  return body;
}

function toast(message, kind = "ok") {
  els.toast.textContent = message;
  els.toast.className = `toast show ${kind}`;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    els.toast.className = "toast";
  }, 4200);
}

function setBusy(form, busy) {
  const button = form.querySelector("button[type=submit]");
  if (!button) return;
  if (!button.dataset.label) button.dataset.label = button.textContent;
  button.disabled = busy;
  button.textContent = busy ? "Working…" : button.dataset.label;
}

function formatDate(value, short = false) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return short
    ? date.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" })
    : date.toLocaleString();
}

function statusBadge(status) {
  const s = String(status || "").toLowerCase();
  const kind = s.includes("approv") ? "ok" : s.includes("reject") ? "danger" : s.includes("submit") ? "warn" : "soft";
  const span = document.createElement("span");
  span.className = `badge ${kind}`;
  span.textContent = status || "Unknown";
  return span;
}

function showSignedIn() {
  els.auth.classList.add("hidden");
  els.workspace.classList.remove("hidden");
  els.session.classList.remove("hidden");
  els.who.textContent = student.name || student.email;
  const nameInput = els.applicationForm.elements.full_name;
  if (student.name && !nameInput.value) nameInput.value = student.name;
  loadApplications();
}

function showSignedOut() {
  els.auth.classList.remove("hidden");
  els.workspace.classList.add("hidden");
  els.session.classList.add("hidden");
  els.statusCard.classList.add("hidden");
  activeApplication = null;
}

async function loadApplications() {
  if (!student) return;
  els.applicationList.innerHTML = '<p class="empty">Loading…</p>';
  try {
    const rows = await api(`/applications?student_id=${encodeURIComponent(student.id)}`);
    renderApplications(rows);
  } catch (error) {
    els.applicationList.innerHTML = '<p class="empty">Could not load applications.</p>';
    toast(error.message, "error");
  }
}

function renderApplications(rows) {
  els.applicationList.replaceChildren();
  if (!rows.length) {
    const p = document.createElement("p");
    p.className = "empty";
    p.textContent = "No applications yet. Submit your first one on the left.";
    els.applicationList.append(p);
    return;
  }
  for (const row of rows) {
    const item = document.createElement("div");
    item.className = "application-row";

    const meta = document.createElement("div");
    meta.className = "meta";
    const title = document.createElement("strong");
    title.textContent = row.full_name;
    const sub = document.createElement("span");
    sub.textContent = `#${row.id} · ${row.program} · ${formatDate(row.created_at, true)}`;
    meta.append(title, sub);

    const actions = document.createElement("div");
    actions.style.display = "flex";
    actions.style.alignItems = "center";
    actions.style.gap = ".5rem";
    const view = document.createElement("button");
    view.type = "button";
    view.className = "btn btn-ghost btn-small";
    view.textContent = "View";
    view.addEventListener("click", () => openStatus(row.id));
    actions.append(statusBadge(row.status), view);

    item.append(meta, actions);
    els.applicationList.append(item);
  }
}

async function openStatus(id) {
  try {
    const data = await api(`/status/${encodeURIComponent(id)}`);
    activeApplication = data.application_id;
    els.statusCard.classList.remove("hidden");
    els.statusId.textContent = `#${data.application_id}`;
    els.statusBadge.replaceWith(statusBadge(data.status));
    els.statusBadge = els.statusCard.querySelector(".status-meta .badge");
    els.statusProgram.textContent = data.program;
    els.statusDate.textContent = `Submitted ${formatDate(data.submitted_at)}`;
    els.uploadForm.dataset.applicationId = String(data.application_id);
    els.fileInput.value = "";

    els.documentList.replaceChildren();
    if (!data.documents.length) {
      const li = document.createElement("li");
      li.className = "none";
      li.textContent = "No documents attached yet.";
      els.documentList.append(li);
    } else {
      for (const doc of data.documents) {
        const li = document.createElement("li");
        const key = document.createElement("span");
        key.className = "key";
        key.textContent = doc.object_key;
        const open = document.createElement("button");
        open.type = "button";
        open.className = "btn btn-ghost btn-small";
        open.textContent = "Open";
        open.addEventListener("click", () => openDocument(doc.id));
        li.append(key, open);
        els.documentList.append(li);
      }
    }
    els.statusCard.scrollIntoView({ behavior: "smooth", block: "nearest" });
  } catch (error) {
    toast(error.message, "error");
  }
}

function openDocument(id) {
  window.open(`/documents/${encodeURIComponent(id)}/download`, "_blank", "noopener");
}

function formatBytes(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

/* ---- events ---- */

els.registerForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  setBusy(form, true);
  try {
    const data = new FormData(form);
    const result = await api("/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: data.get("name").trim(),
        email: data.get("email").trim(),
        password: data.get("password"),
      }),
    });
    saveStudent({ id: result.id, name: result.name, email: result.email });
    form.reset();
    toast(`Welcome, ${result.name}. Your account is ready.`);
    showSignedIn();
  } catch (error) {
    toast(error.message, "error");
  } finally {
    setBusy(form, false);
  }
});

els.loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  setBusy(form, true);
  try {
    const data = new FormData(form);
    const email = data.get("email").trim();
    const result = await api("/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password: data.get("password") }),
    });
    saveStudent({ id: result.student_id, email });
    form.reset();
    toast("Signed in.");
    showSignedIn();
  } catch (error) {
    toast(error.message, "error");
  } finally {
    setBusy(form, false);
  }
});

els.applicationForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  setBusy(form, true);
  try {
    const data = new FormData(form);
    const result = await api("/applications", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        student_id: student.id,
        full_name: data.get("full_name").trim(),
        program: data.get("program"),
      }),
    });
    toast(`Application #${result.application_id} submitted.`);
    form.reset();
    if (student.name) form.elements.full_name.value = student.name;
    await loadApplications();
  } catch (error) {
    toast(error.message, "error");
  } finally {
    setBusy(form, false);
  }
});

els.refresh.addEventListener("click", loadApplications);

els.closeStatus.addEventListener("click", () => {
  els.statusCard.classList.add("hidden");
  activeApplication = null;
});

els.uploadForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const applicationId = form.dataset.applicationId;
  if (!applicationId) return;
  const file = els.fileInput.files[0];
  if (!file) return;
  setBusy(form, true);
  try {
    const body = new FormData();
    body.append("application_id", applicationId);
    body.append("file", file);
    const result = await api("/documents", { method: "POST", body });
    toast(`Uploaded ${file.name} (${formatBytes(result.size_bytes)}).`);
    await openStatus(applicationId);
  } catch (error) {
    toast(error.message, "error");
  } finally {
    setBusy(form, false);
  }
});

els.logout.addEventListener("click", () => {
  saveStudent(null);
  showSignedOut();
  toast("Signed out.");
});

/* ---- startup ---- */

async function checkService() {
  try {
    const [health, instance] = await Promise.all([api("/health"), api("/instance")]);
    els.serviceStatus.textContent = `Service ${health.status} · pod ${instance.instance}`;
  } catch {
    els.serviceStatus.textContent = "Service is not reachable right now.";
  }
}

checkService();
if (student) showSignedIn();
