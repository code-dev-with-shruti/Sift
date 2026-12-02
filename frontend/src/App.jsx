import { useEffect, useRef, useState } from "react";
import { chat, openFile, health } from "../../api.js";

const ORD = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth"];
const STATUS = ["Reading your files…", "Comparing meaning, not just words…", "Picking the best matches…"];
const TRY = ["find my TCS NQT registration", "amazon recruitment", "Hiremi internship details"];

const newId = () => crypto.randomUUID();
function getSession() {
  let id = localStorage.getItem("sift-session");
  if (!id) {
    id = newId();
    localStorage.setItem("sift-session", id);
  }
  return id;
}

function Result({ r, n, onAsk }) {
  const [note, setNote] = useState("");
  async function act(reveal) {
    try {
      await openFile(r.file_id, reveal);
      setNote(reveal ? "Shown in Explorer" : "Opened");
    } catch {
      setNote("Couldn’t open it. Check the file is still on disk.");
    }
    setTimeout(() => setNote(""), 2600);
  }
  return (
    <li className="item">
      <span className="num">{n}</span>
      <div>
        <h3>
          {r.filename.replace(/\.[^.]+$/, "")}
          <span className="ext">{r.extension}</span>
        </h3>
        <p className="sum">{r.summary || r.snippet}</p>
        <p className="path" title={r.path}>{r.path}</p>
        <div className="acts">
          <button className="btn" onClick={() => act(false)}>Open</button>
          <button className="link" onClick={() => act(true)}>Show in folder</button>
          <button className="link" onClick={() => onAsk(`give me a detailed summary of the ${ORD[n - 1]} one`)}>
            Read in full
          </button>
          <span className="note" role="status">{note}</span>
        </div>
      </div>
    </li>
  );
}

export default function App() {
  const [session, setSession] = useState(getSession);
  const [turns, setTurns] = useState([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [step, setStep] = useState(0);
  const [online, setOnline] = useState(true);
  const input = useRef(null);
  const end = useRef(null);

  useEffect(() => { health().then(setOnline); }, []);
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [turns, busy]);
  useEffect(() => {
    if (!busy) { setStep(0); return; }
    const t = setInterval(() => setStep((s) => (s + 1) % STATUS.length), 2200);
    return () => clearInterval(t);
  }, [busy]);
  useEffect(() => {
    const onKey = (e) => {
      if (e.key === "/" && document.activeElement !== input.current) {
        e.preventDefault();
        input.current?.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  async function send(msg) {
    const q = msg.trim();
    if (!q || busy) return;
    setText("");
    setBusy(true);
    setTurns((t) => [...t, { role: "you", text: q }]);
    try {
      const out = await chat(session, q);
      setOnline(true);
      setTurns((t) => [...t, {
        role: "sift",
        text: out.answer,
        results: out.intent === "new_search" && out.results?.length ? out.results : null,
      }]);
    } catch (error) {
      console.error("Chat request failed:", error);
      setOnline(false);
      setTurns((t) => [...t, {
        role: "sift",
        error: true,
        text: "Sorry, Sift couldn’t connect right now. Please try again in a moment.",
      }]);
    } finally {
      setBusy(false);
      input.current?.focus();
    }
  }

  function reset() {
    const id = newId();
    localStorage.setItem("sift-session", id);
    setSession(id);
    setTurns([]);
    input.current?.focus();
  }

  return (
    <div className="shell">
      <header className="top">
        <div className="mark">
          Sift
          <span className={online ? "dot on" : "dot"} title={online ? "Backend connected" : "Backend not reachable"} />
        </div>
        {turns.length > 0 && <button className="link" onClick={reset}>Start over</button>}
      </header>

      <main className="thread" aria-live="polite">
        {turns.length === 0 ? (
          <section className="hero">
            <h1>Describe it. Sift finds it.</h1>
            <p>
              Sift reads what is inside your documents and screenshots, so you can describe a file
              instead of remembering its name.
            </p>
            <ul className="tries">
              {TRY.map((t) => (
                <li key={t}>
                  <button onClick={() => send(t)}><span>{t}</span></button>
                </li>
              ))}
            </ul>
          </section>
        ) : (
          turns.map((t, i) =>
            t.role === "you" ? (
              <h2 className="you turn" key={i}>{t.text}</h2>
            ) : (
              <div key={i}>
                {t.results ? (
                  <>
                    <p className="said">
                      Found {t.results.length} {t.results.length === 1 ? "file" : "files"}.
                    </p>
                    <p className="hint">Say “open the second one”, or use the buttons.</p>
                    <ol className="list">
                      {t.results.map((r, j) => (
                        <Result key={r.file_id} r={r} n={j + 1} onAsk={send} />
                      ))}
                    </ol>
                  </>
                ) : (
                  <p className={t.error ? "said err" : "said"}>{t.text}</p>
                )}
              </div>
            )
          )
        )}
        {busy && <p className="thinking">{STATUS[step]}</p>}
        <div ref={end} />
      </main>

      <form className="composer" onSubmit={(e) => { e.preventDefault(); send(text); }}>
        <input
          ref={input}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Describe a file, or press / from anywhere"
          aria-label="Describe the file you are looking for"
          autoFocus
        />
        <button className="btn" disabled={busy || !text.trim()}>Ask</button>
      </form>
    </div>
  );
}
