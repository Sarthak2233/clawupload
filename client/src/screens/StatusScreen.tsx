import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  api,
  formatApiError,
  type RunRecord,
  type SchedulerPayload,
  type StudioStatus,
} from "../api/client";
import { TraceDrawer } from "../components/TraceDrawer";
import { useChannel } from "../state/channel";

export function StatusScreen() {
  const { active } = useChannel();
  const [status, setStatus] = useState<StudioStatus | null>(null);
  const [runs, setRuns] = useState<RunRecord[]>([]);
  const [caps, setCaps] = useState<Record<string, unknown> | null>(null);
  const [sched, setSched] = useState<SchedulerPayload | null>(null);
  const [pubStats, setPubStats] = useState<{
    publish_runs: number;
    generations: number;
    blobs: number;
  } | null>(null);
  const [cinStats, setCinStats] = useState<{
    cinema_universes: number;
    cinema_runs: number;
    cinema_generations: number;
  } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [traceRunId, setTraceRunId] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [s, r, c, sch, ps, cs] = await Promise.all([
        api.status(active || undefined),
        api.listRuns(),
        api.capabilities(),
        api.scheduler(active || undefined),
        api.publishCatalogStats().catch(() => null),
        api.cinemaCatalogStats().catch(() => null),
      ]);
      setStatus(s);
      setRuns(r.runs.slice(0, 6));
      setCaps(c);
      setSched(sch);
      setPubStats(ps);
      setCinStats(cs);
    } catch (e) {
      setError(formatApiError(e));
      setStatus(null);
    } finally {
      setLoading(false);
    }
  }, [active]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const vc = (caps?.visual_continuity as Record<string, unknown> | undefined) ?? {};
  const warnings = (vc.warnings as string[] | undefined) ?? [];
  const ready = status?.readiness;

  return (
    <section className="stack" aria-labelledby="home-heading">
      <div className="panel">
        <div className="panel__head">
          <div>
            <h1 id="home-heading">Home</h1>
            <p className="muted">
              {active ? `Studio readiness for ${active}.` : "Create or select a channel in Setup."}
            </p>
          </div>
          <div className="row-actions">
            <Link className="btn btn--primary" to="/produce">
              Produce
            </Link>
            <button
              type="button"
              className="btn"
              onClick={() => void refresh()}
              disabled={loading}
            >
              {loading ? "Refreshing…" : "Refresh"}
            </button>
          </div>
        </div>
        {error && <p className="badge badge--warn">{error}</p>}
        {ready && (
          <div className="row-actions">
            <span className={`badge ${ready.openrouter_configured ? "badge--ok" : "badge--warn"}`}>
              OpenRouter {ready.openrouter_configured ? "ready" : "missing"}
            </span>
            <span className={`badge ${ready.channel_oauth_ready ? "badge--ok" : "badge--warn"}`}>
              YouTube OAuth {ready.channel_oauth_ready ? "ready" : "missing"}
            </span>
            <span className={`badge ${ready.uploads_paused ? "badge--warn" : "badge--ok"}`}>
              Uploads {ready.uploads_paused ? "paused" : "live"}
            </span>
            {sched && (
              <Link className="badge badge--info" to="/more/health">
                Farmer: {sched.status_label}
              </Link>
            )}
          </div>
        )}
      </div>

      {status && (
        <div className="metrics">
          <article className="metric">
            <span className="muted">Voice</span>
            <strong>{status.infra.effective_voice_provider ?? "unknown"}</strong>
          </article>
          <article className="metric">
            <span className="muted">Redis</span>
            <strong>{status.infra.redis_online ? "Online" : "Offline"}</strong>
          </article>
          <article className="metric">
            <span className="muted">Shorts / Long</span>
            <strong>
              {status.activity.generated_shorts ?? 0} / {status.activity.generated_long ?? 0}
            </strong>
          </article>
          {pubStats && (
            <article className="metric">
              <span className="muted">Publish catalog</span>
              <strong>
                {pubStats.publish_runs} runs · {pubStats.generations} assets
              </strong>
            </article>
          )}
          {cinStats && (
            <article className="metric">
              <span className="muted">Cinema catalog</span>
              <strong>
                {cinStats.cinema_universes} uni · {cinStats.cinema_runs} runs
              </strong>
            </article>
          )}
        </div>
      )}

      {warnings.length > 0 && (
        <div className="panel">
          <h2>Pairing warnings</h2>
          <ul className="inline-list">
            {warnings.map((w) => (
              <li key={w} className="badge badge--warn">
                {w}
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="panel">
        <div className="panel__head">
          <h2>Recent runs</h2>
          <Link className="btn btn--sm btn--ghost" to="/topics">
            Audit topics
          </Link>
        </div>
        {runs.length === 0 && <p className="muted">No control-plane runs recorded yet.</p>}
        <ul className="run-list">
          {runs.map((run) => (
            <li key={run.run_id}>
              <span>
                <strong>{run.pipeline}</strong>
                {run.channel ? ` · ${run.channel}` : ""} · {run.stage}
              </span>
              <span className="row-actions">
                <span
                  className={`badge ${run.status === "completed" ? "badge--ok" : run.status === "failed" ? "badge--warn" : "badge--info"}`}
                >
                  {run.status}
                </span>
                <button
                  type="button"
                  className="btn btn--sm btn--ghost"
                  onClick={() => setTraceRunId(run.run_id)}
                >
                  Trace
                </button>
                {run.error ? <span className="badge badge--warn">{run.error}</span> : null}
              </span>
            </li>
          ))}
        </ul>
      </div>

      {traceRunId && (
        <TraceDrawer runId={traceRunId} onClose={() => setTraceRunId(null)} />
      )}
    </section>
  );
}
