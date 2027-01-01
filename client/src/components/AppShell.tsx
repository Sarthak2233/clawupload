import { useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  BookOpen,
  Clapperboard,
  Film,
  GitBranch,
  HelpCircle,
  KeyRound,
  LayoutDashboard,
  ListChecks,
  ListVideo,
  LogOut,
  Menu,
  MoreHorizontal,
  OctagonX,
  Plug,
  Plus,
  Search,
  Settings,
  Sparkles,
  UserPlus,
  Video,
} from "lucide-react";
import { api, type RunPodStatus } from "../api/client";
import { setBearerToken } from "../api/settings";
import { useChannel } from "../state/channel";
import { ClawMark } from "./ClawMark";
import { CommandSearchModal } from "./CommandSearchModal";
import { avatarToneClass } from "./statusHelpers";
import { shouldAutoOpenGuide, StudioGuideModal } from "./StudioGuideModal";
import "./AppShell.css";

const COLLAPSE_KEY = "clawupload.sidebar.collapsed";

const PHONE_NAV: { to: string; label: string; icon: typeof LayoutDashboard; end?: boolean }[] = [
  { to: "/", label: "Home", icon: LayoutDashboard, end: true },
  { to: "/topics", label: "Content", icon: ListVideo },
  { to: "/produce", label: "Create", icon: Sparkles },
  { to: "/cinema", label: "Cinema", icon: Clapperboard },
  { to: "/more", label: "More", icon: MoreHorizontal },
];

const DESKTOP_NAV: {
  group: string;
  items: { to: string; label: string; icon: typeof LayoutDashboard; end?: boolean }[];
}[] = [
  {
    group: "Workspace",
    items: [
      { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
      { to: "/topics", label: "Content & Queues", icon: ListVideo },
      { to: "/produce", label: "Create", icon: Sparkles },
    ],
  },
  {
    group: "Cinema",
    items: [{ to: "/cinema", label: "Cinema Studio", icon: Clapperboard }],
  },
  {
    group: "Operate",
    items: [
      { to: "/workflows", label: "Workflows", icon: GitBranch },
      { to: "/more/health", label: "Health & Farmer", icon: Activity },
      { to: "/more/setup", label: "Setup", icon: ListChecks },
      { to: "/guide", label: "Guide", icon: BookOpen },
    ],
  },
  {
    group: "Configure",
    items: [
      { to: "/more/config", label: "Settings", icon: Settings },
      { to: "/more/secrets", label: "Secrets", icon: KeyRound },
      { to: "/settings", label: "Connection", icon: Plug },
    ],
  },
];

export function AppShell({ onSignOut }: { onSignOut: () => void }) {
  const { channels, active, setActive } = useChannel();
  const navigate = useNavigate();
  const [collapsed, setCollapsed] = useState(() => {
    try {
      return window.localStorage.getItem(COLLAPSE_KEY) === "1";
    } catch {
      return false;
    }
  });
  const [searchOpen, setSearchOpen] = useState(false);
  const [rpStatus, setRpStatus] = useState<RunPodStatus | null>(null);
  const [stoppingGpu, setStoppingGpu] = useState(false);
  const [guideOpen, setGuideOpen] = useState(() => shouldAutoOpenGuide());
  const [guideTab, setGuideTab] = useState<"overview" | "compute" | "screen">("overview");
  const [createOpen, setCreateOpen] = useState(false);
  const createRef = useRef<HTMLDivElement | null>(null);
  const createMenuRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const onOpenWelcome = () => {
      setGuideTab("overview");
      setGuideOpen(true);
    };
    window.addEventListener("clawupload:open-welcome", onOpenWelcome);
    return () => window.removeEventListener("clawupload:open-welcome", onOpenWelcome);
  }, []);

  useEffect(() => {
    let alive = true;
    const poll = () => {
      void api
        .runpodStatus(active || undefined)
        .then((res) => {
          if (alive) setRpStatus(res);
        })
        .catch(() => {
          if (alive) setRpStatus(null);
        });
    };
    poll();
    const id = window.setInterval(poll, 20000);
    return () => {
      alive = false;
      window.clearInterval(id);
    };
  }, [active]);

  const stopActiveGpu = async () => {
    setStoppingGpu(true);
    try {
      await api.runpodStop(active || undefined);
      setRpStatus(await api.runpodStatus(active || undefined));
    } catch {
      // Errors surface on HealthScreen if user opens it
    } finally {
      setStoppingGpu(false);
    }
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      const inEditable =
        target instanceof HTMLInputElement ||
        target instanceof HTMLTextAreaElement ||
        target instanceof HTMLSelectElement ||
        Boolean(target?.isContentEditable);
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setSearchOpen(true);
      } else if (e.key === "/" && !inEditable) {
        e.preventDefault();
        setSearchOpen(true);
      } else if (e.key === "?" && !inEditable) {
        e.preventDefault();
        setGuideTab("screen");
        setGuideOpen(true);
      } else if (e.key === "Escape") {
        setCreateOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    if (!createOpen) return;
    const firstItem = createMenuRef.current?.querySelector<HTMLButtonElement>('[role="menuitem"]');
    firstItem?.focus();
    const onClick = (e: MouseEvent) => {
      if (createRef.current && !createRef.current.contains(e.target as Node)) {
        setCreateOpen(false);
      }
    };
    document.addEventListener("mousedown", onClick);
    return () => document.removeEventListener("mousedown", onClick);
  }, [createOpen]);

  const toggleCollapse = () => {
    setCollapsed((prev) => {
      const next = !prev;
      try {
        window.localStorage.setItem(COLLAPSE_KEY, next ? "1" : "0");
      } catch {
        // Ignore storage restrictions
      }
      return next;
    });
  };

  const signOut = () => {
    setBearerToken("");
    onSignOut();
  };

  const options = channels.length ? channels : active ? [active] : [];
  const avatarLetter = (active || "C").slice(0, 1).toUpperCase();

  const goCreate = (to: string) => {
    setCreateOpen(false);
    navigate(to);
  };

  return (
    <div className={collapsed ? "shell shell--collapsed" : "shell"}>
      <a href="#main-content" className="skip-link">
        Skip to content
      </a>

      <header className="shell__topbar">
        <div className="shell__topbar-left">
          <button
            type="button"
            className="btn btn--ghost btn--icon shell__menu-btn"
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            aria-expanded={!collapsed}
            onClick={toggleCollapse}
          >
            <Menu size={18} aria-hidden="true" />
          </button>

          <Link to="/" className="shell__brand-link" translate="no">
            <ClawMark size={30} />
            <span className="shell__wordmark">
              <span className="shell__wordmark-claw">Claw</span>
              <span className="shell__wordmark-upload">Upload</span>
            </span>
          </Link>
        </div>

        <button
          type="button"
          className="shell__search-trigger"
          onClick={() => setSearchOpen(true)}
          aria-label="Search screens and guides"
        >
          <Search size={15} aria-hidden="true" />
          <span className="shell__search-label">Search screens, queues, guide…</span>
          <kbd className="shell__kbd mono">⌘K</kbd>
        </button>

        <div className="shell__topbar-right">
          {rpStatus && rpStatus.active_sessions.length > 0 ? (
            <button
              type="button"
              className="btn btn--danger btn--sm tabular shell__gpu-stop"
              disabled={stoppingGpu}
              onClick={() => void stopActiveGpu()}
              aria-label="Emergency terminate active RunPod GPU pod"
            >
              <OctagonX size={14} aria-hidden="true" />
              <span className="shell__gpu-stop-full">
                {rpStatus.active_sessions[0].gpu_key} ·{" "}
                {rpStatus.active_sessions[0].elapsed_minutes ?? 0}m · $
                {rpStatus.active_sessions[0].estimated_usd.toFixed(2)} · STOP
              </span>
              <span className="shell__gpu-stop-short">
                ${rpStatus.active_sessions[0].estimated_usd.toFixed(2)} · STOP
              </span>
            </button>
          ) : (
            <Link
              className="badge tabular shell__gpu-idle"
              to="/more/health"
              title="RunPod GPU status"
            >
              GPU: OFF ($0/hr)
            </Link>
          )}
          <button
            type="button"
            className="btn btn--ghost btn--icon"
            aria-label="Open interactive guide for this screen"
            title="Interactive guide (?)"
            onClick={() => {
              setGuideTab("screen");
              setGuideOpen(true);
            }}
          >
            <HelpCircle size={18} aria-hidden="true" />
          </button>

          <div className="shell__channel-pill">
            <span className={`shell__avatar ${avatarToneClass(active)}`} aria-hidden="true">
              {avatarLetter}
            </span>
            <label htmlFor="header-channel-select" className="visually-hidden">
              Active channel
            </label>
            <select
              id="header-channel-select"
              value={active}
              onChange={(e) => void setActive(e.target.value)}
              disabled={options.length === 0}
            >
              {options.length === 0 && <option value="">No channel</option>}
              {options.map((ch) => (
                <option key={ch} value={ch}>
                  {ch}
                </option>
              ))}
            </select>
          </div>

          <div className="shell__create-wrap" ref={createRef}>
            <button
              type="button"
              className="btn btn--primary btn--sm shell__create-btn"
              aria-label="Create new"
              aria-haspopup="menu"
              aria-expanded={createOpen}
              onClick={() => setCreateOpen((o) => !o)}
            >
              <Plus size={16} aria-hidden="true" />
              <span className="shell__create-text">Create</span>
            </button>
            {createOpen && (
              <div
                ref={createMenuRef}
                className="shell__dropdown"
                role="menu"
                aria-label="Create new"
                onKeyDown={(e) => {
                  const items = Array.from(
                    createMenuRef.current?.querySelectorAll<HTMLButtonElement>('[role="menuitem"]') ?? [],
                  );
                  const idx = items.indexOf(document.activeElement as HTMLButtonElement);
                  if (e.key === "ArrowDown") {
                    e.preventDefault();
                    items[(idx + 1) % items.length]?.focus();
                  } else if (e.key === "ArrowUp") {
                    e.preventDefault();
                    items[(idx - 1 + items.length) % items.length]?.focus();
                  }
                }}
              >
                <button type="button" role="menuitem" onClick={() => goCreate("/produce?pipeline=shorts")}>
                  <Video size={16} aria-hidden="true" />
                  <span>New Short (9:16)</span>
                </button>
                <button type="button" role="menuitem" onClick={() => goCreate("/produce?pipeline=long")}>
                  <Film size={16} aria-hidden="true" />
                  <span>New Long Video (16:9)</span>
                </button>
                <button type="button" role="menuitem" onClick={() => goCreate("/cinema?tab=launch")}>
                  <Clapperboard size={16} aria-hidden="true" />
                  <span>New Movie Episode</span>
                </button>
                <hr className="divider" />
                <button type="button" role="menuitem" onClick={() => goCreate("/more/secrets")}>
                  <UserPlus size={16} aria-hidden="true" />
                  <span>Add Channel</span>
                </button>
              </div>
            )}
          </div>

          <button
            type="button"
            className="btn btn--ghost btn--icon shell__signout-btn"
            onClick={signOut}
            aria-label="Sign out"
            title="Sign out"
          >
            <LogOut size={17} aria-hidden="true" />
          </button>
        </div>
      </header>

      <aside className="shell__sidebar" aria-label="Primary navigation">
        {DESKTOP_NAV.map((group) => (
          <div key={group.group} className="shell__group">
            {!collapsed && <div className="shell__group-label">{group.group}</div>}
            <nav className="shell__nav">
              {group.items.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.end}
                    title={collapsed ? item.label : undefined}
                    aria-label={collapsed ? item.label : undefined}
                    className={({ isActive }) =>
                      isActive ? "shell__link shell__link--active" : "shell__link"
                    }
                  >
                    <Icon size={18} aria-hidden="true" className="shell__link-icon" />
                    {!collapsed && <span className="shell__link-label">{item.label}</span>}
                  </NavLink>
                );
              })}
            </nav>
          </div>
        ))}
      </aside>

      <main id="main-content" className="shell__content">
        <Outlet />
      </main>

      <nav className="shell__bottom" aria-label="Mobile navigation">
        {PHONE_NAV.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                isActive ? "shell__bottom-link shell__bottom-link--active" : "shell__bottom-link"
              }
            >
              <Icon size={19} aria-hidden="true" />
              <span>{item.label}</span>
            </NavLink>
          );
        })}
      </nav>

      <CommandSearchModal open={searchOpen} onClose={() => setSearchOpen(false)} />
      <StudioGuideModal
        open={guideOpen}
        initialTab={guideTab}
        onClose={() => setGuideOpen(false)}
      />
    </div>
  );
}
