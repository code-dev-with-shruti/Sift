import { useState } from "react";
import { ArrowRight, Check, Code2, LockKeyhole, Mail, Sparkles } from "lucide-react";
import { supabase } from "../lib/supabase";

export default function AuthPage({ configurationError, authError }) {
  const [mode, setMode] = useState("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const signup = mode === "signup";

  async function submit(event) {
    event.preventDefault();
    setError("");
    setMessage("");

    if (!supabase) {
      setError("Account access is temporarily unavailable. Please try again later.");
      return;
    }
    if (signup && password !== confirmPassword) {
      setError("Those passwords don’t match.");
      return;
    }

    setBusy(true);
    try {
      if (signup) {
        const { data, error: signupError } = await supabase.auth.signUp({
          email: email.trim(),
          password,
          options: {
            data: name.trim() ? { full_name: name.trim() } : {},
            emailRedirectTo: window.location.origin,
          },
        });
        if (signupError) throw signupError;
        if (!data.session) {
          setMessage("Check your email to confirm your account, then come back to sign in.");
        }
      } else {
        const { error: loginError } = await supabase.auth.signInWithPassword({
          email: email.trim(),
          password,
        });
        if (loginError) throw loginError;
      }
    } catch (requestError) {
      setError(requestError.message || "Sift couldn’t complete that request. Try again.");
    } finally {
      setBusy(false);
    }
  }

  function changeMode(nextMode) {
    setMode(nextMode);
    setError("");
    setMessage("");
    setPassword("");
    setConfirmPassword("");
  }

  return (
    <main className="auth-shell">
      <section className="auth-story" aria-label="About Sift">
        <div className="auth-brand">
          <span className="brand-mark" aria-hidden="true">
            <Code2 size={17} strokeWidth={2.2} />
            <span />
          </span>
          <span className="wordmark">Sift</span>
        </div>

        <div className="auth-story-copy">
          <p className="kicker"><Sparkles size={13} /> Your work, within reach</p>
          <h1>Remember the idea.<br /><span>Find the file.</span></h1>
          <p>
            Search across the work you choose to connect, using the words you remember—not just the
            filename.
          </p>
          <div className="auth-benefits">
            <div><Check size={15} /><span>Search inside documents and screenshots</span></div>
            <div><Check size={15} /><span>Bring selected folders and Google Drive together</span></div>
            <div><Check size={15} /><span>You choose what Sift can access</span></div>
          </div>
        </div>

        <div className="auth-art" aria-hidden="true">
          <div className="auth-orbit orbit-one" />
          <div className="auth-orbit orbit-two" />
          <div className="auth-art-core"><Code2 size={27} /></div>
          <span className="auth-file file-one">brief.pdf</span>
          <span className="auth-file file-two">ideas.md</span>
          <span className="auth-file file-three">review.docx</span>
        </div>

        <p className="auth-privacy"><LockKeyhole size={13} /> You choose which sources Sift can access.</p>
      </section>

      <section className="auth-panel">
        <div className="auth-form-wrap">
          <div className="auth-mobile-brand">
            <span className="brand-mark" aria-hidden="true">
              <Code2 size={17} strokeWidth={2.2} />
              <span />
            </span>
            <span className="wordmark">Sift</span>
          </div>
          <p className="auth-eyebrow">{signup ? "A clearer way to find your work" : "Welcome back"}</p>
          <h2>{signup ? "Create your account" : "Sign in to Sift"}</h2>
          <p className="auth-subtitle">
            {signup
              ? "Start with an account. You’ll choose your sources next."
              : "Pick up where your work left off."}
          </p>

          <div className="auth-tabs" role="tablist" aria-label="Account action">
            <button
              type="button"
              role="tab"
              aria-selected={!signup}
              className={!signup ? "active" : ""}
              onClick={() => changeMode("login")}
            >
              Log in
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={signup}
              className={signup ? "active" : ""}
              onClick={() => changeMode("signup")}
            >
              Sign up
            </button>
          </div>

          <form className="auth-form" onSubmit={submit}>
            {signup && (
              <label>
                <span>Your name <small>Optional</small></span>
                <input
                  type="text"
                  autoComplete="name"
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                  placeholder="How should we address you?"
                />
              </label>
            )}
            <label>
              <span>Email address</span>
              <span className="auth-input-wrap">
                <Mail size={16} aria-hidden="true" />
                <input
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  placeholder="you@example.com"
                />
              </span>
            </label>
            <label>
              <span>Password</span>
              <span className="auth-input-wrap">
                <LockKeyhole size={16} aria-hidden="true" />
                <input
                  type="password"
                  autoComplete={signup ? "new-password" : "current-password"}
                  minLength={signup ? 8 : undefined}
                  required
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  placeholder={signup ? "At least 8 characters" : "Enter your password"}
                />
              </span>
            </label>
            {signup && (
              <label>
                <span>Confirm password</span>
                <span className="auth-input-wrap">
                  <LockKeyhole size={16} aria-hidden="true" />
                  <input
                    type="password"
                    autoComplete="new-password"
                    minLength={8}
                    required
                    value={confirmPassword}
                    onChange={(event) => setConfirmPassword(event.target.value)}
                    placeholder="Enter your password again"
                  />
                </span>
              </label>
            )}

            {configurationError && (
              <p className="auth-notice" role="status">
                Account access is temporarily unavailable. Please try again later.
              </p>
            )}
            {authError && <p className="auth-error" role="alert">{authError}</p>}
            {error && <p className="auth-error" role="alert">{error}</p>}
            {message && <p className="auth-success" role="status">{message}</p>}

            <button className="auth-submit" type="submit" disabled={busy || !supabase}>
              {busy ? "Please wait…" : signup ? "Create account" : "Log in"}
              {!busy && <ArrowRight size={16} />}
            </button>
          </form>

          <p className="auth-consent">
            By continuing, you agree to use Sift only with sources you have permission to access.
          </p>
        </div>
      </section>
    </main>
  );
}
