import { useCallback, useEffect, useMemo, useState } from "react";
import {
  api,
  formatApiError,
  type PlaylistProfile,
  type RunRecord,
  type StudioStatus,
} from "../api/client";
import { SegmentedControl } from "../components/SegmentedControl";
import { Switch } from "../components/Switch";
import { useToast } from "../components/Toast";
import { useChannel } from "../state/channel";

export function ProduceScreen() {
  const { active } = useChannel();
  const { push } = useToast();
  const [pipeline, setPipeline] = useState<"shorts" | "long">("shorts");
  const [fromFile, setFromFile] = useState(true);
  const [topic, setTopic] = useState("");
  const [promptOverride, setPromptOverride] = useState("");
  const [niche, setNiche] = useState("");
  const [niches, setNiches] = useState<string[]>([]);
  const [shortsPlaylists, setShortsPlaylists] = useState<PlaylistProfile[]>([]);
  const [longPlaylists, setLongPlaylists] = useState<PlaylistProfile[]>([]);
  const [musicTracks, setMusicTracks] = useState<string[]>([]);
  const [numScenes, setNumScenes] = useState("");
  const [numImages, setNumImages] = useState("");
  const [includeMusic, setIncludeMusic] = useState(true);
  const [musicPath, setMusicPath] = useState("");
  const [status, setStatus] = useState<StudioStatus | null>(null);
  const [run, setRun] = useState<RunRecord | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [setupReady, setSetupReady] = useState(true);

  const refresh = useCallback(async () => {
    try {
      const [s, n, pl, mt, sup, cfg] = await Promise.all([
        api.status(active || undefined),
        api.catalogNiches(),
        api.catalogPlaylists().catch(() => ({ shorts: [], long: [] })),
        api.catalogMusic().catch(() => ({ tracks: [] })),
        api.setup(active || undefined).catch(() => ({ ready_to_produce: false })),
        api.getConfig(active || undefined).catch(() => ({})),
      ]);
      setStatus(s);
      setNiches(n.niches);
      setShortsPlaylists(pl.shorts ?? []);
      setLongPlaylists(pl.long ?? []);
      setMusicTracks(mt.tracks ?? []);
      setSetupReady(sup.ready_to_produce);
      if (!niche && n.niches[0]) setNiche(n.niches[0]);
      const cfgRec = cfg as Record<string, unknown>;
      if (typeof cfgRec["audio.include_music"] === "boolean") {
        setIncludeMusic(cfgRec["audio.include_music"]);
      }
      if (typeof cfgRec["audio.music_path"] === "string") {
        setMusicPath(cfgRec["audio.music_path"]);
      }
    } catch (e) {
      setError(formatApiError(e));
    }
  }, [active, niche]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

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

  const blocked: string[] = [];
  if (!active) blocked.push("Select or create a channel");
  if (!setupReady) blocked.push("Finish Setup first");
  if (status?.readiness && !status.readiness.openrouter_configured) blocked.push("OpenRouter key missing");
  if (status?.readiness && !status.readiness.channel_oauth_ready) blocked.push("Channel OAuth missing");
  if (status?.readiness?.uploads_paused) blocked.push("Uploads paused for this channel");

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

  return (
    <section className="stack" aria-labelledby="produce-heading">
      <div className="panel">
        <div className="panel__head">
          <div>
            <h1 id="produce-heading">Produce</h1>
            <p className="muted">Runs execute in an isolated per-channel subprocess.</p>
          </div>
          <span className="badge badge--info">
            {active || "—"} → {targetPlaylist}
          </span>
        </div>

        {blocked.length > 0 && (
          <div className="row-actions">
            {blocked.map((b) => (
              <span key={b} className="badge badge--warn">
                {b}
              </span>
            ))}
          </div>
        )}

        <div className="field">
          <span className="field__label">Pipeline</span>
          <SegmentedControl
            ariaLabel="Pipeline type"
            options={[
              { value: "shorts", label: "Shorts (9:16)" },
              { value: "long", label: "Long-form (16:9)" },
            ]}
            value={pipeline}
            onChange={setPipeline}
          />
        </div>

        {pipeline === "long" && (
          <label className="field">
            Niche (chooses long-form playlist)
            <select value={niche} onChange={(e) => setNiche(e.target.value)}>
              {niches.map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </select>
          </label>
        )}

        {pipeline === "shorts" && (
          <Switch
            label="Pull next topic from queue file"
            description="Turn off to specify a one-off topic below."
            checked={fromFile && !topic.trim()}
            onChange={(checked) => setFromFile(checked)}
          />
        )}

        <label className="field">
          Topic override (optional)
          <input
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            placeholder={pipeline === "shorts" ? "Leave blank to use next pending topic" : "Custom video topic"}
          />
        </label>

        <details className="disclosure">
          <summary>Script, media counts &amp; music</summary>
          <div className="disclosure__body">
            <label className="field">
              Prompt / script override (optional)
              <textarea
                rows={4}
                value={promptOverride}
                onChange={(e) => setPromptOverride(e.target.value)}
                placeholder="Paste a custom script or prompt instructions…"
              />
            </label>
            <div className="field-grid">
              <label className="field">
                Scene count (optional)
                <input
                  type="number"
                  min={2}
                  max={60}
                  value={numScenes}
                  onChange={(e) => setNumScenes(e.target.value)}
                  placeholder="Default"
                />
              </label>
              <label className="field">
                Still images (optional)
                <input
                  type="number"
                  min={0}
                  max={60}
                  value={numImages}
                  onChange={(e) => setNumImages(e.target.value)}
                  placeholder="Default"
                />
              </label>
            </div>
            <Switch
              label="Include background music"
              checked={includeMusic}
              onChange={setIncludeMusic}
            />
            {includeMusic && (
              <label className="field">
                Music track (blank = auto by mood)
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
        </details>

        <div className="row-actions">
          <button
            type="button"
            className="btn btn--primary"
            onClick={() => void start()}
            disabled={busy || blocked.length > 0}
          >
            {busy ? "Starting…" : `Start ${pipeline} run`}
          </button>
        </div>
        {error && <p className="badge badge--warn">{error}</p>}
      </div>

      {run && (
        <div className="panel">
          <div className="panel__head">
            <h2>Run dock</h2>
            <span
              className={`badge ${run.status === "completed" ? "badge--ok" : run.status === "failed" ? "badge--warn" : "badge--info"}`}
            >
              {run.status}
            </span>
          </div>
          <p>
            <strong>{run.pipeline}</strong> · {run.channel ?? active} · stage {run.stage}
          </p>
          <p className="muted">
            <code>{run.run_id}</code>
          </p>
          {run.error && <p className="badge badge--warn">{run.error}</p>}
        </div>
      )}
    </section>
  );
}
