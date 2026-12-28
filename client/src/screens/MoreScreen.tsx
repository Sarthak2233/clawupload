import { Link } from "react-router-dom";

const LINKS = [
  { to: "/more/setup", label: "Setup", note: "Readiness checklist and channel onboarding" },
  { to: "/more/health", label: "Health & Farmer", note: "Per-channel timers, voice, continuity, maintenance" },
  { to: "/more/config", label: "Config", note: "Channel profile settings and playlist editor" },
  { to: "/more/secrets", label: "Secrets", note: "Per-channel OAuth, OpenRouter, env.json" },
  { to: "/settings", label: "Connection", note: "Control API URL and bearer password" },
];

export function MoreScreen() {
  return (
    <section className="panel" aria-labelledby="more-heading">
      <h1 id="more-heading">More</h1>
      <p className="muted">Studio setup, farmer timers, config, credentials, and connection.</p>
      <ul className="more-list">
        {LINKS.map((item) => (
          <li key={item.to}>
            <Link to={item.to}>
              <strong>{item.label}</strong>
              <span className="hint">{item.note}</span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
