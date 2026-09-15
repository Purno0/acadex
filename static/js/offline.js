/* Offline Learning: IndexedDB + sync + online status */

const DB_NAME = "acadex-offline";
const DB_VERSION = 1;
const STORE_MATERIALS = "materials";
const STORE_TASKS = "recovery_tasks";
const STORE_PROGRESS = "progress";
const STORE_NOTES = "notes";
const STORE_META = "meta";

function openDB() {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, DB_VERSION);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(STORE_MATERIALS)) {
        db.createObjectStore(STORE_MATERIALS, { keyPath: "id" });
      }
      if (!db.objectStoreNames.contains(STORE_TASKS)) {
        db.createObjectStore(STORE_TASKS, { keyPath: "id" });
      }
      if (!db.objectStoreNames.contains(STORE_PROGRESS)) {
        db.createObjectStore(STORE_PROGRESS, { keyPath: "task_id" });
      }
      if (!db.objectStoreNames.contains(STORE_NOTES)) {
        db.createObjectStore(STORE_NOTES, { keyPath: "id", autoIncrement: true });
      }
      if (!db.objectStoreNames.contains(STORE_META)) {
        db.createObjectStore(STORE_META, { keyPath: "key" });
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

function txDone(tx) {
  return new Promise((resolve, reject) => {
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
    tx.onabort = () => reject(tx.error);
  });
}

async function putAll(storeName, items) {
  const db = await openDB();
  const tx = db.transaction(storeName, "readwrite");
  const store = tx.objectStore(storeName);
  items.forEach((item) => store.put(item));
  await txDone(tx);
  db.close();
}

async function getAll(storeName) {
  const db = await openDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(storeName, "readonly");
    const req = tx.objectStore(storeName).getAll();
    req.onsuccess = () => {
      db.close();
      resolve(req.result || []);
    };
    req.onerror = () => {
      db.close();
      reject(req.error);
    };
  });
}

async function putOne(storeName, item) {
  const db = await openDB();
  const tx = db.transaction(storeName, "readwrite");
  tx.objectStore(storeName).put(item);
  await txDone(tx);
  db.close();
}

async function setMeta(key, value) {
  await putOne(STORE_META, { key, value });
}

async function getMeta(key) {
  const db = await openDB();
  return new Promise((resolve) => {
    const tx = db.transaction(STORE_META, "readonly");
    const req = tx.objectStore(STORE_META).get(key);
    req.onsuccess = () => {
      db.close();
      resolve(req.result ? req.result.value : null);
    };
    req.onerror = () => {
      db.close();
      resolve(null);
    };
  });
}

function setOnlineBadge(isOnline) {
  const badge = document.getElementById("online-status");
  if (!badge) return;
  if (isOnline) {
    badge.classList.remove("offline");
    badge.innerHTML = '<span class="dot"></span> ONLINE';
  } else {
    badge.classList.add("offline");
    badge.innerHTML = '<span class="dot"></span> OFFLINE MODE';
  }
}

async function checkServerOnline() {
  try {
    const res = await fetch("/api/ping?t=" + Date.now(), {
      cache: "no-store",
      headers: { Accept: "application/json" },
    });
    if (!res.ok) return false;
    const data = await res.json();
    return data && data.ok === true;
  } catch {
    return false;
  }
}

async function updateOnlineUI() {
  const isOnline = await checkServerOnline();
  setOnlineBadge(isOnline);
  const syncMeta = document.getElementById("last-sync");
  const ts = await getMeta("last_sync");
  if (syncMeta) {
    syncMeta.textContent = ts ? `Last sync: ${ts}` : "Not synced yet";
  }
  return isOnline;
}

async function saveMaterialsForOffline() {
  const isOnline = await checkServerOnline();
  if (!isOnline) {
    alert("You must be online to save materials.");
    return;
  }
  const [materialsRes, tasksRes] = await Promise.all([
    fetch("/api/materials"),
    fetch("/api/recovery-tasks"),
  ]);
  if (!materialsRes.ok || !tasksRes.ok) {
    alert("Could not save materials. Are you logged in?");
    return;
  }
  const materials = await materialsRes.json();
  const tasks = await tasksRes.json();
  await putAll(STORE_MATERIALS, materials);
  await putAll(STORE_TASKS, tasks);
  const now = new Date().toLocaleString();
  await setMeta("last_saved", now);
  // Cache material pages via Cache API
  if ("caches" in window) {
    const cache = await caches.open("acadex-materials-v1");
    const urls = materials.map((m) => `/materials/${m.id}`);
    urls.push("/offline", "/student/recovery", "/static/css/style.css", "/static/js/offline.js");
    await cache.addAll(urls.filter(Boolean));
  }
  alert(`Saved ${materials.length} materials and ${tasks.length} recovery tasks for offline use.`);
  renderOfflineLists();
  updateOnlineUI();
}

async function saveTaskProgress(taskId, status, progress) {
  await putOne(STORE_PROGRESS, {
    task_id: taskId,
    status: status || "Completed",
    progress: progress ?? 100,
    updated_at: new Date().toISOString(),
    pending_sync: true,
  });
  // Also update local task copy
  const tasks = await getAll(STORE_TASKS);
  const task = tasks.find((t) => t.id === taskId);
  if (task) {
    task.status = status || "Completed";
    task.progress = progress ?? 100;
    await putOne(STORE_TASKS, task);
  }
  if (await checkServerOnline()) {
    await syncProgress();
  } else {
    alert("Progress saved locally. It will sync when you are back online.");
  }
  renderOfflineLists();
}

async function syncProgress() {
  if (!(await checkServerOnline())) return { ok: false, reason: "offline" };
  const all = await getAll(STORE_PROGRESS);
  const pending = all.filter((p) => p.pending_sync);
  if (!pending.length) {
    const now = new Date().toLocaleString();
    await setMeta("last_sync", now);
    updateOnlineUI();
    return { ok: true, synced: 0 };
  }
  const res = await fetch("/api/sync", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      progress: pending.map((p) => ({
        task_id: p.task_id,
        status: p.status,
        progress: p.progress,
      })),
    }),
  });
  if (!res.ok) return { ok: false };
  const data = await res.json();
  for (const p of pending) {
    p.pending_sync = false;
    await putOne(STORE_PROGRESS, p);
  }
  await setMeta("last_sync", data.synced_at || new Date().toLocaleString());
  updateOnlineUI();
  return data;
}

async function renderOfflineLists() {
  const matEl = document.getElementById("offline-materials");
  const taskEl = document.getElementById("offline-tasks");
  if (!matEl && !taskEl) return;

  const materials = await getAll(STORE_MATERIALS);
  const tasks = await getAll(STORE_TASKS);
  const progress = await getAll(STORE_PROGRESS);
  const progMap = Object.fromEntries(progress.map((p) => [p.task_id, p]));

  if (matEl) {
    if (!materials.length) {
      matEl.innerHTML = '<p class="empty">No materials saved yet. Click “Save for Offline” while online.</p>';
    } else {
      matEl.innerHTML = materials
        .map(
          (m) => `
        <div class="card" style="margin-bottom:0.75rem">
          <div class="card-header">
            <h3>${escapeHtml(m.title)}</h3>
            <span class="badge badge-info">${escapeHtml(m.material_type)}</span>
          </div>
          <p class="muted">${escapeHtml(m.subject)}</p>
          <pre class="material-content" style="max-height:160px;overflow:auto">${escapeHtml(m.content)}</pre>
          <a class="btn btn-secondary btn-sm" href="/materials/${m.id}">Open</a>
        </div>`
        )
        .join("");
    }
  }

  if (taskEl) {
    if (!tasks.length) {
      taskEl.innerHTML = '<p class="empty">No recovery tasks saved for offline.</p>';
    } else {
      taskEl.innerHTML = tasks
        .map((t) => {
          const p = progMap[t.id];
          const status = (p && p.status) || t.status || "Pending";
          const prog = (p && p.progress) || t.progress || 0;
          return `
          <div class="card" style="margin-bottom:0.75rem">
            <div class="card-header">
              <h3>Day ${t.day_number}: ${escapeHtml(t.title)}</h3>
              <span class="badge ${status === "Completed" ? "badge-improving" : "badge-watch"}">${escapeHtml(status)}</span>
            </div>
            <p class="muted">${escapeHtml(t.subject)} · ${escapeHtml(t.task_type)}</p>
            <p>${escapeHtml(t.content || "")}</p>
            <div class="progress-bar"><span style="width:${prog}%"></span></div>
            <div style="margin-top:0.75rem;display:flex;gap:0.5rem;flex-wrap:wrap">
              <button class="btn btn-sm" onclick="window.AcadexOffline.completeTask(${t.id})">Mark Complete</button>
            </div>
          </div>`;
        })
        .join("");
    }
  }
}

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

async function registerSW() {
  if (!("serviceWorker" in navigator)) return;
  try {
    const regs = await navigator.serviceWorker.getRegistrations();
    await Promise.all(regs.map((r) => r.unregister()));
  } catch (e) {
    console.warn("SW unregister failed", e);
  }
}

async function repairHijackedPages() {
  await registerSW();
}

window.AcadexOffline = {
  saveMaterialsForOffline,
  syncProgress,
  completeTask: (id) => saveTaskProgress(id, "Completed", 100),
  renderOfflineLists,
  getMaterials: () => getAll(STORE_MATERIALS),
  getTasks: () => getAll(STORE_TASKS),
};

document.addEventListener("DOMContentLoaded", () => {
  updateOnlineUI();
  repairHijackedPages();
  renderOfflineLists();
  setInterval(updateOnlineUI, 8000);
  window.addEventListener("focus", updateOnlineUI);
  window.addEventListener("online", async () => {
    const isOnline = await updateOnlineUI();
    if (!isOnline) return;
    const result = await syncProgress();
    if (result && result.ok && result.synced > 0) {
      const note = document.getElementById("sync-toast");
      if (note) {
        note.textContent = `Synced ${result.synced} offline progress item(s).`;
        note.style.display = "block";
      }
    }
  });
  window.addEventListener("offline", async () => {
    // Confirm with the server — some browsers fire "offline" even on localhost.
    const isOnline = await checkServerOnline();
    setOnlineBadge(isOnline);
  });
});
