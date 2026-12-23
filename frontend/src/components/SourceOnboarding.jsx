import { useEffect, useState } from "react";
import { chooseLocalFolder, getLocalStatus, startLocalIndex } from "../api";
import Logo from "./Logo";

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
    <main className="setup">
      <header className="setup-header">
        <Logo />
        <span>{user.email}</span>
      </header>

      <div className="page">
        <h1>Where should Sift look?</h1>
        <p className="page-lede">
          Choose what Sift can search. You can skip this now and connect sources any time.
        </p>

        <section className="source">
          <div className="source-head">
            <h2>Folders on this computer</h2>
            <span className="state">
              {local?.sources?.length
                ? `${local.sources.length} selected`
                : local
                  ? "Not connected"
                  : "Checking this computer…"}
            </span>
          </div>
          <p>
            Choose specific folders in the Windows picker. Sift won’t scan your whole computer
            automatically, and you can remove folders at any time.
          </p>
          <p className="fine">
            Matching snippets may be sent to Sift’s configured AI provider to answer searches.
          </p>
          <div className="actions">
            <button className="btn" type="button" onClick={addFolder} disabled={busy}>Choose folders</button>
            {!!local?.sources?.length && (
              <button className="btn" type="button" onClick={indexFolders} disabled={busy}>
                Prepare for search
              </button>
            )}
          </div>
          {error && <p className="notice" role="alert">{error}</p>}
          {message && <p className="notice good" role="status">{message}</p>}
        </section>

        <section className="source">
          <div className="source-head">
            <h2>Google Drive</h2>
            <span className="state">Optional</span>
          </div>
          <p>
            Connect the Google account you choose from Sources after setup. Sift only requests
            read-only Drive access; it does not access your Gmail inbox.
          </p>
        </section>

        <div className="setup-footer">
          <button className="btn primary" type="button" onClick={() => onComplete(local?.sources?.length ? "workspace" : "sources")}>
            {local?.sources?.length ? "Start searching" : "Continue to sources"}
          </button>
          <button className="link" type="button" onClick={() => onComplete("workspace")}>
            I’ll do this later
          </button>
        </div>
      </div>
    </main>
  );
}
