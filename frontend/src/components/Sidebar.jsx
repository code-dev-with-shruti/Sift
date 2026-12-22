import { Clock, Code2, FolderOpen, LogOut, Plus, Search, Settings } from "lucide-react";

const NAV = [
  { id: "workspace", label: "Workspace", icon: Search },
  { id: "sources", label: "Sources", icon: FolderOpen },
  { id: "settings", label: "Settings", icon: Settings },
];

export default function Sidebar({
  view,
  onView,
  onNew,
  recent,
  onRecent,
  online,
  drive,
  user,
  onSignOut,
  localFolderCount,
}) {
  const localLabel = localFolderCount === null
    ? "Unavailable"
    : localFolderCount
      ? `${localFolderCount} folder${localFolderCount === 1 ? "" : "s"}`
      : "Add folders";

  return (
    <aside className="sidebar">
      <div className="brand">
        <span className="brand-mark" aria-hidden="true">
          <Code2 size={17} strokeWidth={2.2} />
          <span />
        </span>
        <span className="wordmark">Sift</span>
      </div>

      <button className="new-btn" onClick={onNew}>
        <Plus size={15} strokeWidth={2.2} />
        New search
      </button>

      <nav className="nav" aria-label="Primary">
        {NAV.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            className={`nav-item ${view === id ? "active" : ""}`}
            onClick={() => onView(id)}
            aria-current={view === id ? "page" : undefined}
          >
            <Icon size={16} strokeWidth={1.8} />
            {label}
          </button>
        ))}
      </nav>

      <section className="side-block">
        <h4>Recent</h4>
        {recent.length === 0 ? (
          <p className="muted-small">Your searches appear here.</p>
        ) : (
          <ul>
            {recent.map((q) => (
              <li key={q}>
                <button onClick={() => onRecent(q)} title={q}>
                  <Clock size={13} strokeWidth={1.8} />
                  <span>{q}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="side-block">
        <h4>Sources</h4>
        <button className="source-row" onClick={() => onView("sources")}>
          <span className={`source-status ${localFolderCount > 0 ? "on" : ""}`} />
          <span>Local folders</span>
          <span className="source-state">{localLabel}</span>
        </button>
        <button className="source-row" onClick={() => onView("sources")}>
          <span className={`source-status ${drive.state === "connected" ? "on" : ""}`} />
          <span>Google Drive</span>
          <span className="source-state">{drive.state === "connected" ? "On" : "Set up"}</span>
        </button>
      </section>

      <div className="side-foot">
        <span className={`status ${online ? "on" : ""}`} />
        {online ? "Ready to search" : "Search unavailable"}
      </div>
      <div className="account-footer">
        <span className="account-avatar" aria-hidden="true">
          {(user.email || "S").slice(0, 1).toUpperCase()}
        </span>
        <span className="account-email" title={user.email}>{user.email}</span>
        <button
          className="icon-btn"
          onClick={onSignOut}
          aria-label="Sign out"
          title="Sign out"
        >
          <LogOut size={15} />
        </button>
      </div>
    </aside>
  );
}