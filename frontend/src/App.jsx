import "@fontsource-variable/schibsted-grotesk";
import { useCallback, useEffect, useRef, useState } from "react";
import { Moon, PanelRight, Sun } from "lucide-react";
import { chat, connectDrive, disconnectDrive, getDriveStatus, getLocalStatus, health } from "./api";
import Sidebar from "./components/Sidebar";
import RestingMosaic from "./components/RestingMosaic";
import Welcome, { Examples } from "./components/Welcome";
import Composer from "./components/Composer";
import Conversation from "./components/Conversation";
import ContextPanel from "./components/ContextPanel";
import Sources from "./components/Sources";
import AuthPage from "./components/AuthPage";
import ResetPassword from "./components/ResetPassword";
import Logo from "./components/Logo";
import SourceOnboarding from "./components/SourceOnboarding";
import { keyOf } from "./lib/results";
import { isIndexing } from "./lib/searchStatus";
import { linkExpired, openedRecoveryLink, supabase, supabaseConfigurationError } from "./lib/supabase";

const SESSION_KEY = "sift-session";
const RECENT_KEY = "sift-recent";
const THEME_KEY = "sift-theme";
// Kept for the tab so that a reload doesn't skip the new password form.
const RECOVERY_KEY = "sift-resetting-password";
const STATUS = ["Searching your files…", "Reading the closest ones…", "Putting the best first…"];

function userStorageKey(key, userId) {
  return `${key}:${userId}`;
}

function getSession(userId) {
  const key = userStorageKey(SESSION_KEY, userId);
  let id = localStorage.getItem(key);
  if (!id) {
    id = crypto.randomUUID();
    localStorage.setItem(key, id);
  }
  return id;
}

function loadRecent(userId) {
  try {
    return JSON.parse(localStorage.getItem(userStorageKey(RECENT_KEY, userId))) || [];
  } catch {
    return [];
  }
}

function getTheme() {
  return localStorage.getItem(THEME_KEY) === "light" ? "light" : "dark";
}

function App() {
  const [authSession, setAuthSession] = useState(null);
  const [authLoading, setAuthLoading] = useState(Boolean(supabase));
  const [authError, setAuthError] = useState("");
  const [resetting, setResetting] = useState(
    () => openedRecoveryLink || sessionStorage.getItem(RECOVERY_KEY) === "true"
  );
  const [badLink, setBadLink] = useState(linkExpired);
  const [theme, setTheme] = useState(getTheme);
  const [setupDismissedFor, setSetupDismissedFor] = useState(null);
  const [setupInitialView, setSetupInitialView] = useState("workspace");
  const [local, setLocal] = useState(null);
  const onLocalStatus = useCallback((status) => setLocal(status), []);

  useEffect(() => {
    if (resetting) sessionStorage.setItem(RECOVERY_KEY, "true");
    else sessionStorage.removeItem(RECOVERY_KEY);
  }, [resetting]);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem(THEME_KEY, theme);
  }, [theme]);

  useEffect(() => {
    if (!supabase) return undefined;
    let active = true;
    const applySession = (nextSession) => {
      if (!active) return;
      setAuthSession(nextSession);
      if (nextSession?.user) setAuthError("");
    };

    const { data: { subscription } } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      applySession(nextSession);
      setAuthLoading(false);
    });

    supabase.auth.getSession()
      .then(({ data, error }) => {
        if (!active) return;
        if (error) setAuthError(error.message);
        applySession(data.session);
        setAuthLoading(false);
      })
      .catch((error) => {
        if (!active) return;
        setAuthError(error.message || "Sift couldn’t check your sign-in. Try again.");
        setAuthLoading(false);
      });

    return () => {
      active = false;
      subscription.unsubscribe();
    };
  }, []);

  async function signOut() {
    if (!supabase) return;
    try {
      const { error } = await supabase.auth.signOut();
      if (error) {
        setAuthError(error.message);
        return error.message;
      }
      return null;
    } catch (error) {
      const message = error.message || "Sift couldn’t sign you out. Try again.";
      setAuthError(message);
      return message;
    }
  }

  function completeSetup(nextView) {
    localStorage.setItem(`sift-onboarded:${authSession.user.id}`, "true");
    setSetupInitialView(nextView);
    setSetupDismissedFor(authSession.user.id);
  }

  if (!supabase) {
    return <AuthPage configurationError={supabaseConfigurationError} />;
  }
  if (authLoading) {
    return (
      <main className="auth-loading">
        <Logo />
        <p>Opening Sift…</p>
      </main>
    );
  }
  if (!authSession?.user) {
    return (
      <AuthPage
        authError={authError}
        linkExpired={badLink || resetting}
        onLogin={() => {
          setBadLink(false);
          setResetting(false);
        }}
      />
    );
  }
  if (resetting) {
    return <ResetPassword email={authSession.user.email} onDone={() => setResetting(false)} />;
  }

  const user = authSession.user;
  const setupComplete = localStorage.getItem(`sift-onboarded:${user.id}`) === "true"
    || setupDismissedFor === user.id;
  if (!setupComplete) {
    return (
      <SourceOnboarding
        user={user}
        onComplete={completeSetup}
        onLocalStatus={onLocalStatus}
      />
    );
  }

  return (
    <Workspace
      key={user.id}
      user={user}
      onSignOut={signOut}
      accountError={authError}
      initialView={setupDismissedFor === user.id ? setupInitialView : "workspace"}
      local={local}
      onLocalStatus={onLocalStatus}
      theme={theme}
      onTheme={setTheme}
    />
  );
}

function Workspace({ theme, onTheme, user, onSignOut, accountError, initialView, local, onLocalStatus }) {
  const [session, setSession] = useState(() => getSession(user.id));
  const [view, setView] = useState(initialView);
  const [turns, setTurns] = useState([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [step, setStep] = useState(0);
  const [online, setOnline] = useState(true);
  const [recent, setRecent] = useState(() => loadRecent(user.id));
  const [drive, setDrive] = useState({ state: "checking", message: "Checking Google Drive status…" });
  const [selectedKey, setSelectedKey] = useState(null);
  const [ctxOpen, setCtxOpen] = useState(true);
  const [signOutConfirmOpen, setSignOutConfirmOpen] = useState(false);
  const [signOutBusy, setSignOutBusy] = useState(false);
  const [signOutError, setSignOutError] = useState("");
  const input = useRef(null);
  const end = useRef(null);
  const signOutDialog = useRef(null);

  // The newest search that returned files drives the details panel.
  const activeTurn = [...turns].reverse().find((t) => t.role === "sift" && t.results);
  const list = activeTurn?.results ?? [];
  const selectedIndex = Math.max(0, list.findIndex((r) => keyOf(r) === selectedKey));
  const selected = list[selectedIndex] ?? null;
  const empty = turns.length === 0;
  const showContext = view === "workspace" && ctxOpen && selected;

  useEffect(() => {
    let active = true;
    health().then((status) => {
      if (active) setOnline(status);
    });
    getLocalStatus().then(onLocalStatus).catch(() => onLocalStatus(null));
    return () => {
      active = false;
    };
  }, [onLocalStatus]);

  // The Sources page checks on its own while it's open.
  const watchIndexing = isIndexing(local) && view !== "sources";
  useEffect(() => {
    if (!watchIndexing) return undefined;
    const timer = setInterval(() => {
      getLocalStatus().then(onLocalStatus).catch(() => {});
    }, 3000);
    return () => clearInterval(timer);
  }, [watchIndexing, onLocalStatus]);

  useEffect(() => {
    const dialog = signOutDialog.current;
    if (!dialog) return;

    if (signOutConfirmOpen && !dialog.open) dialog.showModal();
    if (!signOutConfirmOpen && dialog.open) dialog.close();
  }, [signOutConfirmOpen]);

  useEffect(() => {
    if (drive.state === "disconnecting") return undefined;

    let active = true;
    const refresh = async () => {
      try {
        const status = await getDriveStatus();
        if (active) setDrive(status);
      } catch {
        if (active) {
          setDrive({
            state: "unavailable",
            message: "Google Drive status is temporarily unavailable.",
          });
        }
      }
    };

    refresh();
    const timer = drive.state === "connecting" ? setInterval(refresh, 1500) : null;
    return () => {
      active = false;
      if (timer) clearInterval(timer);
    };
  }, [drive.state]);

  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" });
  }, [turns, busy]);

  useEffect(() => {
    if (!busy) return;
    const t = setInterval(() => setStep((s) => (s + 1) % STATUS.length), 2200);
    return () => clearInterval(t);
  }, [busy]);

  useEffect(() => {
    const onKey = (e) => {
      if (e.key === "/" && document.activeElement !== input.current && view === "workspace") {
        e.preventDefault();
        input.current?.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [view]);

  function remember(q) {
    setRecent((prev) => {
      const next = [q, ...prev.filter((x) => x !== q)].slice(0, 8);
      localStorage.setItem(userStorageKey(RECENT_KEY, user.id), JSON.stringify(next));
      return next;
    });
  }

  async function send(message) {
    const q = message.trim();
    if (!q || busy) return;
    setView("workspace");
    setText("");
    setStep(0);
    setBusy(true);
    setTurns((t) => [...t, { role: "you", text: q }]);
    remember(q);
    try {
      const out = await chat(session, q);
      setOnline(true);
      const results = out.intent === "new_search" && out.results?.length ? out.results : null;
      setTurns((t) => [...t, { role: "sift", text: out.answer, results, query: q }]);
      if (results) setSelectedKey(keyOf(results[0]));
    } catch (error) {
      const signedOut = error.status === 401;
      setOnline(signedOut);
      setTurns((t) => [
        ...t,
        {
          role: "sift",
          error: true,
          text: signedOut
            ? "Your sign-in is no longer valid. Sign out, then sign in again to keep searching."
            : "Sift can’t search right now. Please try again in a moment.",
        },
      ]);
    } finally {
      setBusy(false);
      input.current?.focus();
    }
  }

  async function connectGoogleDrive() {
    setDrive({ state: "connecting", message: "Starting Google sign-in…" });
    try {
      setDrive(await connectDrive());
    } catch (error) {
      setDrive({
        state: "error",
        message: error.message || "Google Drive could not be connected.",
      });
    }
  }

  async function disconnectGoogleDrive() {
    const previousDrive = drive;
    setDrive({ ...drive, state: "disconnecting", message: "Revoking Google Drive access…" });
    try {
      setDrive(await disconnectDrive());
    } catch (error) {
      setDrive(previousDrive);
      throw error;
    }
  }

  function requestSignOut() {
    setSignOutError("");
    setSignOutConfirmOpen(true);
  }

  function cancelSignOut() {
    if (signOutBusy) return;
    setSignOutConfirmOpen(false);
    setSignOutError("");
  }

  async function confirmSignOut() {
    if (signOutBusy) return;
    setSignOutBusy(true);
    setSignOutError("");
    const error = await onSignOut();
    if (error) {
      setSignOutError(error);
      setSignOutBusy(false);
    } else {
      setSignOutConfirmOpen(false);
      setSignOutBusy(false);
    }
  }

  function newSearch() {
    const id = crypto.randomUUID();
    localStorage.setItem(userStorageKey(SESSION_KEY, user.id), id);
    setSession(id);
    setTurns([]);
    setSelectedKey(null);
    setView("workspace");
    input.current?.focus();
  }

  return (
    <div className={`app ${showContext ? "with-context" : ""}`}>
      <Sidebar
        view={view}
        onView={setView}
        onNew={newSearch}
        recent={recent}
        onRecent={send}
        online={online}
        drive={drive}
        user={user}
        onSignOut={requestSignOut}
        local={local}
      />

      <main className={`workspace ${empty && view === "workspace" ? "is-empty" : ""}`}>
        {empty && view === "workspace" && <RestingMosaic active={!text} theme={theme} />}
        <header className="topbar" data-keep-clear>
          <span className="crumb">
            {view === "workspace" ? (activeTurn ? activeTurn.query : "New search") : view === "sources" ? "Sources" : "Settings"}
          </span>
          <div className="topbar-actions">
            {view === "workspace" && list.length > 0 && (
              <button
                className="icon-btn"
                onClick={() => setCtxOpen((o) => !o)}
                aria-pressed={ctxOpen}
                aria-label="Toggle details panel"
                title="Toggle details panel"
              >
                <PanelRight size={18} strokeWidth={1.75} />
              </button>
            )}
            <button
              className="icon-btn"
              onClick={() => onTheme(theme === "dark" ? "light" : "dark")}
              aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
              title={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
            >
              {theme === "dark" ? <Sun size={18} strokeWidth={1.75} /> : <Moon size={18} strokeWidth={1.75} />}
            </button>
          </div>
        </header>

        {view === "workspace" ? (
          <>
            <div className="scroll">
              {empty ? (
                <Welcome />
              ) : (
                <Conversation
                  turns={turns}
                  selectedKey={selectedKey}
                  onSelect={setSelectedKey}
                  onAsk={send}
                  busy={busy}
                  status={STATUS[step]}
                />
              )}
              {!empty && <div className="conversation-end" ref={end} />}
            </div>

            <Composer
              ref={input}
              value={text}
              onChange={setText}
              onSubmit={() => send(text)}
              busy={busy}
              docked={!empty}
            />
            {empty && <Examples onPick={send} />}
          </>
        ) : view === "sources" ? (
          <Sources
            drive={drive}
            siftEmail={user.email}
            onConnect={connectGoogleDrive}
            onDisconnect={disconnectGoogleDrive}
            onLocalStatus={onLocalStatus}
          />
        ) : (
          <div className="page-scroll">
            <div className="page">
              <h1>Settings</h1>
              <section className="setting">
                <h2 id="theme-label">Theme</h2>
                <div className="choice" role="group" aria-labelledby="theme-label">
                  {["light", "dark"].map((option) => (
                    <button key={option} onClick={() => onTheme(option)} aria-pressed={theme === option}>
                      {option === "light" ? "Light" : "Dark"}
                    </button>
                  ))}
                </div>
              </section>
              <section className="setting">
                <div>
                  <h2>Account</h2>
                  <p>{user.email}</p>
                </div>
                <button className="btn" onClick={requestSignOut}>Sign out</button>
              </section>
              {accountError && <p className="notice bad" role="alert">{accountError}</p>}
            </div>
          </div>
        )}
      </main>

      {showContext && (
        <ContextPanel
          item={selected}
          position={selectedIndex + 1}
          onClose={() => setCtxOpen(false)}
          onAsk={send}
        />
      )}

      <dialog
        ref={signOutDialog}
        className="signout-dialog"
        aria-labelledby="signout-title"
        aria-describedby="signout-description"
        onCancel={(event) => {
          event.preventDefault();
          cancelSignOut();
        }}
      >
        <h2 id="signout-title">Sign out of Sift?</h2>
        <p id="signout-description">
          You’ll need to sign in again to use Sift. Your local folders and Google Drive connection
          will stay configured on this computer.
        </p>
        {signOutError && <p className="notice bad" role="alert">{signOutError}</p>}
        <div className="actions">
          <button
            type="button"
            className="btn"
            onClick={cancelSignOut}
            disabled={signOutBusy}
            autoFocus
          >
            Cancel
          </button>
          <button
            type="button"
            className="btn primary"
            onClick={confirmSignOut}
            disabled={signOutBusy}
          >
            {signOutBusy ? "Signing out…" : "Sign out"}
          </button>
        </div>
      </dialog>
    </div>
  );
}

export default App;
