import { useState } from "react";
import { authErrorMessage } from "../lib/authErrors";
import { supabase } from "../lib/supabase";
import AuthLayout from "./AuthLayout";
import PasswordField from "./PasswordField";

const COPY = {
  login: { title: "Log in to Sift", submit: "Log in", busy: "Logging in…" },
  signup: { title: "Create your account", submit: "Create account", busy: "Creating account…" },
  forgot: { title: "Reset your password", submit: "Email me a reset link", busy: "Sending…" },
};

export default function AuthPage({ configurationError, authError, linkExpired, onLogin }) {
  const [mode, setMode] = useState(linkExpired ? "forgot" : "login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(
    linkExpired ? "That link has expired or was already used. Enter your email to get a new one." : ""
  );
  const [sent, setSent] = useState(null);
  const signup = mode === "signup";
  const forgot = mode === "forgot";
  const copy = COPY[mode];

  async function submit(event) {
    event.preventDefault();
    setError("");

    if (!supabase) {
      setError("Account access is temporarily unavailable. Please try again later.");
      return;
    }
    if (signup && password !== confirmPassword) {
      setError("Those passwords don’t match.");
      return;
    }

    const address = email.trim();
    setBusy(true);
    try {
      if (forgot) {
        const { error: resetError } = await supabase.auth.resetPasswordForEmail(address, {
          redirectTo: window.location.origin,
        });
        if (resetError) throw resetError;
        setSent("reset");
      } else if (signup) {
        const { data, error: signupError } = await supabase.auth.signUp({
          email: address,
          password,
          options: {
            data: name.trim() ? { full_name: name.trim() } : {},
            emailRedirectTo: window.location.origin,
          },
        });
        if (signupError) throw signupError;
        if (!data.session) setSent("confirm");
      } else {
        onLogin?.();
        const { error: loginError } = await supabase.auth.signInWithPassword({
          email: address,
          password,
        });
        if (loginError) throw loginError;
      }
    } catch (requestError) {
      setError(authErrorMessage(requestError));
    } finally {
      setBusy(false);
    }
  }

  function changeMode(nextMode) {
    setMode(nextMode);
    setSent(null);
    setError("");
    setPassword("");
    setConfirmPassword("");
  }

  if (sent) {
    return (
      <AuthLayout>
        <h1>Check your email</h1>
        <p className="auth-lede" role="status">
          {sent === "reset" ? (
            <>If <strong>{email.trim()}</strong> has a Sift account, a link to choose a new password is on its way.</>
          ) : (
            <>We sent a link to <strong>{email.trim()}</strong>. Open it to confirm your account, then log in.</>
          )}
        </p>
        <p className="auth-lede">Nothing after a few minutes? Look in your spam folder.</p>
        <button type="button" className="btn primary auth-submit" onClick={() => changeMode("login")}>
          Back to log in
        </button>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout>
      <h1>{copy.title}</h1>
      <p className="auth-lede">
        {mode === "login" && (
          <>New here? <button type="button" className="link" onClick={() => changeMode("signup")}>Create an account</button></>
        )}
        {signup && (
          <>Already have one? <button type="button" className="link" onClick={() => changeMode("login")}>Log in</button></>
        )}
        {forgot && "Enter the email you signed up with and we’ll send you a link."}
      </p>

      {/* A new key per mode gives the browser's password manager a separate form for each. */}
      <form key={mode} className="auth-form" method="post" onSubmit={submit}>
        {signup && (
          <div className="field">
            <div className="field-label">
              <label htmlFor="name">Your name</label>
              <span>Optional</span>
            </div>
            <input
              id="name"
              name="name"
              type="text"
              autoComplete="name"
              value={name}
              onChange={(event) => setName(event.target.value)}
            />
          </div>
        )}
        <div className="field">
          <div className="field-label"><label htmlFor="email">Email</label></div>
          <input
            id="email"
            name="email"
            type="email"
            autoComplete="username"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
        </div>
        {!forgot && (
          <PasswordField
            id={signup ? "new-password" : "current-password"}
            name="password"
            label="Password"
            aside={signup ? <span>At least 8 characters</span> : (
              <button type="button" className="link" onClick={() => changeMode("forgot")}>Forgot password?</button>
            )}
            autoComplete={signup ? "new-password" : "current-password"}
            minLength={signup ? 8 : undefined}
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        )}
        {signup && (
          <PasswordField
            id="confirm-password"
            name="confirm-password"
            label="Confirm password"
            autoComplete="new-password"
            minLength={8}
            required
            value={confirmPassword}
            onChange={(event) => setConfirmPassword(event.target.value)}
          />
        )}

        {configurationError && (
          <p className="notice" role="status">
            Account access is temporarily unavailable. Please try again later.
          </p>
        )}
        {authError && <p className="notice bad" role="alert">{authError}</p>}
        {error && <p className="notice bad" role="alert">{error}</p>}

        <button className="btn primary auth-submit" type="submit" disabled={busy || !supabase}>
          {busy ? copy.busy : copy.submit}
        </button>
        {forgot && (
          <button type="button" className="link auth-back" onClick={() => changeMode("login")}>Back to log in</button>
        )}
      </form>
    </AuthLayout>
  );
}
