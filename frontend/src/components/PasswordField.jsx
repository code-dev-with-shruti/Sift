import { useId, useState } from "react";
import { Eye, EyeOff } from "lucide-react";

export default function PasswordField({ label, aside, ...inputProps }) {
  const [visible, setVisible] = useState(false);
  const fallbackId = useId();
  const id = inputProps.id || fallbackId;
  const Icon = visible ? EyeOff : Eye;

  return (
    <div className="field">
      <div className="field-label">
        <label htmlFor={id}>{label}</label>
        {aside}
      </div>
      <div className="password-box">
        <input {...inputProps} id={id} type={visible ? "text" : "password"} spellCheck="false" autoCapitalize="none" />
        <button
          type="button"
          onClick={() => setVisible((v) => !v)}
          aria-label={`${visible ? "Hide" : "Show"} ${label.toLowerCase()}`}
          aria-controls={id}
          title={visible ? "Hide password" : "Show password"}
        >
          <Icon size={18} strokeWidth={1.75} />
        </button>
      </div>
    </div>
  );
}
