import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Circle,
  Film,
  Music,
  Play,
  Video,
} from "lucide-react";
import {
  api,
  formatApiError,
  type EffectiveConfigPayload,
  type PlaylistProfile,
  type RunRecord,
  type StudioStatus,
} from "../api/client";
import { CostBreakdownCard } from "../components/CostBreakdownCard";
import { runStatusBadge } from "../components/statusHelpers";
import { Switch } from "../components/Switch";
import { TraceDrawer } from "../components/TraceDrawer";
import { useToast } from "../components/Toast";
import { useChannel } from "../state/channel";

const RUN_STAGES = [
  { id: "queued", label: "Queued" },
  { id: "running", label: "Generating" },
  { id: "done", label: "Finished" },
] as const;

export function ProduceScreen() {
  const { active } = useChannel();
  const { push } = useToast();
  const [params, setParams] = useSearchParams();
  const rawPipe = params.get("pipeline");
  const pipeline: "shorts" | "long" = rawPipe === "long" ? "long" : "shorts";

  const setPipeline = (next: "shorts" | "long") => {
    const copy = new URLSearchParams(params);
    copy.set("pipeline", next);
    setParams(copy, { replace: true });
  };

  const [fromFile, setFromFile] = useState(true);
  const [topic, setTopic] = useState("");
  const [promptOverride, setPromptOverride] = useState("");
  const [niche, setNiche] = useState("");
  const [niches, setNiches] = useState<string[]>([]);
  const [longQueueCount, setLongQueueCount] = useState<number>(0);
  const [shortsPlaylists, setShortsPlaylists] = useState<PlaylistProfile[]>([]);
  const [longPlaylists, setLongPlaylists] = useState<PlaylistProfile[]>([]);
  const [musicTracks, setMusicTracks] = useState<string[]>([]);
  const [numScenes, setNumScenes] = useState("");
  const [numImages, setNumImages] = useState("");
  const [includeMusic, setIncludeMusic] = useState(true);
  const [musicPath, setMusicPath] = useState("");
  const [effCfg, setEffCfg] = useState<EffectiveConfigPayload | null>(null);
  const [status, setStatus] = useState<StudioStatus | null>(null);
  const [run, setRun] = useState<RunRecord | null>(null);
  const [traceRunId, setTraceRunId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [setupReady, setSetupReady] = useState(true);

  const refresh = useCallback(async () => {
    try {
      const [s, n, pl, mt, sup, eff] = await Promise.all([
        api.status(active || undefined),
        api.catalogNiches(),
        api.catalogPlaylists(active || undefined).catch(() => ({ shorts: [], long: [] })),
        api.catalogMusic().catch(() => ({ tracks: [] })),
        api.setup(active || undefined).catch(() => ({ ready_to_produce: false })),
        api.getEffectiveConfig(active || undefined).catch(() => null),
      ]);
      setStatus(s);
      setNiches(n.niches);
      setShortsPlaylists(pl.shorts ?? []);
      setLongPlaylists(pl.long ?? []);
      setMusicTracks(mt.tracks ?? []);
      setSetupReady(sup.ready_to_produce);
      setEffCfg(eff);
      const defaultNiche = String(eff?.values["active_configurations.long.default_niche"] ?? "");
      setNiche((cur) =>
        cur && n.niches.includes(cur)
          ? cur
          : defaultNiche && n.niches.includes(defaultNiche)
            ? defaultNiche
            : n.niches[0] || "",
      );
      const pipeScenes =
        pipeline === "long"
          ? eff?.values["active_configurations.long.num_scenes"] ?? 22
          : eff?.values["active_configurations.shorts.default_num_scenes"] ?? 6;
      const pipeImages =
        pipeline === "long"
          ? eff?.values["active_configurations.long.num_images"] ?? 15
          : eff?.values["active_configurations.shorts.default_num_images"] ?? 4;
      const parsedScenes = Number(pipeScenes);
      const parsedImages = Number(pipeImages);
      setNumScenes(String(Number.isFinite(parsedScenes) && parsedScenes > 0 ? parsedScenes : pipeline === "long" ? 22 : 6));
      setNumImages(String(Number.isFinite(parsedImages) && parsedImages >= 0 ? parsedImages : pipeline === "long" ? 15 : 4));
      setIncludeMusic(
        typeof eff?.values["audio.include_music"] === "boolean"
          ? eff.values["audio.include_music"]
          : true,
      );
      setMusicPath(
        typeof eff?.values["audio.music_path"] === "string" ? eff.values["audio.music_path"] : "",
      );
    } catch (e) {
      setError(formatApiError(e));
    }
  }, [active, pipeline]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  useEffect(() => {
    if (pipeline !== "long" || !niche || !active) {
      setLongQueueCount(0);
      return;
    }
    const ctrl = new AbortController();
    void api
      .listLongTopics(niche, active, ctrl.signal)
      .then((res) => {
        if (!ctrl.signal.aborted) setLongQueueCount(res.pending_count ?? 0);
      })
      .catch(() => {
        if (!ctrl.signal.aborted) setLongQueueCount(0);
      });
    return () => ctrl.abort();
  }, [active, niche, pipeline]);

  useEffect(() => {
    if (!run || run.status === "completed" || run.status === "failed") return;
    const id = window.setInterval(() => {
      void api
        .getRun(run.run_id)
        .then(setRun)
        .catch((e) => setError(formatApiError(e)));
    }, 2000);
    return () => window.clearInterval(id);
  }, [run]);

  const targetPlaylist = useMemo(() => {
    if (pipeline === "shorts") {
      const match = shortsPlaylists.find(
        (p) => String(p.channel ?? "").toUpperCase() === active.toUpperCase(),
      );
      return match ? String(match.youtube_playlist ?? "") : "(auto-register on run)";
    }
    const match = longPlaylists.find(
      (p) => String(p.niche ?? "").toLowerCase() === niche.toLowerCase(),
    );
    return match ? String(match.youtube_playlist ?? "") : "(default niche playlist)";
  }, [active, longPlaylists, niche, pipeline, shortsPlaylists]);

  const configuredDefaults = useMemo(() => {
    if (pipeline === "long") {
      return {
        scenes: Number(effCfg?.values["active_configurations.long.num_scenes"] ?? 22) || 22,
        stills: Number(effCfg?.values["active_configurations.long.num_images"] ?? 15) || 15,
      };
    }
    return {
      scenes: Number(effCfg?.values["active_configurations.shorts.default_num_scenes"] ?? 6) || 6,
      stills: Number(effCfg?.values["active_configurations.shorts.default_num_images"] ?? 4) || 4,
    };
  }, [effCfg, pipeline]);

  const mediaMix = useMemo(() => {
    const scenes = Math.max(
      1,
      numScenes.trim() ? Number(numScenes) || configuredDefaults.scenes : configuredDefaults.scenes,
    );
    const stillsRaw = numImages.trim() ? Number(numImages) : configuredDefaults.stills;
    const stills = Math.max(0, Math.min(scenes, Number.isFinite(stillsRaw) ? stillsRaw : 0));
    const motion = Math.max(0, scenes - stills);
    const isDefault =
      scenes === configuredDefaults.scenes && stills === configuredDefaults.stills;
    return {
      scenes,
      stills,
      motion,
      stillPct: Math.round((stills / scenes) * 100),
      motionPct: Math.round((motion / scenes) * 100),
      isDefault,
    };
  }, [configuredDefaults, numImages, numScenes]);

  const blockers = useMemo(() => {
    const list: { label: string; to: string; cta: string }[] = [];
    if (!active) {
      list.push({ label: "Select or create a channel", to: "/more/secrets", cta: "Open Secrets" });
    }
    if (!setupReady) {
      list.push({ label: "Finish channel setup checklist", to: "/more/setup", cta: "Open Setup" });
    }
    if (status?.readiness && !status.readiness.openrouter_configured) {
      list.push({ label: "OpenRouter API key missing", to: "/more/secrets", cta: "Add Key" });
    }
    if (status?.readiness && !status.readiness.channel_oauth_ready) {
      list.push({ label: "YouTube OAuth not connected", to: "/more/secrets", cta: "Connect" });
    }
    return list;
  }, [active, setupReady, status]);

  const start = async () => {
    setBusy(true);
    setError(null);
    try {
      const body: Record<string, unknown> = {
        pipeline,
        channel: active,
        topic: topic.trim() || undefined,
        prompt_override: promptOverride.trim() || undefined,
        from_file: pipeline === "shorts" && fromFile && !topic.trim(),
        niche: pipeline === "long" ? niche : undefined,
        include_music: includeMusic,
        music_path: includeMusic && musicPath ? musicPath : undefined,
      };
      if (numScenes.trim()) body.num_scenes = Number(numScenes);
      if (numImages.trim()) body.num_images = Number(numImages);
      const rec = await api.startRun(body);
      setRun(rec);
      push(`Started ${pipeline} run for ${active}`, "ok");
    } catch (e) {
      const msg = formatApiError(e);
      setError(msg);
      push(msg, "err");
    } finally {
      setBusy(false);
    }
  };

  const runStageState = (stageId: (typeof RUN_STAGES)[number]["id"]) => {
    if (!run) return "idle";
    if (run.status === "completed") return "done";
    if (run.status === "failed") return stageId === "done" ? "warn" : "done";
    if (run.status === "queued") return stageId === "queued" ? "active" : "idle";
    if (stageId === "queued") return "done";
    if (stageId === "running") return "active";
    return "idle";
  };

  const musicEnvLocked = effCfg?.sources["audio.include_music"]?.source === "env";
  const videoModelLabel = effCfg?.model_map.video?.model ?? "bytedance/seedance-2.5-flash";
  const voiceLabel = effCfg?.voice_effective ?? status?.infra.effective_voice_provider ?? "gtts";

  return (
    <section className="stack" aria-labelledby="produce-heading">
      <div className="page-header">
        <div className="page-header__copy">
          <h1 id="produce-heading">Create Video</h1>
          <p className="muted">
            Deterministic single-video run in an isolated subprocess for{" "}
            <strong>{active || "your channel"}</strong>.
          </p>
        </div>
        <Link className="btn btn--ghost btn--sm" to="/topics">
          Open Queues
        </Link>
      </div>

      {error && (
        <p className="badge badge--err badge--wrap" role="alert">
          {error}
        </p>
      )}

      <div className="split-layout">
        <div className="stack">
          <div className="panel">
            <h2>1. Format</h2>
            <div className="card-grid">
              <button
                type="button"
                className={`format-card ${pipeline === "shorts" ? "format-card--selected" : ""}`}
                aria-pressed={pipeline === "shorts"}
                onClick={() => setPipeline("shorts")}
              >
                <div className="format-card__top">
                  <div
                    className={`aspect-frame aspect-frame--9x16 ${pipeline === "shorts" ? "aspect-frame--active" : ""}`}
                  >
                    9:16
                  </div>
                  <Video size={18} aria-hidden="true" />
                </div>
                <div className="stack-xs">
                  <h3>Shorts</h3>
                  <p className="muted">Fast vertical clip from your Shorts queue or a one-off prompt.</p>
                </div>
              </button>

              <button
                type="button"
                className={`format-card ${pipeline === "long" ? "format-card--selected" : ""}`}
                aria-pressed={pipeline === "long"}
                onClick={() => setPipeline("long")}
              >
                <div className="format-card__top">
                  <div
                    className={`aspect-frame aspect-frame--16x9 ${pipeline === "long" ? "aspect-frame--active" : ""}`}
                  >
                    16:9
                  </div>
                  <Film size={18} aria-hidden="true" />
                </div>
                <div className="stack-xs">
                  <h3>Long-form Video</h3>
                  <p className="muted">Thoughtful educational explainer matched to a niche playlist.</p>
                </div>
              </button>
            </div>
          </div>

          <div className="panel">
            <h2>2. Topic &amp; Script</h2>
            {pipeline === "long" && (
              <label className="field">
                Niche (selects YouTube playlist &amp; Long Queue)
                <select value={niche} onChange={(e) => setNiche(e.target.value)}>
                  {niches.length === 0 && <option value="">No niches configured</option>}
                  {niches.map((n) => (
                    <option key={n} value={n}>
                      {n}
                    </option>
                  ))}
                </select>
                <span className="hint tabular">
                  {longQueueCount > 0
                    ? `${longQueueCount} queued topic(s) ready in Long Queue (next unused plays first when Topic is blank).`
                    : "Queue empty — leaving Topic blank drafts fresh ideas automatically."}
                </span>
              </label>
            )}

            {pipeline === "shorts" && (
              <Switch
                label="Pull next topic from queue file"
                description="Turn off or type a topic below to run a one-off Short."
                checked={fromFile && !topic.trim()}
                onChange={(checked) => setFromFile(checked)}
              />
            )}

            <label className="field">
              {pipeline === "shorts" ? "Topic override (optional)" : "Video topic override (optional)"}
              <input
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                placeholder={
                  pipeline === "shorts"
                    ? "Leave blank to pull next pending topic…"
                    : "Leave blank to pull from Long Queue or auto-generate…"
                }
              />
            </label>

            <label className="field">
              Prompt / script override (optional)
              <textarea
                rows={4}
                value={promptOverride}
                onChange={(e) => setPromptOverride(e.target.value)}
                placeholder="Paste a custom script or creative direction…"
              />
            </label>
          </div>

          <div className="panel">
            <div className="panel__head">
              <div>
                <h2>3. Visual Mix &amp; Audio</h2>
                <p className="muted">
                  Defaults synced from Settings for <strong>{active || "global"}</strong>.
                </p>
              </div>
              {mediaMix.isDefault ? (
                <span className="badge">Settings Defaults</span>
              ) : (
                <button
                  type="button"
                  className="btn btn--sm btn--ghost"
                  onClick={() => {
                    setNumScenes(String(configuredDefaults.scenes));
                    setNumImages(String(configuredDefaults.stills));
                  }}
                >
                  Reset Defaults
                </button>
              )}
            </div>

            <div className="field-grid">
              <label className="field">
                Scene count (optional)
                <input
                  type="number"
                  min={pipeline === "long" ? 8 : 2}
                  max={60}
                  value={numScenes}
                  onChange={(e) => setNumScenes(e.target.value)}
                  placeholder={`Default (${configuredDefaults.scenes})`}
                />
              </label>
              <label className="field">
                Still images (optional)
                <input
                  type="number"
                  min={pipeline === "long" ? 4 : 0}
                  max={60}
                  value={numImages}
                  onChange={(e) => setNumImages(e.target.value)}
                  placeholder={`Default (${configuredDefaults.stills})`}
                />
              </label>
            </div>

            <div className="stack-xs">
              <progress
                className="cap-meter"
                max={100}
                value={mediaMix.stillPct}
                aria-label={`Still share: ${mediaMix.stillPct}% stills, ${mediaMix.motionPct}% motion`}
              />
              <div className="ratio-legend tabular">
                <span className="ratio-legend__item">
                  <span className="ratio-legend__swatch ratio-legend__swatch--still" />
                  Stills: {mediaMix.stills} ({mediaMix.stillPct}%)
                </span>
                <span className="ratio-legend__item">
                  <span className="ratio-legend__swatch ratio-legend__swatch--video" />
                  Motion / Video: {mediaMix.motion} ({mediaMix.motionPct}%)
                </span>
              </div>
            </div>

            <hr className="divider" />

            <Switch
              label="Include background music"
              description={
                musicEnvLocked
                  ? "Default locked by CLAWUPLOAD_INCLUDE_MUSIC in .env (explicit toggle here overrides this single run)."
                  : "Blends a curated track under voiceover narration."
              }
              checked={includeMusic}
              onChange={setIncludeMusic}
            />
            {includeMusic && (
              <label className="field">
                <span className="field__label">
                  <Music size={14} aria-hidden="true" />
                  Music track
                </span>
                <select value={musicPath} onChange={(e) => setMusicPath(e.target.value)}>
                  <option value="">Auto by mood</option>
                  {musicTracks.map((t) => (
                    <option key={t} value={t}>
                      {t}
                    </option>
                  ))}
                </select>
              </label>
            )}
          </div>
        </div>

        <aside className="split-layout__aside stack" aria-label="Launch preview and status">
          <div className="panel panel--accent">
            <div className="row-between">
              <h2>Destination Preview</h2>
              <span className="badge badge--brand">
                {pipeline === "shorts" ? "9:16 Short" : "16:9 Long"}
              </span>
            </div>

            <div className="panel panel--inset stack-sm">
              <div className="row-between">
                <span className="hint">Channel</span>
                <strong>{active || "None selected"}</strong>
              </div>
              <div className="row-between">
                <span className="hint">Target Playlist</span>
                <strong>{targetPlaylist}</strong>
              </div>
              <div className="row-between">
                <span className="hint">Voice Engine</span>
                <code className="mono">{voiceLabel}</code>
              </div>
              <div className="row-between">
                <span className="hint">Video Model</span>
                <code className="mono">{videoModelLabel}</code>
              </div>
              <div className="row-between">
                <span className="hint">Source</span>
                <span>
                  {topic.trim()
                    ? "One-off topic"
                    : pipeline === "long"
                      ? longQueueCount > 0
                        ? "Long Queue"
                        : "Auto-curated"
                      : fromFile
                        ? "Shorts Queue"
                        : "Prompt / default"}
                </span>
              </div>
            </div>

            <CostBreakdownCard
              pipeline={pipeline}
              channel={active || undefined}
              numScenes={mediaMix.scenes}
              numImages={mediaMix.stills}
              promptChars={promptOverride.trim().length > 0 ? promptOverride.trim().length : undefined}
              title={`Estimated ${pipeline === "shorts" ? "Short" : "Long Video"} Cost`}
            />

            {status?.readiness?.uploads_paused && (
              <p className="badge badge--info badge--wrap">
                Uploads paused — video will render locally without uploading to YouTube.
              </p>
            )}

            {blockers.length > 0 ? (
              <div className="stack-sm">
                <div className="row-actions">
                  <AlertTriangle size={16} aria-hidden="true" />
                  <strong>Fix before launching</strong>
                </div>
                <ul className="checklist">
                  {blockers.map((b) => (
                    <li key={b.label}>
                      <span className="muted">{b.label}</span>
                      <Link className="btn btn--sm" to={b.to}>
                        {b.cta}
                      </Link>
                    </li>
                  ))}
                </ul>
              </div>
            ) : (
              <p className="badge badge--ok">
                <CheckCircle2 size={14} aria-hidden="true" />
                Ready to run
              </p>
            )}

            <button
              type="button"
              className="btn btn--primary btn--full"
              onClick={() => void start()}
              disabled={busy || blockers.length > 0}
            >
              <Play size={16} aria-hidden="true" />
              <span>
                {busy
                  ? "Starting…"
                  : pipeline === "shorts"
                    ? "Start Shorts Run"
                    : "Start Long Video Run"}
              </span>
            </button>
          </div>

          {run && (
            <div className="panel">
              <div className="panel__head">
                <h2>Live Run</h2>
                <span className={`badge ${runStatusBadge(run.status)}`}>{run.status}</span>
              </div>
              <ol className="stepper" aria-label="Run progress">
                {RUN_STAGES.map((st) => {
                  const state = runStageState(st.id);
                  return (
                    <li
                      key={st.id}
                      className={`stepper__item ${
                        state === "done"
                          ? "stepper__item--done"
                          : state === "active"
                            ? "stepper__item--active"
                            : state === "warn"
                              ? "stepper__item--warn"
                              : ""
                      }`}
                    >
                      {state === "done" ? (
                        <CheckCircle2 size={15} aria-hidden="true" />
                      ) : (
                        <Circle size={15} aria-hidden="true" />
                      )}
                      <span>{st.label}</span>
                    </li>
                  );
                })}
              </ol>
              <p className="hint tabular">
                {run.pipeline} · {run.channel ?? active} · stage <strong>{run.stage}</strong>
              </p>
              <p className="hint">
                <code>{run.run_id}</code>
              </p>
              {run.error && <p className="badge badge--err badge--wrap">{run.error}</p>}
              <button
                type="button"
                className="btn btn--sm btn--full"
                onClick={() => setTraceRunId(run.run_id)}
              >
                <Activity size={14} aria-hidden="true" />
                <span>Inspect Trace</span>
              </button>
            </div>
          )}
        </aside>
      </div>

      {traceRunId && <TraceDrawer runId={traceRunId} onClose={() => setTraceRunId(null)} />}
    </section>
  );
}
