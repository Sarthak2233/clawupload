import { Link } from "react-router-dom";
import { Activity, BookOpen, ChevronRight, GitBranch, KeyRound, ListChecks, Plug, Settings } from "lucide-react";

const LINKS = [
  { to: "/workflows", label: "Workflows & LangGraph", note: "Live pipeline stages, agent checkpoints & 12 diagrams", icon: GitBranch },
  { to: "/guide", label: "Studio Guide", note: "Step-by-step handbook & copyable CLI commands", icon: BookOpen },
  { to: "/more/setup", label: "Setup Checklist", note: "Readiness status and channel onboarding", icon: ListChecks },
  { to: "/more/health", label: "Health & Farmer", note: "Per-channel timers, Colab Hub, voice, maintenance", icon: Activity },
  { to: "/more/config", label: "Settings", note: "Channel profile settings, compute routes & playlists", icon: Settings },
  { to: "/more/secrets", label: "Secrets & Channels", note: "Per-channel OAuth, OpenRouter key & env.json", icon: KeyRound },
  { to: "/settings", label: "Connection", note: "Control API URL and bearer password", icon: Plug },
];

export function MoreScreen() {
  return (
    <section className="stack" aria-labelledby="more-heading">
      <div className="page-header">
        <div className="page-header__copy">
          <h1 id="more-heading">More</h1>
          <p className="muted">Guide, setup checks, farmer timers, settings, credentials, and connection.</p>
        </div>
      </div>

      <ul className="more-list">
        {LINKS.map((item) => {
          const Icon = item.icon;
          return (
            <li key={item.to}>
              <Link to={item.to}>
                <span className="row-actions">
                  <Icon size={18} aria-hidden="true" />
                  <span className="stack-xs">
                    <strong>{item.label}</strong>
                    <span className="hint">{item.note}</span>
                  </span>
                </span>
                <ChevronRight size={16} aria-hidden="true" />
              </Link>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
