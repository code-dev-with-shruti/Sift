import { createClient } from "@supabase/supabase-js";

const supabaseUrl = import.meta.env.VITE_SUPABASE_URL?.trim();
const supabaseAnonKey = import.meta.env.VITE_SUPABASE_ANON_KEY?.trim();

function isValidSupabaseUrl(value) {
  if (!value) return false;
  try {
    const url = new URL(value);
    return url.protocol === "https:" || url.hostname === "localhost" || url.hostname === "127.0.0.1";
  } catch {
    return false;
  }
}

export const supabaseConfigurationError = !supabaseUrl || !supabaseAnonKey
  ? "Add VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY to frontend/.env.local to enable accounts."
  : !isValidSupabaseUrl(supabaseUrl)
    ? "VITE_SUPABASE_URL must be a valid HTTPS Supabase project URL."
    : "";

// An email link brings its outcome back in the URL hash. createClient() clears a valid hash, so
// this has to be read first.
const linkParams = new URLSearchParams(window.location.hash.slice(1));
export const openedRecoveryLink = linkParams.get("type") === "recovery";
export const linkExpired = linkParams.has("error_code") || linkParams.has("error");
if (linkExpired) {
  window.history.replaceState(null, "", window.location.pathname + window.location.search);
}

export const supabase = supabaseConfigurationError
  ? null
  : createClient(supabaseUrl, supabaseAnonKey, {
      auth: {
        autoRefreshToken: true,
        persistSession: true,
        detectSessionInUrl: true,
      },
    });
