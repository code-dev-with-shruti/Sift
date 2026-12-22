import Results from "./Results";

export default function Conversation({ turns, selectedKey, onSelect, onAsk, busy, status }) {
  return (
    <div className="conversation">
      {turns.map((t, i) =>
        t.role === "you" ? (
          <div className="msg you" key={i}>
            <p>{t.text}</p>
          </div>
        ) : (
          <div className="msg sift" key={i}>
            {t.results ? (
              <Results
                results={t.results}
                query={t.query}
                selectedKey={selectedKey}
                onSelect={onSelect}
                onAsk={onAsk}
              />
            ) : (
              <p className={`reply ${t.error ? "error" : ""}`}>{t.text}</p>
            )}
          </div>
        )
      )}
      {busy && <p className="thinking" role="status">{status}</p>}
    </div>
  );
}