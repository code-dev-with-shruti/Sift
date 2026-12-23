import { useState } from "react";
import { X } from "lucide-react";
import { openFile } from "../api";
import { ORDINALS } from "../lib/results";
import FileIcon from "./FileIcon";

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
        <FileIcon extension={item.extension} />
        <button className="icon-btn" onClick={onClose} aria-label="Hide details panel">
          <X size={18} strokeWidth={1.75} />
        </button>
      </header>

      <h2>{item.filename}</h2>

      <div className="actions">
        <button className="btn primary" onClick={() => run(false)}>
          {drive ? "Open in Drive" : "Open"}
        </button>
        {!drive && <button className="btn" onClick={() => run(true)}>Show in folder</button>}
        {!drive && !item.kept_private && (
          <button className="btn" onClick={() => onAsk(`give me a detailed summary of the ${ORDINALS[position - 1]} one`)}>
            Read in full
          </button>
        )}
      </div>
      {note && <p className="note" role="status">{note}</p>}

      <dl className="facts">
        <div>
          <dt>Result</dt>
          <dd>{position}</dd>
        </div>
        <div>
          <dt>Type</dt>
          <dd>{drive && ext === "FILE" ? "Document" : ext}</dd>
        </div>
        <div>
          <dt>Location</dt>
          <dd>{drive ? "Google Drive, opens in your browser" : item.path}</dd>
        </div>
      </dl>

      <section>
        <h3>Summary</h3>
        <p>
          {item.kept_private
            ? "Kept private: not sent to AI. This looks like an identity document or a confidential file."
            : item.summary ||
            (drive
              ? "Drive documents aren’t summarized yet. The passage below is the best match."
              : "No summary yet. Summaries are created when several results match.")}
        </p>
      </section>

      <section>
        <h3>Best-matching passage</h3>
        <p className="passage">{item.snippet}</p>
      </section>
    </aside>
  );
}
