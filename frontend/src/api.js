import { supabase } from "./lib/supabase";

const BASE = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

// Every call except /health sends the Supabase access token, which the backend verifies.
async function request(method, path, body) {
  // getSession() refreshes an expired token before returning it.
  const { data } = await supabase.auth.getSession();
  const headers = {};
  if (data.session) headers.Authorization = `Bearer ${data.session.access_token}`;
  if (body) headers["Content-Type"] = "application/json";

  const res = await fetch(BASE + path, { method, headers, body: body && JSON.stringify(body) });
  const result = await res.json().catch(() => null);
  if (!res.ok) {
    const detail = typeof result?.detail === "string" ? result.detail : null;
    const error = new Error(detail || `Request failed (${res.status})`);
    error.status = res.status;
    throw error;
  }
  return result;
}

export const chat = (session_id, message) => request("POST", "/chat", { session_id, message });
export const openFile = (file_id, reveal = false) => request("POST", "/open", { file_id, reveal });

export const getDriveStatus = () => request("GET", "/drive/status");
export const connectDrive = () => request("POST", "/drive/connect");
export const disconnectDrive = () => request("POST", "/drive/disconnect");

export const getLocalStatus = () => request("GET", "/local/status");
export const chooseLocalFolder = () => request("POST", "/local/sources/select");
export const removeLocalFolder = (id) => request("DELETE", `/local/sources/${id}`);
export const startLocalIndex = () => request("POST", "/local/index");

export async function health() {
  try {
    return (await fetch(BASE + "/health")).ok;
  } catch {
    return false;
  }
}
