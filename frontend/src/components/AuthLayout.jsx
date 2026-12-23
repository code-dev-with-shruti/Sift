import DeskScene from "./DeskScene";
import Logo from "./Logo";

export default function AuthLayout({ children }) {
  return (
    <div className="auth">
      <main className="auth-main">
        <Logo />
        <div className="auth-form-wrap">{children}</div>
        <p className="auth-foot">Only connect folders and accounts you have permission to search.</p>
      </main>

      <aside className="auth-side">
        <p className="auth-pitch">Search for what the file says, not what it’s called.</p>
        <DeskScene />
      </aside>
    </div>
  );
}
