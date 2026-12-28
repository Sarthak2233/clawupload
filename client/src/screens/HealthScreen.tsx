import { useCallback, useEffect, useState } from "react";
import { api, formatApiError, type StudioStatus } from "../api/client";
import { FarmerTimerPanel } from "../components/FarmerTimerPanel";
import { useToast } from "../components/Toast";
import { useChannel } from "../state/channel";

export function HealthScreen() {
  const { active } = useChannel();
  const { push } = useToast();
  const [status, setStatus] = useState<StudioStatus | null>(null);
  const [voice, setVoice] = useState<{
    xtts_service_url?: string;
    xtts_online?: boolean;
    effective_voice_provider?: string;
  } | null>(null);
  const [caps, setCaps] = useState<Record<string, unknown> | null>(null);
  const [diagrams, setDiagrams] = useState<{ name: string; size_kb: number }[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [s, v, c, d] = await Promise.all([
        api.status(active || undefined),
        api.voice(),
        api.capabilities(),
        api.listDiagrams().catch(() => ({ diagrams: [] })),
      ]);
      setStatus(s);
      setVoice(v);
      setCaps(c);
      setDiagrams(d.diagrams ?? []);
    } catch (e) {
      setError(formatApiError(e));
    }
  }, [active]);

  useEffect(() => {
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

  const vc = (caps?.visual_continuity as Record<string, unknown> | undefined) ?? {};
  const warnings = (vc.warnings as string[] | undefined) ?? [];
  const pairings = (vc.pairings as Record<string, string>[] | undefined) ?? [];
  const models = (caps?.openrouter_models as Record<string, unknown> | undefined) ?? {};

  return (
    <section className="stack" aria-labelledby="health-heading">
      <div className="panel">
        <div className="panel__head">
          <div>
            <h1 id="health-heading">Health &amp; Farmer</h1>
            <p className="muted">Per-channel timer, integrations, voice, continuity, and maintenance.</p>
          </div>
          <button type="button" className="btn" onClick={() => void load()}>
            Refresh
          </button>
        </div>
        {error && <p className="badge badge--warn">{error}</p>}
      </div>

      <FarmerTimerPanel />

      {status && (
        <div className="metrics">
          <article className="metric">
            <span className="muted">Redis</span>
            <strong>{status.infra.redis_online ? "Online" : "Offline"}</strong>
          </article>
          <article className="metric">
            <span className="muted">OpenRouter</span>
            <strong>{status.readiness?.openrouter_configured ? "Key present" : "Missing"}</strong>
          </article>
          <article className="metric">
            <span className="muted">YouTube OAuth</span>
            <strong>{status.readiness?.channel_oauth_ready ? "Ready" : "Missing"}</strong>
          </article>
          <article className="metric">
            <span className="muted">Uploads ({active || "—"})</span>
            <strong>{status.readiness?.uploads_paused ? "Paused" : "Live"}</strong>
          </article>
          <article className="metric">
            <span className="muted">Image model</span>
            <strong>{String(models.image ?? "default")}</strong>
          </article>
          <article className="metric">
            <span className="muted">Video model</span>
            <strong>{String(models.video ?? "default")}</strong>
          </article>
        </div>
      )}

      {voice && (
        <div className="panel">
          <h2>Voice</h2>
          <div className="metrics">
            <article className="metric">
              <span className="muted">Laptop voice URL</span>
              <strong>{voice.xtts_service_url || "unset"}</strong>
            </article>
            <article className="metric">
              <span className="muted">Laptop XTTS</span>
              <strong>{voice.xtts_online ? "Online" : "Offline"}</strong>
            </article>
            <article className="metric">
              <span className="muted">Effective engine</span>
              <strong>{voice.effective_voice_provider}</strong>
            </article>
          </div>
        </div>
      )}

      <details className="disclosure">
        <summary>Cinema continuity &amp; pairings</summary>
        <div className="disclosure__body">
          <p className="muted">
            Mode {String(vc.effective_mode ?? "—")} · backend {String(vc.effective_backend ?? "—")} ·
            ComfyUI {vc.comfyui_online ? "online" : "offline"}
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
        <p className="muted">Clear stale temp media or regenerate the {diagrams.length} architecture SVGs.</p>
        <div className="row-actions">
          <button
            type="button"
            className="btn"
            disabled={busy}
            onClick={() => void runCleanup()}
          >
            Clean temp files
          </button>
          <button
            type="button"
            className="btn"
            disabled={busy}
            onClick={() => void runSyncDiagrams()}
          >
            Regenerate diagrams
          </button>
        </div>
      </div>
    </section>
  );
}
