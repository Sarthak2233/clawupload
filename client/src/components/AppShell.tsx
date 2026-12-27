import { NavLink, Outlet } from "react-router-dom";
import "./AppShell.css";

const NAV: { to: string; label: string; end?: boolean }[] = [
  { to: "/", label: "Status", end: true },
  { to: "/topics", label: "Topics" },
  { to: "/produce", label: "Produce" },
  { to: "/cinema", label: "Cinema" },
  { to: "/infra", label: "Infra" },
  { to: "/settings", label: "Settings" },
];

export function AppShell() {
  return (
    <div className="shell">
      <aside className="shell__sidebar" aria-label="Primary">
        <div className="shell__brand">ClawUpload</div>
        <nav className="shell__nav">
          {NAV.map((item) => (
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
      </aside>
      <div className="shell__main">
        <header className="shell__header">
          <span className="muted">Studio control plane</span>
        </header>
        <main className="shell__content">
          <Outlet />
        </main>
      </div>
      <nav className="shell__bottom" aria-label="Mobile">
        {NAV.slice(0, 5).map((item) => (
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