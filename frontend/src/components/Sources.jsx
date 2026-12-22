import { useEffect, useState } from "react";
import { ExternalLink, FolderOpen, Unlink, X } from "lucide-react";
import GoogleDriveIcon from "./GoogleDriveIcon";
import {
  chooseLocalFolder,
  getLocalStatus,
  removeLocalFolder,
  startLocalIndex,
} from "../api";

const ACTIVE_INDEX_STATES = ["scanning", "extracting", "embedding"];

function driveButtonLabel(state) {
  if (state === "connected") return "Connected";
  if (state === "connecting") return "Waiting for Google…";
  if (state === "needs_auth") return "Reconnect Google Drive";
  if (state === "error") return "Try again";
  return "Connect Google Drive";
}

function indexMessage(job) {
  if (job.status === "scanning") return "Finding supported files in your folders…";
  if (job.status === "extracting") return "Reading files and preparing their contents…";
  if (job.status === "embedding") return "Preparing semantic search…";
  if (job.status === "completed") {
    return job.files_processed ? "Your folders are ready to search." : "No supported files were found in those folders.";
  }
  if (job.status === "interrupted") return "Indexing stopped before it finished. Start again to continue.";
  if (job.status === "failed") return job.error;
  return "Choose folders, then start indexing to make them searchable.";
}

export default function Sources({ drive, siftEmail, onConnect, onDisconnect, onLocalStatus }) {
  const unavailable = ["disabled", "setup_required", "checking", "unavailable"].includes(drive.state);
  const connected = drive.state === "connected";
  const connecting = drive.state === "connecting";
  const disconnecting = drive.state === "disconnecting";
  const [local, setLocal] = useState({
    sources: [],
    total_files: 0,
    indexed_files: 0,
    job: { status: "checking", files_processed: 0 },
  });
  const [localError, setLocalError] = useState("");
  const [localBusy, setLocalBusy] = useState(false);
  const [driveBusy, setDriveBusy] = useState(false);
  const [driveError, setDriveError] = useState("");
  const indexing = ACTIVE_INDEX_STATES.includes(local.job.status);

  useEffect(() => {
    let active = true;
    const refresh = async () => {
      try {
        const status = await getLocalStatus();
        if (active) {
          setLocal(status);
          onLocalStatus(status);
          setLocalError("");
        }
      } catch {
        if (active) setLocalError("Local folder access is unavailable in this session.");
      }
    };

    refresh();
    const timer = indexing ? setInterval(refresh, 1800) : null;
    return () => {
      active = false;
      if (timer) clearInterval(timer);
    };
  }, [indexing, onLocalStatus]);

  async function addFolder() {
    setLocalBusy(true);
    setLocalError("");
    try {
      const result = await chooseLocalFolder();
      if (result.selected) {
        const status = await getLocalStatus();
        setLocal(status);
        onLocalStatus(status);
      }
    } catch (error) {
      setLocalError(error.message || "Sift could not add that folder.");
    } finally {
      setLocalBusy(false);
    }
  }

  async function removeFolder(id) {
    setLocalBusy(true);
    setLocalError("");
    try {
      await removeLocalFolder(id);
      const status = await getLocalStatus();
      setLocal(status);
      onLocalStatus(status);
    } catch (error) {
      setLocalError(error.message || "Sift could not remove that folder.");
    } finally {
      setLocalBusy(false);
    }
  }

  async function indexFolders() {
    setLocalBusy(true);
    setLocalError("");
    try {
      const job = await startLocalIndex();
      setLocal((current) => ({ ...current, job }));
    } catch (error) {
      setLocalError(error.message || "Sift could not start indexing.");
    } finally {
      setLocalBusy(false);
    }
  }

  async function disconnectGoogleDrive() {
    setDriveBusy(true);
    setDriveError("");
    try {
      await onDisconnect();
    } catch (error) {
      setDriveError(error.message || "Sift could not disconnect Google Drive.");
    } finally {
      setDriveBusy(false);
    }
  }

  const sameSignInEmail = drive.account_email
    && siftEmail
    && drive.account_email.toLowerCase() === siftEmail.toLowerCase();

  return (
    <div className="page-scroll">
      <section className="sources-view">
        <p className="kicker">Your search space</p>
        <h1>Sources</h1>
        <p className="page-lede">
          Choose where Sift looks. Local files stay on this computer; Drive results open in Google Drive.
        </p>

        <div className="source-cards">
          <article className="source-card">
            <div className="source-card-icon local-icon"><FolderOpen size={20} /></div>
            <div className="source-card-copy">
              <div className="source-card-title">
                <h2>This computer</h2>
                <span className={`connection-pill ${local.sources.length ? "connected" : ""}`}>
                  {local.sources.length ? `${local.sources.length} folder${local.sources.length === 1 ? "" : "s"}` : "Not set up"}
                </span>
              </div>
              <p>Add folders you want Sift to search. Files are indexed here; matching snippets may be sent to the configured AI provider to answer searches.</p>
              <p className="source-detail">The first indexing can take a while as Sift prepares local search.</p>
              {local.sources.length > 0 && (
                <ul className="local-folders">
                  {local.sources.map((source) => (
                    <li key={source.id}>
                      <FolderOpen size={14} />
                      <code title={source.path}>{source.path}</code>
                      <button
                        type="button"
                        className="icon-btn"
                        onClick={() => removeFolder(source.id)}
                        disabled={localBusy || indexing}
                        aria-label={`Remove ${source.path} from Sift`}
                        title="Remove folder from Sift"
                      >
                        <X size={14} strokeWidth={2.25} />
                      </button>
                    </li>
                  ))}
                </ul>
              )}
              <div className="local-index-status" role="status">
                <span className={`index-indicator ${indexing ? "busy" : local.job.status === "completed" ? "done" : ""}`} />
                <span>{indexMessage(local.job)}</span>
                {local.job.status === "completed" && local.indexed_files > 0 && (
                  <span className="source-detail">{local.indexed_files} files ready</span>
                )}
              </div>
              {localError && <p className="source-message" role="alert">{localError}</p>}
              <div className="source-actions">
                <button className="btn" onClick={addFolder} disabled={localBusy || indexing}>
                  <FolderOpen size={14} />
                  Add folder
                </button>
                <button
                  className="btn primary"
                  onClick={indexFolders}
                  disabled={localBusy || indexing || local.sources.length === 0}
                >
                  {indexing ? "Indexing…" : "Index folders"}
                </button>
              </div>
            </div>
          </article>

          <article className="source-card">
            <div className="source-card-icon drive-icon"><GoogleDriveIcon size={23} /></div>
            <div className="source-card-copy">
              <div className="source-card-title">
                <h2>Google Drive</h2>
                <span className={`connection-pill ${connected ? "connected" : connecting || disconnecting ? "pending" : "disconnected"}`}>
                  {connected ? "Connected" : connecting ? "Connecting" : disconnecting ? "Disconnecting" : "Not connected"}
                </span>
              </div>
              <p>Connect read-only access to search your Drive files alongside local results.</p>
              <p className="source-detail">
                Drive access is separate from your Sift sign-in. Sift does not access your Gmail inbox.
              </p>
              {connected && drive.account_email && (
                <p className="source-detail" role="status">
                  Google account: <strong>{drive.account_email}</strong>.{" "}
                  {sameSignInEmail
                    ? "This matches your Sift sign-in email."
                    : "This differs from your Sift sign-in email."}
                </p>
              )}
              <p className={`source-detail ${drive.state === "error" || unavailable ? "source-message" : ""}`} role="status">
                {drive.message}
              </p>
              {driveError && <p className="source-message" role="alert">{driveError}</p>}
              {connected || disconnecting ? (
                <button
                  type="button"
                  className="btn source-disconnect"
                  onClick={disconnectGoogleDrive}
                  disabled={driveBusy || disconnecting}
                >
                  <Unlink size={14} />
                  {driveBusy || disconnecting ? "Disconnecting…" : "Disconnect Google Drive"}
                </button>
              ) : (
                <button
                  type="button"
                  className="btn primary source-connect"
                  onClick={onConnect}
                  disabled={connecting || unavailable}
                >
                  {driveButtonLabel(drive.state)}
                  {!connecting && !unavailable && <ExternalLink size={14} />}
                </button>
              )}
            </div>
          </article>
        </div>
      </section>
    </div>
  );
}