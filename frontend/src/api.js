const BASE = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

async function post(path, body) {
  const res = await fetch(BASE + path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`Request failed (${res.status})`);
  return res.json();
}

export const chat = (session_id, message) => post("/chat", { session_id, message });
export const openFile = (file_id, reveal = false) => post("/open", { file_id, reveal });

export async function getDriveStatus() {
  const res = await fetch(BASE + "/drive/status");
  if (!res.ok) throw new Error(`Request failed (${res.status})`);
  return res.json();
}

export async function connectDrive() {
  const res = await fetch(BASE + "/drive/connect", { method: "POST" });
  const body = await res.json();
  if (!res.ok) throw new Error(body.detail || `Request failed (${res.status})`);
  return body;
}

export async function disconnectDrive() {
  const res = await fetch(BASE + "/drive/disconnect", { method: "POST" });
  const body = await res.json();
  if (!res.ok) throw new Error(body.detail || `Request failed (${res.status})`);
  return body;
}

async function localRequest(path, options = {}) {
  const res = await fetch(BASE + path, options);
  const body = await res.json();
  if (!res.ok) throw new Error(body.detail || `Request failed (${res.status})`);
  return body;
}

export const getLocalStatus = () => localRequest("/local/status");
export const chooseLocalFolder = () => localRequest("/local/sources/select", { method: "POST" });
export const removeLocalFolder = (id) => localRequest(`/local/sources/${id}`, { method: "DELETE" });
export const startLocalIndex = () => localRequest("/local/index", { method: "POST" });

export async function health() {
  try {
    return (await fetch(BASE + "/health")).ok;
  } catch {
    return false;
  }
}
