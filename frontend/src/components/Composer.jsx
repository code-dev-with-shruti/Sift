import { forwardRef, useEffect, useState } from "react";
import { ArrowUp } from "lucide-react";

const HINTS = [
  "Describe a file…",
  "Try “SIFT_LATEST_MD”",
  "Ask about the second result…",
  "Search Drive and this computer together",
];

const Composer = forwardRef(function Composer({ value, onChange, onSubmit, busy, docked }, ref) {
  const [hint, setHint] = useState(0);

  useEffect(() => {
    const t = setInterval(() => setHint((h) => (h + 1) % HINTS.length), 3800);
    return () => clearInterval(t);
  }, []);

  return (
    <form
      className={`composer ${docked ? "docked" : "centered"}`}
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit();
      }}
    >
      <input
        ref={ref}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={HINTS[hint]}
        aria-label="Describe the file you are looking for"
        autoComplete="off"
      />
      <button className="send" disabled={busy || !value.trim()} aria-label="Send">
        <ArrowUp size={16} strokeWidth={2.2} />
      </button>
    </form>
  );
});

export default Composer;