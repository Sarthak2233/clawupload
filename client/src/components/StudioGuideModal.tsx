import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { CheckCircle2, Circle, Clapperboard, Film, HelpCircle, Video, X } from "lucide-react";
import { api, type EffectiveConfigPayload } from "../api/client";
import { useChannel } from "../state/channel";
import { EffectiveModelMap } from "./EffectiveModelMap";
import { SegmentedControl } from "./SegmentedControl";
import { useToast } from "./Toast";

const GUIDE_SEEN_KEY = "clawupload.guide.seen.v1";

type ScreenTip = {
  title: string;
  summary: string;
  steps: string[];
};

function tipsForPath(pathname: string): ScreenTip {
  if (pathname.startsWith("/produce")) {
    return {
      title: "Create Video (Shorts & Long-form)",
      summary: "Runs a single deterministic pipeline subprocess for the active header channel.",
      steps: [
        "Pick Shorts (9:16) or Long-form (16:9). Counts default to your Settings values (Shorts 6/4, Long 22/15).",
        "Leave Topic blank to pull from your pending Shorts Queue or Long Queue (or type a one-off topic).",
        "Check Destination Preview on the right to verify Channel → Playlist, Voice Engine, and Video Model.",
        "If uploads are paused, videos still render locally so you can review safely.",
      ],
    };
  }
  if (pathname.startsWith("/cinema")) {
    return {
      title: "Cinema Studio",
      summary: "Character-consistent episodic movies with lip-sync, spend cap, and human stage gates.",
      steps: [
        "Cast & Models: Create a universe, generate portraits/canon pack/voice seed, and approve portraits.",
        "Casting Room: Propose cast changes or plot twists in read-only chat, then press Lock & Inject.",
        "Launch Episode: Start with 90s Pilot Test + Hybrid + Review Only before spending credits on All-Video.",
        "Runs: Approve Story → CanonRefs → Board → Picture, inspect shots, then click Resume Render.",
      ],
    };
  }
  if (pathname.startsWith("/topics")) {
    return {
      title: "Content & Queues",
      summary: "Keep Shorts queues (per channel) separate from Long-form queues (per niche).",
      steps: [
        "Shorts tab: Add, bulk-import, edit, delete, or unmark processed topics for the active channel.",
        "Long Queue tab: Stores topics in topics/long_<NICHE>.txt; Create → Long-form consumes pending rows first.",
        "AI Curator tab: Drafts 1–20 ideas (3–30 min targets) straight into your Long Queue without rendering.",
      ],
    };
  }
  if (pathname.startsWith("/more/config")) {
    return {
      title: "Settings & Playlists",
      summary: "Live source badges show whether .env, Channel Profile, Global State, or Default wins.",
      steps: [
        "Inputs badged ENV: ... are locked by your .env file and ignore UI edits until changed in .env.",
        "Toggle Route Voice/TTS to Colab Hub to prefer Qwen3-TTS when online (falls back to gTTS when offline).",
        "Set Cinema visual backend to colab_hub (with OpenRouter failover) or openrouter — avoid placeholder.",
        "Playlists tab edits playlists.yaml directly (title, tags, music mood, hashtags).",
      ],
    };
  }
  if (pathname.startsWith("/more/secrets")) {
    return {
      title: "Secrets & Channels",
      summary: "Isolated credentials per channel under output/channels/<CHANNEL>/.",
      steps: [
        "Create a channel id (e.g. TOPICSDIGEST).",
        "Upload Google OAuth client_secrets.json (plural) and finish YouTube login.",
        "Save a per-channel OpenRouter key and optional env.json overrides.",
      ],
    };
  }
  if (pathname.startsWith("/more/health")) {
    return {
      title: "Health & Farmer",
      summary: "Monitor Colab Compute Hub, Redis, effective models, and optional Shorts Farmer timers.",
      steps: [
        "Colab Online uses zero-tunnel Google Drive mailbox jobs first; Offline fails over to OpenRouter & gTTS.",
        "Shorts Farmer runs only when both Global Master Switch and this channel's switch are enabled.",
      ],
    };
  }
  if (pathname.startsWith("/settings")) {
    return {
      title: "Connection",
      summary: "Stores your Control API bearer password in this browser header only.",
      steps: [
        "Click Test Connection to verify authentication against /v1/channels (surfaces exact 401 details).",
        "Never place tokens in URLs or share screenshots containing your bearer password.",
      ],
    };
  }
  return {
    title: "Studio Dashboard",
    summary: "At-a-glance readiness, Quick-Create cards, active compute map, and recent runs.",
    steps: [
      "Follow any yellow items in Finish Setup first (usually OAuth or OpenRouter key).",
      "Check Active Compute & Model Map to confirm Colab Hub vs OpenRouter and avoid placeholder boxes.",
      "Press ⌘K (or /) anytime to jump straight to any screen, queue, or guide.",
    ],
  };
}

export function shouldAutoOpenGuide(): boolean {
  try {
    return window.localStorage.getItem(GUIDE_SEEN_KEY) !== "1";
  } catch {
    return false;
  }
}

export function markGuideSeen(): void {
  try {
    window.localStorage.setItem(GUIDE_SEEN_KEY, "1");
  } catch {
    // Ignore storage restrictions
  }
}

type Props = {
  open: boolean;
  initialTab?: "overview" | "compute" | "screen";
  onClose: () => void;
};

export function StudioGuideModal({ open, initialTab = "overview", onClose }: Props) {
  const { active } = useChannel();
  const { push } = useToast();
  const { pathname } = useLocation();
  const ref = useRef<HTMLDialogElement | null>(null);
  const [tab, setTab] = useState<"overview" | "compute" | "screen">(initialTab);
  const [effCfg, setEffCfg] = useState<EffectiveConfigPayload | null>(null);
  const [setupItems, setSetupItems] = useState<{ id: string; label: string; ok: boolean; hint: string }[]>([]);

  const loadLive = useCallback(async () => {
    const [eff, sup] = await Promise.all([
      api.getEffectiveConfig(active || undefined).catch(() => null),
      api.setup(active || undefined).catch(() => null),
    ]);
    setEffCfg(eff);
    setSetupItems(sup?.items ?? []);
  }, [active]);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (open && !el.open) {
      setTab(initialTab);
      el.showModal();
      void loadLive();
    } else if (!open && el.open) {
      el.close();
    }
  }, [initialTab, loadLive, open]);

  const dismiss = () => {
    markGuideSeen();
    onClose();
  };

  const quickFixColab = async () => {
    try {
      await api.patchConfig({ "cinema.visual_backend": "colab_hub" }, active || undefined);
      push("Cinema visual backend switched to colab_hub", "ok");
      await loadLive();
    } catch {
      push("Could not update backend setting", "err");
    }
  };

  const screenTip = tipsForPath(pathname);

  return (
    <dialog
      ref={ref}
      className="search-palette guide-dialog"
      aria-labelledby="studio-guide-title"
      onClose={dismiss}
      onClick={(e) => {
        if (e.target === ref.current) dismiss();
      }}
    >
      <div className="guide-dialog__head">
        <div className="stack-xs">
          <h2 id="studio-guide-title" className="row-actions">
            <HelpCircle size={18} aria-hidden="true" />
            <span>Interactive Studio Guide</span>
          </h2>
          <p className="muted">
            Live walkthrough for <strong>{active || "ClawUpload Studio"}</strong>. Re-open anytime
            from the <code>?</code> button in the top bar.
          </p>
        </div>
        <button
          type="button"
          className="btn btn--ghost btn--icon guide-dialog__close"
          aria-label="Close guide"
          onClick={dismiss}
        >
          <X size={18} aria-hidden="true" />
        </button>
      </div>

      <SegmentedControl
        ariaLabel="Interactive guide section"
        options={[
          { value: "overview", label: "How It Works" },
          { value: "compute", label: "Compute & Models" },
          { value: "screen", label: "This Screen" },
        ]}
        value={tab}
        onChange={setTab}
      />

      {tab === "overview" && (
        <div className="stack">
          <div className="card-grid">
            <div className="panel panel--inset stack-xs">
              <div className="row-actions">
                <Video size={16} aria-hidden="true" />
                <h3>Shorts (9:16)</h3>
              </div>
              <p className="hint">Fast deterministic clips from your channel queue. No lip-sync.</p>
            </div>
            <div className="panel panel--inset stack-xs">
              <div className="row-actions">
                <Film size={16} aria-hidden="true" />
                <h3>Long Video (16:9)</h3>
              </div>
              <p className="hint">Educational explainers pulling from Long Queue + AI Curator.</p>
            </div>
            <div className="panel panel--inset stack-xs">
              <div className="row-actions">
                <Clapperboard size={16} aria-hidden="true" />
                <h3>Cinema</h3>
              </div>
              <p className="hint">Canon cast, Casting Room chat, lip-sync, and spend-capped gates.</p>
            </div>
          </div>

          <div className="panel panel--inset stack-sm">
            <h3>Recommended First-Run Order</h3>
            <ol className="stepper">
              <li className="stepper__item">1. Secrets: Channel &amp; OAuth</li>
              <li className="stepper__item">2. Settings: Backend &amp; Voice</li>
              <li className="stepper__item">3. Queues: Add or Curate Topics</li>
              <li className="stepper__item">4. Create or 90s Pilot</li>
            </ol>
          </div>

          {setupItems.length > 0 && (
            <ul className="checklist">
              {setupItems.map((it) => (
                <li key={it.id}>
                  <span className="row-actions">
                    {it.ok ? (
                      <CheckCircle2 size={15} aria-hidden="true" />
                    ) : (
                      <Circle size={15} aria-hidden="true" />
                    )}
                    <span>
                      <strong>{it.label}</strong> — <span className="muted">{it.hint}</span>
                    </span>
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {tab === "compute" && (
        <EffectiveModelMap data={effCfg} onQuickFixBackend={() => void quickFixColab()} />
      )}

      {tab === "screen" && (
        <div className="panel panel--inset stack-sm">
          <h3>{screenTip.title}</h3>
          <p className="muted">{screenTip.summary}</p>
          <ol className="inline-list">
            {screenTip.steps.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ol>
        </div>
      )}

      <div className="row-between">
        <div className="row-actions">
          <Link className="btn btn--sm" to="/more/secrets" onClick={dismiss}>
            Open Secrets
          </Link>
          <Link className="btn btn--sm" to="/more/config" onClick={dismiss}>
            Open Settings
          </Link>
          <Link className="btn btn--sm btn--ghost" to="/guide" onClick={dismiss}>
            Full Handbook
          </Link>
        </div>
        <button type="button" className="btn btn--primary" onClick={dismiss}>
          Got It
        </button>
      </div>
    </dialog>
  );
}
