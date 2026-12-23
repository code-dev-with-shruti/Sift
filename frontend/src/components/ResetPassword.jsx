import { useState } from "react";
import { authErrorMessage } from "../lib/authErrors";
import { supabase } from "../lib/supabase";
import AuthLayout from "./AuthLayout";
import PasswordField from "./PasswordField";

export default function ResetPassword({ email, onDone }) {
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setError("");
    if (password !== confirmPassword) {
      setError("Those passwords don’t match.");
      return;
    }

    setBusy(true);
    try {
      const { error: updateError } = await supabase.auth.updateUser({ password });
      if (updateError) throw updateError;
      // Whoever knew the old password shouldn't stay signed in. The new password is already
      // saved, so a failure here is not worth reporting as one.
      await supabase.auth.signOut({ scope: "others" }).catch(() => {});
      setSaved(true);
    } catch (requestError) {
      setError(authErrorMessage(requestError));
    } finally {
      setBusy(false);
    }
  }

  if (saved) {
    return (
      <AuthLayout>
        <h1>Password changed</h1>
        <p className="auth-lede" role="status">Use the new one next time you log in to Sift.</p>
        <button type="button" className="btn primary auth-submit" onClick={onDone}>Continue to Sift</button>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout>
      <h1>Choose a new password</h1>
      <p className="auth-lede">For <strong>{email}</strong></p>
      <form className="auth-form" method="post" onSubmit={submit}>
        {/* Tells the browser's password manager which saved login to update. */}
        <input type="text" name="email" autoComplete="username" value={email} readOnly hidden />
        <PasswordField
          id="new-password"
          name="new-password"
          label="New password"
          aside={<span>At least 8 characters</span>}
          autoComplete="new-password"
          minLength={8}
          required
          autoFocus
          value={password}
          onChange={(event) => setPassword(event.target.value)}
        />
        <PasswordField
          id="confirm-password"
          name="confirm-password"
          label="Confirm new password"
          autoComplete="new-password"
          minLength={8}
          required
          value={confirmPassword}
          onChange={(event) => setConfirmPassword(event.target.value)}
        />
        {error && <p className="notice bad" role="alert">{error}</p>}
        <button className="btn primary auth-submit" type="submit" disabled={busy}>
          {busy ? "Saving…" : "Save new password"}
        </button>
        <button type="button" className="link auth-back" onClick={onDone} disabled={busy}>
          Keep my old password
        </button>
      </form>
    </AuthLayout>
  );
}
