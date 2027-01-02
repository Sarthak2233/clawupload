import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Activity,
  BookOpen,
  Clapperboard,
  Film,
  GitBranch,
  KeyRound,
  LayoutDashboard,
  ListChecks,
  ListVideo,
  Plug,
  Search,
  Settings,
  Sparkles,
  Video,
} from "lucide-react";

type SearchEntry = {
  id: string;
  label: string;
  group: string;
  to: string;
  keywords: string;
  icon: typeof LayoutDashboard;
};

const ENTRIES: SearchEntry[] = [
  { id: "dash", label: "Dashboard", group: "Workspace", to: "/", keywords: "home overview status readiness runs", icon: LayoutDashboard },
  { id: "shorts-q", label: "Shorts Topic Queue", group: "Content", to: "/topics?tab=shorts", keywords: "topics queue pending processed shorts", icon: ListVideo },
  { id: "long-q", label: "Long-Form Queue", group: "Content", to: "/topics?tab=long", keywords: "long educational p10 queue topics", icon: ListVideo },
  { id: "curator", label: "AI Topic Curator", group: "Content", to: "/topics?tab=curator", keywords: "curator draft ideas brainstorm long", icon: Sparkles },
  { id: "create-short", label: "Create Short (9:16)", group: "Create", to: "/produce?pipeline=shorts", keywords: "produce run vertical short", icon: Video },
  { id: "create-long", label: "Create Long Video (16:9)", group: "Create", to: "/produce?pipeline=long", keywords: "produce run educational long", icon: Film },
  { id: "cinema-cast", label: "Cinema: Cast & Models", group: "Cinema", to: "/cinema?tab=cast", keywords: "characters portraits locations approve universe", icon: Clapperboard },
  { id: "cinema-room", label: "Cinema: Casting & Story Room", group: "Cinema", to: "/cinema?tab=room", keywords: "chat director plot mandate ledger casting", icon: Clapperboard },
  { id: "cinema-launch", label: "Cinema: Launch Episode", group: "Cinema", to: "/cinema?tab=launch", keywords: "movie pilot 90s estimate spend cap", icon: Clapperboard },
  { id: "cinema-runs", label: "Cinema: Runs & Approvals", group: "Cinema", to: "/cinema?tab=runs", keywords: "gates storyboard resume trace lipsync", icon: Clapperboard },
  { id: "workflows", label: "Workflows & LangGraph Monitor", group: "Operate", to: "/workflows", keywords: "langgraph agent state checkpoint trace pipeline graph diagrams svg", icon: GitBranch },
  { id: "workflows-diagrams", label: "Architecture Diagrams (12 SVGs)", group: "Operate", to: "/workflows?tab=diagrams", keywords: "svg archify diagrams architecture viewer", icon: GitBranch },
  { id: "health", label: "Health & Farmer", group: "Operate", to: "/more/health", keywords: "colab t4 hub redis timer schedule farmer", icon: Activity },
  { id: "setup", label: "Setup Checklist", group: "Operate", to: "/more/setup", keywords: "onboarding checklist readiness", icon: ListChecks },
  { id: "guide", label: "Studio Guide & Docs", group: "Operate", to: "/guide", keywords: "help tutorial commands run.sh troubleshoot", icon: BookOpen },
  { id: "config", label: "Settings & Playlists", group: "Configure", to: "/more/config", keywords: "config knobs voice music budget playlist", icon: Settings },
  { id: "secrets", label: "Secrets & Channels", group: "Configure", to: "/more/secrets", keywords: "oauth youtube openrouter env.json channel add", icon: KeyRound },
  { id: "conn", label: "Connection & Sign-In", group: "Configure", to: "/settings", keywords: "bearer token password tailscale url", icon: Plug },
];

type Props = {
  open: boolean;
  onClose: () => void;
};

export function CommandSearchModal({ open, onClose }: Props) {
  const ref = useRef<HTMLDialogElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [cursor, setCursor] = useState(0);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (open && !el.open) {
      setQuery("");
      setCursor(0);
      el.showModal();
      window.setTimeout(() => inputRef.current?.focus(), 0);
    } else if (!open && el.open) {
      el.close();
    }
  }, [open]);

  const matches = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return ENTRIES;
    return ENTRIES.filter(
      (e) =>
        e.label.toLowerCase().includes(q) ||
        e.group.toLowerCase().includes(q) ||
        e.keywords.toLowerCase().includes(q),
    );
  }, [query]);

  const jump = (to: string) => {
    onClose();
    navigate(to);
  };

  return (
    <dialog
      ref={ref}
      className="search-palette"
      aria-label="Quick navigation search"
      onClose={onClose}
      onClick={(e) => {
        if (e.target === ref.current) onClose();
      }}
    >
      <div className="field">
        <label htmlFor="quick-search-input" className="visually-hidden">
          Search screens, workflows, and guides
        </label>
        <div className="search-palette__bar">
          <Search size={16} aria-hidden="true" className="search-palette__icon" />
          <input
            ref={inputRef}
            id="quick-search-input"
            type="search"
            role="combobox"
            aria-expanded={open}
            aria-controls="quick-search-listbox"
            aria-autocomplete="list"
            aria-activedescendant={matches[cursor] ? `quick-opt-${matches[cursor].id}` : undefined}
            value={query}
            autoComplete="off"
            placeholder="Jump to a screen, queue, or guide…"
            onChange={(e) => {
              setQuery(e.target.value);
              setCursor(0);
            }}
            onKeyDown={(e) => {
              if (e.key === "ArrowDown") {
                e.preventDefault();
                setCursor((c) => (matches.length ? (c + 1) % matches.length : 0));
              } else if (e.key === "ArrowUp") {
                e.preventDefault();
                setCursor((c) => (matches.length ? (c - 1 + matches.length) % matches.length : 0));
              } else if (e.key === "Enter" && matches[cursor]) {
                e.preventDefault();
                jump(matches[cursor].to);
              }
            }}
          />
          <kbd className="badge mono">Esc</kbd>
        </div>
      </div>

      {matches.length === 0 ? (
        <p className="muted">No matching screens. Try “colab”, “casting”, or “curator”.</p>
      ) : (
        <ul
          id="quick-search-listbox"
          className="search-results"
          role="listbox"
          aria-label="Matching destinations"
        >
          {matches.map((entry, idx) => {
            const Icon = entry.icon;
            return (
              <li
                key={entry.id}
                id={`quick-opt-${entry.id}`}
                role="option"
                aria-selected={idx === cursor}
              >
                <button
                  type="button"
                  className={idx === cursor ? "search-results__btn--active" : undefined}
                  onMouseEnter={() => setCursor(idx)}
                  onClick={() => jump(entry.to)}
                >
                  <span className="row-actions">
                    <Icon size={16} aria-hidden="true" />
                    <span>{entry.label}</span>
                  </span>
                  <span className="hint">{entry.group}</span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </dialog>
  );
}
