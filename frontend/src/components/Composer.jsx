import { forwardRef } from "react";
import { ArrowUp, Search } from "lucide-react";

const Composer = forwardRef(function Composer({ value, onChange, onSubmit, busy, docked }, ref) {
  return (
    <form
      data-keep-clear
      className={`composer ${docked ? "docked" : ""}`}
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit();
      }}
    >
      <Search size={18} strokeWidth={1.75} aria-hidden="true" />
      <input
        ref={ref}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={docked ? "Search again, or ask about one of these files" : "A topic, a phrase, anything you remember"}
        aria-label="Describe the file you are looking for"
        autoComplete="off"
      />
      {!value && <kbd title="Press / to start typing">/</kbd>}
      <button className="send" disabled={busy || !value.trim()} aria-label="Send">
        <ArrowUp size={17} strokeWidth={2.2} />
      </button>
    </form>
  );
});

export default Composer;
