import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Check, Copy, Search } from "lucide-react";
import { api, type ComputeHubStatus, type EffectiveConfigPayload } from "../api/client";
import { EffectiveModelMap } from "../components/EffectiveModelMap";
import { copyToClipboard } from "../components/statusHelpers";
import { useToast } from "../components/Toast";
import { useChannel } from "../state/channel";

type GuideChapter = {
  id: string;
  title: string;
  summary: string;
  statusKey?: "keys" | "channel" | "voice" | "hub";
  steps: string[];
  commands: { label: string; cmd: string }[];
  actionTo: string;
  actionLabel: string;
};

const CHAPTERS: GuideChapter[] = [
  {
    id: "setup-channel",
    title: "1. First-Time Channel Setup",
    summary: "Each channel gets its own isolated credentials folder under output/channels/<CHANNEL>/.",
    statusKey: "channel",
    steps: [
      "Open Secrets and create a channel name (uppercase letters/numbers, such as TOPICSDIGEST).",
      "Upload Google OAuth client_secrets.json and complete the YouTube authorization link.",
      "Save that channel's OpenRouter API key and optional env.json overrides.",
      "Return to Dashboard to confirm the onboarding stepper turns green.",
    ],
    commands: [
      { label: "List active channels", cmd: "./run.sh channels list" },
      { label: "Check studio readiness", cmd: "./run.sh status" },
    ],
    actionTo: "/more/secrets",
    actionLabel: "Open Secrets",
  },
  {
    id: "shorts",
    title: "2. Producing Shorts (9:16)",
    summary: "Deterministic fast pipeline with zero lip-sync or last-frame chaining overhead.",
    statusKey: "keys",
    steps: [
      "Add topics in Content & Queues (Shorts tab) or paste one topic per line in bulk.",
      "Open Create, pick Shorts (9:16), and verify the Channel to YouTube Playlist preview.",
      "Optionally turn on background music, override scene/image counts, or paste a custom script.",
      "Use Health & Farmer to configure an optional per-channel timer with active hours and daily cap.",
    ],
    commands: [
      { label: "Audit Shorts queue", cmd: "./run.sh topics audit --channel TOPICSDIGEST" },
      {
        label: "Run one Short from CLI",
        cmd: './run.sh run --pipeline shorts --channel TOPICSDIGEST --topic "Why memory bends time" --num-images 4 --num-videos 2',
      },
    ],
    actionTo: "/topics?tab=shorts",
    actionLabel: "Open Shorts Queue",
  },
  {
    id: "long-curator",
    title: "3. Educational Long Videos & AI Curator",
    summary: "Thoughtful 16:9 explainers backed by an isolated Long-form queue and upstream topic curator.",
    steps: [
      "Switch to Content & Queues, select AI Topic Curator, choose a niche, and draft ideas into your queue.",
      "Review or add manual topics under the Long Queue tab (stored separately from Shorts).",
      "Open Create, choose Long-form (16:9), pick the matching niche, and launch — pending Long Queue items play first when Topic is blank.",
      "Inspect the finished run's events.jsonl decision trace from Dashboard.",
    ],
    commands: [
      { label: "Draft 5 long-form ideas", cmd: "./run.sh topics long-curate --niche philosophy --count 5" },
      { label: "List long-form queue", cmd: "./run.sh topics long-list --niche philosophy" },
    ],
    actionTo: "/topics?tab=curator",
    actionLabel: "Open Topic Curator",
  },
  {
    id: "cinema-casting",
    title: "4. Cinema Universes, Casting Room & Model Approval",
    summary: "Episodic AI movies with canon packs, two-way Casting Director chat, plot mandates, and soft retirement.",
    steps: [
      "Create a universe in Cinema Studio (Cast & Models tab), then add characters and locations.",
      "Generate a canon pack and voice seed from text (manual uploads are optional).",
      "Approve or reject each character's generated model portrait right from the card grid.",
      "Use Casting Room to propose new cast, inject Plot Mandates, and click Lock & Inject when ready.",
    ],
    commands: [
      { label: "List universes", cmd: "./run.sh universe list" },
      { label: "Check cast & status", cmd: "./run.sh universe cast list <ID>" },
      { label: "Add a plot mandate", cmd: './run.sh universe plot add <ID> --summary "Power fails in Act 2"' },
    ],
    actionTo: "/cinema?tab=room",
    actionLabel: "Open Casting Room",
  },
  {
    id: "colab-hub",
    title: "5. Free Colab T4 vs OpenRouter Failover",
    summary: "Zero-tunnel Google Drive mailbox runs open-source models first, then budget OpenRouter API if offline.",
    statusKey: "hub",
    steps: [
      "Free T4 hosts Qwen3-TTS (Apache 2.0), FLUX-schnell stills, MuseTalk lip-sync, and Whisper.",
      "Free TPU v5e-1 handles llm_batch only; media automatically routes to T4 or OpenRouter.",
      "Jobs never queue while Colab is offline (instant failover to OpenRouter / gTTS).",
      "Toggle individual tasks (LLM, Image, Video, Voice, Whisper, Lip-sync) inside Settings.",
    ],
    commands: [
      { label: "Check Compute Hub status", cmd: "./run.sh hub status" },
      { label: "Fix root-owned hub folder", cmd: 'sudo chown -R "$USER:$USER" compute_hub/' },
    ],
    actionTo: "/more/health",
    actionLabel: "Check Compute Hub",
  },
  {
    id: "pilot-budget",
    title: "6. 90-Second Pilot & Hard Spend Cap",
    summary: "Always validate a universe with a low-cost 90s pilot before running an 11-minute all-video episode.",
    steps: [
      "Open Cinema Studio and switch to Launch Episode.",
      "Select the 90s Pilot format card and review the live estimated cost against the $20 hard cap.",
      "Enable Review Only to pause at Story, CanonRefs, Board, and Picture approval gates.",
      "If OpenRouter rejects an I2V frame with HTTP 400, the run pauses safely instead of wasting credits.",
    ],
    commands: [
      {
        label: "Estimate pilot cost",
        cmd: "./run.sh movie estimate --duration 90 --render-mode all_video --resolution 720p",
      },
      { label: "List recent runs", cmd: "./run.sh runs list" },
      { label: "Stage approval help", cmd: "./run.sh movie approve --help" },
    ],
    actionTo: "/cinema?tab=launch",
    actionLabel: "Launch Pilot",
  },
  {
    id: "traces-troubleshoot",
    title: "7. Traces, Logs & Troubleshooting",
    summary: "Every Shorts, Long, and Movie run writes a secret-free events.jsonl trace (plus optional OTel export).",
    steps: [
      "Click Inspect Trace on Dashboard, or Trace / View Trace on Cinema Runs, to audit routing, latency, and cost.",
      "If Sign-In returns 401, confirm CONTROL_API_BEARER_TOKEN is set in your server .env.",
      "If the CLI hits PermissionError on CSV or compute_hub files written by Docker, run chown to your user.",
      "Rebuild the Docker image after updating requirements.txt so LangGraph and OTel pins match.",
    ],
    commands: [
      { label: "List recent traces", cmd: "./run.sh runs list" },
      { label: "Inspect one run trace", cmd: "./run.sh runs trace --run-id <RUN_ID>" },
      { label: "Run repo verification gate", cmd: "bash harness/verify.sh" },
    ],
    actionTo: "/",
    actionLabel: "Back to Dashboard",
  },
];

export function GuideScreen() {
  const { active } = useChannel();
  const { push } = useToast();
  const [query, setQuery] = useState("");
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [setupMap, setSetupMap] = useState<Record<string, boolean>>({});
  const [hub, setHub] = useState<ComputeHubStatus | null>(null);
  const [effCfg, setEffCfg] = useState<EffectiveConfigPayload | null>(null);

  useEffect(() => {
    void api
      .setup(active || undefined)
      .then((res) => {
        const next: Record<string, boolean> = {};
        for (const it of res.items) next[it.id] = it.ok;
        setSetupMap(next);
      })
      .catch(() => setSetupMap({}));
    void api
      .computeHubStatus()
      .then(setHub)
      .catch(() => setHub(null));
    void api
      .getEffectiveConfig(active || undefined)
      .then(setEffCfg)
      .catch(() => setEffCfg(null));
  }, [active]);

  const copyCmd = useCallback(
    async (key: string, cmd: string) => {
      const ok = await copyToClipboard(cmd, push, "Command copied");
      if (ok) {
        setCopiedKey(key);
        window.setTimeout(() => setCopiedKey((prev) => (prev === key ? null : prev)), 1800);
      }
    },
    [push],
  );

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return CHAPTERS;
    return CHAPTERS.filter(
      (c) =>
        c.title.toLowerCase().includes(q) ||
        c.summary.toLowerCase().includes(q) ||
        c.steps.some((s) => s.toLowerCase().includes(q)) ||
        c.commands.some((m) => m.cmd.toLowerCase().includes(q)),
    );
  }, [query]);

  const getDot = (key?: GuideChapter["statusKey"]) => {
    if (!key) return null;
    if (key === "hub") {
      return hub?.online
        ? { ok: true, label: "Colab Online" }
        : { ok: false, label: "API Failover" };
    }
    const ok = Boolean(setupMap[key]);
    return { ok, label: ok ? "Ready" : "Needs Setup" };
  };

  return (
    <section className="stack" aria-labelledby="guide-heading">
      <div className="brand-hero">
        <div className="panel__head">
          <div className="stack-sm guide-copy">
            <h1 id="guide-heading">ClawUpload Studio Guide</h1>
            <p className="muted">
              Plain-English handbook for running Shorts, educational Long-form explainers, and
              episodic AI cinema with live readiness dots and copyable CLI commands.
            </p>
            <div className="row-actions">
              <span className="badge badge--brand">Shorts: Deterministic 9:16</span>
              <span className="badge badge--info">Long: Educational + Queue</span>
              <span className="badge badge--ok">Cinema: Canon + Lip-Sync + Gates</span>
              <button
                type="button"
                className="btn btn--sm btn--primary"
                onClick={() => window.dispatchEvent(new CustomEvent("clawupload:open-welcome"))}
              >
                Open Interactive Walkthrough
              </button>
            </div>
          </div>
          <img
            src="/app/brand/clawupload-mark-full.svg"
            alt="ClawUpload stamp mark"
            width={92}
            height={110}
            className="guide-stamp"
          />
        </div>
      </div>

      <EffectiveModelMap data={effCfg} />

      <div className="panel">
        <div className="row-between">
          <label className="field field--grow">
            <span className="visually-hidden">Filter guide chapters</span>
            <div className="search-palette__bar">
              <Search size={16} aria-hidden="true" className="search-palette__icon" />
              <input
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search steps, commands, or fixes (e.g. chown, pilot, colab)…"
              />
            </div>
          </label>
          <span className="hint tabular">{filtered.length} chapter(s)</span>
        </div>
      </div>

      <div className="stack">
        {filtered.length === 0 ? (
          <p className="muted">No guide chapters match “{query}”.</p>
        ) : (
          filtered.map((ch) => {
            const dot = getDot(ch.statusKey);
            return (
              <article key={ch.id} id={ch.id} className="panel scroll-anchor">
                <div className="panel__head">
                  <div>
                    <h2>{ch.title}</h2>
                    <p className="muted">{ch.summary}</p>
                  </div>
                  <div className="row-actions">
                    {dot && (
                      <span className={`badge ${dot.ok ? "badge--ok" : "badge--warn"}`}>
                        <span className={`status-dot ${dot.ok ? "status-dot--ok" : "status-dot--warn"}`} />
                        {dot.label}
                      </span>
                    )}
                    <Link className="btn btn--sm" to={ch.actionTo}>
                      {ch.actionLabel}
                    </Link>
                  </div>
                </div>

                <ol className="inline-list">
                  {ch.steps.map((step) => (
                    <li key={step}>{step}</li>
                  ))}
                </ol>

                {ch.commands.length > 0 && (
                  <div className="stack-sm">
                    {ch.commands.map((item, idx) => {
                      const key = `${ch.id}-${idx}`;
                      const copied = copiedKey === key;
                      return (
                        <div key={key} className="stack-xs">
                          <span className="hint">{item.label}</span>
                          <div className="code-block">
                            <pre>{item.cmd}</pre>
                            <button
                              type="button"
                              className="btn btn--sm btn--ghost"
                              aria-label={`Copy command: ${item.label}`}
                              onClick={() => void copyCmd(key, item.cmd)}
                            >
                              {copied ? (
                                <Check size={14} aria-hidden="true" />
                              ) : (
                                <Copy size={14} aria-hidden="true" />
                              )}
                              <span>{copied ? "Copied" : "Copy"}</span>
                            </button>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </article>
            );
          })
        )}
      </div>
    </section>
  );
}
