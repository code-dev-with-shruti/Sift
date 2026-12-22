import { useState } from "react";
import { BookOpen, ExternalLink, FolderOpen, PanelRightClose } from "lucide-react";
import { openFile } from "../api";
import { ORDINALS } from "../lib/results";

export default function ContextPanel({ item, position, onClose, onAsk }) {
  const [note, setNote] = useState("");
  const drive = item.source === "drive";

  async function run(reveal) {
    if (drive) {
      window.open(item.path, "_blank", "noopener");
      return;
    }
    try {
      await openFile(item.file_id, reveal);
      setNote(reveal ? "Shown in folder" : "Opened");
    } catch {
      setNote("Couldn’t open it. Check the file is still on disk.");
    }
    setTimeout(() => setNote(""), 2600);
  }

  const ext = (item.extension || "").replace(".", "").toUpperCase() || "FILE";

  return (
    <aside className="context" aria-label="Selected result details">
      <header className="context-head">
        <span className="kicker">{drive ? "Google Drive" : "On this computer"}</span>
        <button className="icon-btn" onClick={onClose} aria-label="Hide details panel">
          <PanelRightClose size={16} strokeWidth={1.8} />
        </button>
      </header>

      <h2>{item.filename}</h2>

      <dl className="facts">
        <div>
          <dt>Result</dt>
          <dd>#{position}</dd>
        </div>
        <div>
          <dt>Type</dt>
          <dd>{drive ? "Document" : ext}</dd>
        </div>
        <div className="wide">
          <dt>Location</dt>
          <dd className="mono">{drive ? "Opens in your browser" : item.path}</dd>
        </div>
      </dl>

      <section>
        <h3>Summary</h3>
        <p className="body">
          {item.summary ||
            (drive
              ? "Drive documents aren’t summarized yet. The passage below is the best match."
              : "No summary yet. Summaries are created when several results match.")}
        </p>
      </section>

      <section>
        <h3>Best-matching passage</h3>
        <p className="passage">{item.snippet}</p>
      </section>

      <div className="actions">
        <button className="btn primary" onClick={() => run(false)}>
          <ExternalLink size={14} strokeWidth={1.8} />
          {drive ? "Open in Drive" : "Open"}
        </button>
        {!drive && (
          <button className="btn" onClick={() => run(true)}>
            <FolderOpen size={14} strokeWidth={1.8} />
            Show in folder
          </button>
        )}
        {!drive && (
          <button className="btn" onClick={() => onAsk(`give me a detailed summary of the ${ORDINALS[position - 1]} one`)}>
            <BookOpen size={14} strokeWidth={1.8} />
            Read in full
          </button>
        )}
      </div>

      {note && <p className="note" role="status">{note}</p>}
      {!drive && <p className="fine">A full-document preview arrives with the preview endpoint.</p>}
    </aside>
  );
}