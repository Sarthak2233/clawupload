import { useCallback, useEffect, useState } from "react";
import { Copy, RefreshCw } from "lucide-react";
import {
  api,
  formatApiError,
  type ComputeHubStatus,
  type EffectiveConfigPayload,
  type EffectiveVoiceInfo,
  type StudioStatus,
} from "../api/client";
import { EffectiveModelMap } from "../components/EffectiveModelMap";
import { FarmerTimerPanel } from "../components/FarmerTimerPanel";
import { RunPodBatchPanel } from "../components/RunPodBatchPanel";
import { copyToClipboard } from "../components/statusHelpers";
import { useToast } from "../components/Toast";
import { useChannel } from "../state/channel";

export function HealthScreen() {
  const { active } = useChannel();
  const { push } = useToast();
  const [status, setStatus] = useState<StudioStatus | null>(null);
  const [voice, setVoice] = useState<EffectiveVoiceInfo | null>(null);
  const [caps, setCaps] = useState<Record<string, unknown> | null>(null);
  const [hub, setHub] = useState<ComputeHubStatus | null>(null);
  const [effCfg, setEffCfg] = useState<EffectiveConfigPayload | null>(null);
  const [diagrams, setDiagrams] = useState<{ name: string; size_kb: number }[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [s, v, c, h, eff, d] = await Promise.all([
        api.status(active || undefined),
        api.voice(active || undefined),
        api.capabilities(active || undefined),
        api.computeHubStatus().catch(() => null),
        api.getEffectiveConfig(active || undefined).catch(() => null),
        api.listDiagrams().catch(() => ({ diagrams: [] })),
      ]);
      setStatus(s);
      setVoice(v);
      setCaps(c);
      setHub(h);
      setEffCfg(eff);
      setDiagrams(d.diagrams ?? []);
    } catch (e) {
      setError(formatApiError(e));
    }
  }, [active]);

  useEffect(() => {
    setStatus(null);
    setVoice(null);
    setCaps(null);
    setEffCfg(null);
    void load();
  }, [load]);

  const runCleanup = async () => {
    setBusy(true);
    try {
      const res = await api.cleanupTemps();
      push(`Removed ${res.removed} temp entries`, "ok");
    } catch (e) {
      push(formatApiError(e), "err");
    } finally {
      setBusy(false);
    }
  };

  const runSyncDiagrams = async () => {
    setBusy(true);
    try {
      await api.syncDiagrams();
      push("Diagrams regenerated", "ok");
      await load();
    } catch (e) {
      push(formatApiError(e), "err");
    } finally {
      setBusy(false);
    }
  };

  const copyChown = (hubDir: string) =>
    copyToClipboard(`sudo chown -R "$USER:$USER" ${hubDir}`, push, "Ownership fix command copied");

  const vc = (caps?.visual_continuity as Record<string, unknown> | undefined) ?? {};
  const warnings = (vc.warnings as string[] | undefined) ?? [];
  const pairings = (vc.pairings as Record<string, string>[] | undefined) ?? [];
  const models = (caps?.openrouter_models as Record<string, unknown> | undefined) ?? {};

  return (
    <section className="stack" aria-labelledby="health-heading">
      <div className="page-header">
        <div className="page-header__copy">
          <h1 id="health-heading">Health &amp; Farmer</h1>
          <p className="muted">
            Per-channel automation timer, Colab Compute Hub failover, voice engine, and maintenance.
          </p>
        </div>
        <button type="button" className="btn" onClick={() => void load()}>
          <RefreshCw size={15} aria-hidden="true" />
          <span>Refresh</span>
        </button>
      </div>

      {error && (
        <p className="badge badge--err" role="alert">
          {error}
        </p>
      )}

      <FarmerTimerPanel />

      <RunPodBatchPanel />

      {hub && (
        <div className="panel">
          <div className="panel__head">
            <div>
              <h2>Colab Compute Hub</h2>
              <p className="muted">
                Zero-tunnel Drive mailbox at <code>{hub.hub_dir}</code> (budget {hub.budget_mode},
                TPU policy {hub.tpu_media_policy}, TTS {hub.tts_engine}).
              </p>
            </div>
            <div className="row-actions">
              {hub.stop_requested && <span className="badge badge--err">STOP Active</span>}
              <span className={`badge ${hub.online ? "badge--ok" : "badge--warn"}`}>
                <span className={`status-dot ${hub.online ? "status-dot--ok" : "status-dot--warn"}`} />
                {hub.online
                  ? `Online (${hub.profile || hub.gpu || "GPU"})`
                  : "Offline (OpenRouter Failover)"}
              </span>
            </div>
          </div>

          {!hub.writable && (
            <div className="stack-xs">
              <p className="badge badge--warn">
                Hub folder is read-only (likely root-owned from Docker).
              </p>
              <div className="code-block">
                <pre>{`sudo chown -R "$USER:$USER" ${hub.hub_dir}`}</pre>
                <button
                  type="button"
                  className="btn btn--sm btn--ghost"
                  onClick={() => void copyChown(hub.hub_dir)}
                  aria-label="Copy chown fix command"
                >
                  <Copy size={14} aria-hidden="true" />
                  <span>Copy</span>
                </button>
              </div>
            </div>
          )}

          <div className="metrics">
            <article className="metric">
              <span className="hint">Routes (Hub ON)</span>
              <strong>
                {[
                  hub.routes?.llm ? "LLM" : null,
                  hub.routes?.image ? "Image" : null,
                  hub.routes?.video ? "Video" : null,
                  hub.routes?.voice ? "Voice" : null,
                  hub.routes?.lipsync ? "Lip-sync" : null,
                ]
                  .filter(Boolean)
                  .join(", ") || "All OpenRouter"}
              </strong>
            </article>
            <article className="metric">
              <span className="hint">Failover</span>
              <strong>{hub.failover_to_openrouter ? "OpenRouter & gTTS" : "Wait / Block"}</strong>
            </article>
            <article className="metric">
              <span className="hint">Pending / Running</span>
              <strong className="tabular">
                {hub.counts.pending} / {hub.counts.running}
              </strong>
            </article>
            <article className="metric">
              <span className="hint">Done / Failed</span>
              <strong className="tabular">
                {hub.counts.done} / {hub.counts.failed}
              </strong>
            </article>
          </div>
          {hub.capabilities && hub.capabilities.length > 0 && (
            <p className="muted">Live capabilities: {hub.capabilities.join(", ")}</p>
          )}
        </div>
      )}

      {status && (
        <div className="metrics">
          <article className="metric">
            <span className="hint">Redis</span>
            <strong>{status.infra.redis_online ? "Online" : "Offline"}</strong>
          </article>
          <article className="metric">
            <span className="hint">OpenRouter</span>
            <strong>{status.readiness?.openrouter_configured ? "Key Present" : "Missing"}</strong>
          </article>
          <article className="metric">
            <span className="hint">YouTube OAuth</span>
            <strong>{status.readiness?.channel_oauth_ready ? "Connected" : "Missing"}</strong>
          </article>
          <article className="metric">
            <span className="hint">Uploads ({active || "Channel"})</span>
            <strong>{status.readiness?.uploads_paused ? "Paused" : "Live"}</strong>
          </article>
          <article className="metric">
            <span className="hint">Image Model</span>
            <strong>{String(models.image ?? "default")}</strong>
          </article>
          <article className="metric">
            <span className="hint">Video Model</span>
            <strong>{String(models.video ?? "default")}</strong>
          </article>
        </div>
      )}

      <EffectiveModelMap data={effCfg} />

      {voice && (
        <div className="panel">
          <h2>Voice Engine</h2>
          <div className="metrics">
            <article className="metric">
              <span className="hint">Selected Main</span>
              <strong>{voice.selected}</strong>
            </article>
            <article className="metric">
              <span className="hint">Active Right Now</span>
              <strong>{voice.effective_voice_provider}</strong>
            </article>
            <article className="metric">
              <span className="hint">Routing Status</span>
              <strong>{voice.reason}</strong>
            </article>
          </div>
        </div>
      )}

      <details className="disclosure">
        <summary>Cinema continuity &amp; pairings</summary>
        <div className="disclosure__body">
          <p className="muted">
            Mode {String(vc.effective_mode ?? "none")}, backend{" "}
            {String(vc.effective_backend ?? "none")}, ComfyUI{" "}
            {vc.comfyui_online ? "online" : "offline"}.
          </p>
          {vc.blocked_reason ? (
            <p className="badge badge--warn">{String(vc.blocked_reason)}</p>
          ) : null}
          {warnings.length > 0 && (
            <ul className="inline-list">
              {warnings.map((w) => (
                <li key={w} className="badge badge--warn">
                  {w}
                </li>
              ))}
            </ul>
          )}
          {pairings.length > 0 && (
            <div className="table-wrapper" role="region" aria-label="Continuity pairings" tabIndex={0}>
              <table className="pair-table">
                <thead>
                  <tr>
                    <th>Component</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {pairings.map((p) => (
                    <tr key={`${p.component}-${p.status}`}>
                      <td>{p.component}</td>
                      <td>{p.status}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </details>

      <div className="panel">
        <h2>Maintenance</h2>
        <p className="muted">
          Clear stale temp media or regenerate the {diagrams.length} architecture SVG diagrams.
        </p>
        <div className="row-actions">
          <button type="button" className="btn" disabled={busy} onClick={() => void runCleanup()}>
            Clean Temp Files
          </button>
          <button
            type="button"
            className="btn"
            disabled={busy}
            onClick={() => void runSyncDiagrams()}
          >
            Regenerate Diagrams
          </button>
        </div>
      </div>
    </section>
  );
}
