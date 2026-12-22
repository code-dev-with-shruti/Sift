import { FileText, Layers } from "lucide-react";
import { ORDINALS, excerpt, familyCounts, highlight, isPossibleVersion, keyOf } from "../lib/results";
import GoogleDriveIcon from "./GoogleDriveIcon";

function Chips({ r, counts }) {
  const drive = r.source === "drive";
  return (
    <div className="chips">
      <span className={`chip ${drive ? "drive" : ""}`}>
        {drive ? <GoogleDriveIcon size={13} /> : <FileText size={12} />}
        {drive ? "Drive" : "Local"}
      </span>
      {!drive && r.extension && (
        <span className="chip mono">{r.extension.replace(".", "").toUpperCase()}</span>
      )}
      {isPossibleVersion(r, counts) && (
        <span className="chip version" title="Its name matches another result. Matched by name only, not by content.">
          <Layers size={12} /> Possible version
        </span>
      )}
    </div>
  );
}

function Featured({ r, query, counts, selected, onSelect, onAsk }) {
  const drive = r.source === "drive";
  return (
    <article className={`featured ${selected ? "is-selected" : ""}`} onClick={() => onSelect(keyOf(r))}>
      <p className="kicker">Best match</p>
      <h3>{r.filename}</h3>
      <p className="body">{highlight(excerpt(r, 320), query)}</p>
      <div className="row-foot">
        <Chips r={r} counts={counts} />
        {!drive && (
          <button
            className="text-btn"
            onClick={(e) => {
              e.stopPropagation();
              onAsk(`give me a detailed summary of the ${ORDINALS[0]} one`);
            }}
          >
            Read in full
          </button>
        )}
      </div>
    </article>
  );
}

function Row({ r, n, query, counts, selected, onSelect }) {
  return (
    <li className={`row ${selected ? "is-selected" : ""}`}>
      <button className="row-btn" onClick={() => onSelect(keyOf(r))} aria-pressed={selected}>
        <span className="index">{String(n).padStart(2, "0")}</span>
        <span className="row-main">
          <span className="row-title">{r.filename}</span>
          <span className="row-excerpt">{highlight(excerpt(r, 180), query)}</span>
          <Chips r={r} counts={counts} />
        </span>
      </button>
    </li>
  );
}

export default function Results({ results, query, selectedKey, onSelect, onAsk }) {
  const counts = familyCounts(results);
  const [best, ...rest] = results;
  const isSelected = (r) => keyOf(r) === selectedKey;

  return (
    <section className="results" aria-label="Search results">
      <p className="results-meta">
        {results.length} {results.length === 1 ? "match" : "matches"} for{" "}
        <span className="q">“{query}”</span>
      </p>

      <Featured
        r={best}
        query={query}
        counts={counts}
        selected={isSelected(best)}
        onSelect={onSelect}
        onAsk={onAsk}
      />

      {rest.length > 0 && (
        <>
          <p className="ledger-label">Also matched</p>
          <ol className="ledger">
            {rest.map((r, i) => (
              <Row
                key={keyOf(r)}
                r={r}
                n={i + 2}
                query={query}
                counts={counts}
                selected={isSelected(r)}
                onSelect={onSelect}
              />
            ))}
          </ol>
        </>
      )}
    </section>
  );
}