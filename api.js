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

export async function health() {
  try {
    return (await fetch(BASE + "/health")).ok;
  } catch {
    return false;
  }
}
