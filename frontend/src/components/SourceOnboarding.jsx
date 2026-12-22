import { useEffect, useState } from "react";
import { ArrowRight, Check, Code2, FolderOpen, LockKeyhole } from "lucide-react";
import { chooseLocalFolder, getLocalStatus, startLocalIndex } from "../api";
import GoogleDriveIcon from "./GoogleDriveIcon";

export default function SourceOnboarding({ user, onComplete, onLocalStatus }) {
  const [local, setLocal] = useState(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function refreshLocal() {
    const status = await getLocalStatus();
    setLocal(status);
    onLocalStatus(status);
    return status;
  }

  useEffect(() => {
    let active = true;
    getLocalStatus()
      .then((status) => {
        if (active) {
          setLocal(status);
          onLocalStatus(status);
        }
      })
      .catch(() => {
        if (active) {
          setLocal({ sources: [], indexed_files: 0, job: { status: "idle" } });
          setError("Sift’s local app isn’t available yet. You can connect folders later from Sources.");
        }
      });
    return () => {
      active = false;
    };
  }, [onLocalStatus]);

  async function addFolder() {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const result = await chooseLocalFolder();
      if (result.selected) {
        const status = await refreshLocal();
        setMessage(`${status.sources.length} folder${status.sources.length === 1 ? "" : "s"} selected. Sift will only index folders you choose.`);
      }
    } catch (requestError) {
      setError(requestError.message || "Sift couldn’t open the folder picker.");
    } finally {
      setBusy(false);
    }
  }

  async function indexFolders() {
    setBusy(true);
    setError("");
    try {
      await startLocalIndex();
      setMessage("Indexing has started. You can continue while Sift prepares your folders.");
    } catch (requestError) {
      setError(requestError.message || "Sift couldn’t start indexing.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="setup-shell">
      <header className="setup-header">
        <div className="auth-brand">
          <span className="brand-mark" aria-hidden="true"><Code2 size={17} strokeWidth={2.2} /><span /></span>
          <span className="wordmark">Sift</span>
        </div>
        <span className="setup-user">{user.email}</span>
      </header>

      <section className="setup-content">
        <p className="kicker">One quick setup</p>
        <h1>Where should Sift look?</h1>
        <p className="setup-lede">
          Choose what Sift can search. You can skip this now and connect sources any time.
        </p>

        <div className="setup-cards">
          <article className="setup-card">
            <div className="setup-card-icon local-icon"><FolderOpen size={19} /></div>
            <div className="setup-card-copy">
              <div className="setup-card-heading">
                <h2>Folders on this computer</h2>
                <span className="setup-status">
                  {local?.sources?.length
                    ? `${local.sources.length} selected`
                    : local
                      ? "Not connected"
                      : "Checking this computer…"}
                </span>
              </div>
              <p>
                Choose specific folders in the Windows picker. Sift won’t scan your whole computer
                automatically.
              </p>
              <p className="setup-privacy">
                <LockKeyhole size={13} />
                You can remove folders at any time. Matching snippets may be sent to Sift’s configured AI provider to answer searches.
              </p>
              <div className="setup-actions">
                <button className="btn" type="button" onClick={addFolder} disabled={busy}>
                  <FolderOpen size={14} /> Choose folders
                </button>
                {!!local?.sources?.length && (
                  <button className="btn primary" type="button" onClick={indexFolders} disabled={busy}>
                    Prepare for search
                  </button>
                )}
              </div>
            </div>
          </article>

          <article className="setup-card setup-card-muted">
            <div className="setup-card-icon drive-icon"><GoogleDriveIcon size={23} /></div>
            <div className="setup-card-copy">
              <div className="setup-card-heading">
                <h2>Google Drive</h2>
                <span className="setup-status">Optional</span>
              </div>
              <p>
                Connect the Google account you choose from Sources after setup. Sift only requests
                read-only Drive access; it does not access your Gmail inbox.
              </p>
            </div>
          </article>
        </div>

        {error && <p className="source-message" role="alert">{error}</p>}
        {message && <p className="setup-feedback" role="status"><Check size={15} />{message}</p>}

        <div className="setup-footer">
          <button className="text-btn" type="button" onClick={() => onComplete("workspace")}>
            I’ll do this later
          </button>
          <button className="btn primary" type="button" onClick={() => onComplete(local?.sources?.length ? "workspace" : "sources")}>
            {local?.sources?.length ? "Go to my workspace" : "Continue to sources"}
            <ArrowRight size={15} />
          </button>
        </div>
      </section>
    </main>
  );
}
