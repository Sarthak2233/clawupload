import { NavLink, Outlet } from "react-router-dom";
import { setBearerToken } from "../api/settings";
import { useChannel } from "../state/channel";
import "./AppShell.css";

const PHONE_NAV: { to: string; label: string; end?: boolean }[] = [
  { to: "/", label: "Home", end: true },
  { to: "/topics", label: "Topics" },
  { to: "/produce", label: "Produce" },
  { to: "/cinema", label: "Cinema" },
  { to: "/more", label: "More" },
];

const DESKTOP_NAV: { group: string; items: { to: string; label: string; end?: boolean }[] }[] = [
  {
    group: "Studio",
    items: [
      { to: "/", label: "Home", end: true },
      { to: "/more/setup", label: "Setup" },
      { to: "/more/health", label: "Health & Farmer" },
    ],
  },
  {
    group: "Publish",
    items: [
      { to: "/topics", label: "Topics" },
      { to: "/produce", label: "Produce" },
    ],
  },
  { group: "Cinema", items: [{ to: "/cinema", label: "Cinema" }] },
  {
    group: "System",
    items: [
      { to: "/more/config", label: "Config" },
      { to: "/more/secrets", label: "Secrets" },
      { to: "/settings", label: "Connection" },
    ],
  },
];

export function AppShell({ onSignOut }: { onSignOut: () => void }) {
  const { channels, active, setActive } = useChannel();

  const signOut = () => {
    setBearerToken("");
    onSignOut();
  };

  const options = channels.length ? channels : active ? [active] : [];

  return (
    <div className="shell">
      <aside className="shell__sidebar" aria-label="Primary">
        <div className="shell__brand">ClawUpload</div>
        {DESKTOP_NAV.map((group) => (
          <div key={group.group} className="shell__group">
            <div className="shell__group-label">{group.group}</div>
            <nav className="shell__nav">
              {group.items.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  className={({ isActive }) =>
                    isActive ? "shell__link shell__link--active" : "shell__link"
                  }
                >
                  {item.label}
                </NavLink>
              ))}
            </nav>
          </div>
        ))}
      </aside>
      <div className="shell__main">
        <header className="shell__header">
          <span className="shell__title">Studio remote</span>
          <div className="shell__header-actions">
            <label className="shell__channel">
              Channel
              <select
                value={active}
                onChange={(e) => void setActive(e.target.value)}
                aria-label="Active channel"
                disabled={options.length === 0}
              >
                {options.length === 0 && <option value="">None yet</option>}
                {options.map((ch) => (
                  <option key={ch} value={ch}>
                    {ch}
                  </option>
                ))}
              </select>
            </label>
            <button type="button" className="btn btn--sm" onClick={signOut}>
              Sign out
            </button>
          </div>
        </header>
        <main className="shell__content">
          <Outlet />
        </main>
      </div>
      <nav className="shell__bottom" aria-label="Mobile">
        {PHONE_NAV.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            className={({ isActive }) =>
              isActive ? "shell__bottom-link shell__bottom-link--active" : "shell__bottom-link"
            }
          >
            {item.label}
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
