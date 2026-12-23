import { FolderOpen, LogOut, Plus, Search, Settings } from "lucide-react";
import { searchStatus } from "../lib/searchStatus";
import Logo from "./Logo";

const NAV = [
  { id: "workspace", label: "Search", icon: Search },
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
  local,
}) {
  const status = searchStatus({ online, local, drive });
  const localFolderCount = local?.sources?.length ?? null;
  const localLabel = localFolderCount === null
    ? "Unavailable"
    : localFolderCount
      ? `${localFolderCount} folder${localFolderCount === 1 ? "" : "s"}`
      : "Add folders";

  return (
    <aside className="sidebar">
      <div className="brand">
        <Logo />
        <button className="icon-btn" onClick={onNew} aria-label="New search" title="New search">
          <Plus size={18} strokeWidth={1.75} />
        </button>
      </div>

      <nav className="nav" aria-label="Primary">
        {NAV.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            className={`nav-item ${view === id ? "active" : ""}`}
            onClick={() => onView(id)}
            aria-current={view === id ? "page" : undefined}
          >
            <Icon size={17} strokeWidth={1.75} aria-hidden="true" />
            <span>{label}</span>
          </button>
        ))}
      </nav>

      <section className="side-block side-recent">
        <h2>Recent searches</h2>
        {recent.length === 0 ? (
          <p>Your searches will be listed here.</p>
        ) : (
          <ul>
            {recent.map((q) => (
              <li key={q}>
                <button onClick={() => onRecent(q)} title={q}>{q}</button>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="side-block side-sources">
        <h2>Searching in</h2>
        <button onClick={() => onView("sources")}>
          <span>This computer</span>
          <span>{localLabel}</span>
        </button>
        <button onClick={() => onView("sources")}>
          <span>Google Drive</span>
          <span>{drive.state === "connected" ? "On" : "Set up"}</span>
        </button>
        <div className="search-status" role="status">
          {status?.todo ? (
            <button className="link" onClick={() => onView("sources")}>{status.text}</button>
          ) : status && (
            <p className={status.bad ? "offline" : ""}>{status.text}</p>
          )}
        </div>
      </section>

      <div className="account">
        <span title={user.email}>{user.email}</span>
        <button className="icon-btn" onClick={onSignOut} aria-label="Sign out" title="Sign out">
          <LogOut size={16} strokeWidth={1.75} />
        </button>
      </div>
    </aside>
  );
}
