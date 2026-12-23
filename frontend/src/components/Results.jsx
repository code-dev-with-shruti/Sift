import { ORDINALS, excerpt, familyCounts, folderOf, highlight, isPossibleVersion, keyOf } from "../lib/results";
import FileIcon from "./FileIcon";
import GoogleDriveIcon from "./GoogleDriveIcon";

function Where({ r, counts }) {
  const drive = r.source === "drive";
  return (
    <span className="where">
      {drive ? <><GoogleDriveIcon size={13} /> Google Drive</> : folderOf(r.path) || "This computer"}
      {r.kept_private && (
        <span className="kept-private" title="Sift never sends this file’s text to AI, so it has no summary.">
          Kept private
        </span>
      )}
      {isPossibleVersion(r, counts) && (
        <span className="version" title="Its name matches another result. Matched by name only, not by content.">
          Possible version
        </span>
      )}
    </span>
  );
}

function Result({ r, n, query, counts, selected, onSelect, onAsk }) {
  const best = n === 1;
  return (
    <li className={`result ${best ? "best" : ""} ${selected ? "is-selected" : ""}`}>
      <button className="result-btn" onClick={() => onSelect(keyOf(r))} aria-pressed={selected}>
        <span className="result-n">{n}</span>
        <FileIcon extension={r.extension} />
        <span className="result-main">
          <span className="result-title">{r.filename}</span>
          <Where r={r} counts={counts} />
          <span className="result-excerpt">{highlight(excerpt(r, best ? 320 : 180), query)}</span>
        </span>
      </button>
      {best && r.source !== "drive" && !r.kept_private && (
        <button className="link" onClick={() => onAsk(`give me a detailed summary of the ${ORDINALS[0]} one`)}>
          Read in full
        </button>
      )}
    </li>
  );
}

export default function Results({ results, query, selectedKey, onSelect, onAsk }) {
  const counts = familyCounts(results);

  return (
    <section aria-label="Search results">
      <p className="results-meta">
        {results.length === 1 ? "1 match" : `${results.length} matches, best first`}
      </p>
      <ol className="results">
        {results.map((r, i) => (
          <Result
            key={keyOf(r)}
            r={r}
            n={i + 1}
            query={query}
            counts={counts}
            selected={keyOf(r) === selectedKey}
            onSelect={onSelect}
            onAsk={onAsk}
          />
        ))}
      </ol>
    </section>
  );
}
