import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  BookOpen,
  CheckCircle2,
  Circle,
  Clapperboard,
  Film,
  RefreshCw,
  Video,
} from "lucide-react";
import {
  api,
  formatApiError,
  type ComputeHubStatus,
  type EffectiveConfigPayload,
  type RunRecord,
  type SchedulerPayload,
  type StudioStatus,
} from "../api/client";
import { EffectiveModelMap } from "../components/EffectiveModelMap";
import { formatRelativeTime, runStatusBadge } from "../components/statusHelpers";
import { TraceDrawer } from "../components/TraceDrawer";
import { useChannel } from "../state/channel";

type SetupState = {
  ready_to_produce: boolean;
  items: { id: string; label: string; ok: boolean; hint: string }[];
};

const STEP_LINKS: Record<string, string> = {
  keys: "/more/secrets",
  channel: "/more/secrets",
  voice: "/more/config",
  music: "/more/config",
  unlock: "/settings",
};

export function StatusScreen() {
  const { active } = useChannel();
  const [status, setStatus] = useState<StudioStatus | null>(null);
  const [setup, setSetup] = useState<SetupState | null>(null);
  const [hub, setHub] = useState<ComputeHubStatus | null>(null);
  const [effCfg, setEffCfg] = useState<EffectiveConfigPayload | null>(null);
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

  const refresh = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const ch = active || undefined;
      const [s, sup, h, eff, r, c, sch, ps, cs] = await Promise.all([
        api.status(ch),
        api.setup(ch).catch(() => null),
        api.computeHubStatus().catch(() => null),
        api.getEffectiveConfig(ch).catch(() => null),
        api.listRuns(ch, signal),
        api.capabilities(ch),
        api.scheduler(ch),
        api.publishCatalogStats(ch, signal).catch(() => null),
        api.cinemaCatalogStats(ch, signal).catch(() => null),
      ]);
      if (signal?.aborted) return;
      setStatus(s);
      setSetup(sup);
      setHub(h);
      setEffCfg(eff);
      setRuns(r.runs.slice(0, 6));
      setCaps(c);
      setSched(sch);
      setPubStats(ps);
      setCinStats(cs);
    } catch (e) {
      if (signal?.aborted) return;
      setError(formatApiError(e));
      setStatus(null);
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, [active]);

  useEffect(() => {
    setStatus(null);
    setRuns([]);
    setPubStats(null);
    setCinStats(null);
    const ctrl = new AbortController();
    void refresh(ctrl.signal);
    return () => ctrl.abort();
  }, [refresh]);

  const vc = (caps?.visual_continuity as Record<string, unknown> | undefined) ?? {};
  const warnings = (vc.warnings as string[] | undefined) ?? [];
  const ready = status?.readiness;
  const incompleteItems = (setup?.items ?? []).filter((it) => !it.ok);

  return (
    <section className="stack" aria-labelledby="home-heading">
      <div className="page-header">
        <div className="page-header__copy">
          <h1 id="home-heading">Studio Dashboard</h1>
          <p className="muted">
            {active
              ? `Ready to produce for ${active}.`
              : "Pick or create a channel to unlock isolated credentials and queues."}
          </p>
        </div>
        <div className="row-actions">
          <Link className="btn btn--ghost" to="/guide">
            <BookOpen size={16} aria-hidden="true" />
            <span>Open Guide</span>
          </Link>
          <button
            type="button"
            className="btn"
            onClick={() => void refresh()}
            disabled={loading}
          >
            <RefreshCw size={15} aria-hidden="true" />
            <span>{loading ? "Refreshing…" : "Refresh"}</span>
          </button>
        </div>
      </div>

      {error && (
        <p className="badge badge--err" role="alert">
          {error}
        </p>
      )}

      {setup && !setup.ready_to_produce && incompleteItems.length > 0 && (
        <details className="disclosure panel--accent" open>
          <summary>
            <span>Finish Setup ({incompleteItems.length} remaining)</span>
            <Link className="btn btn--sm btn--ghost" to="/more/setup">
              Full Checklist
            </Link>
          </summary>
          <div className="disclosure__body">
            <ol className="stepper">
              {setup.items
                .filter((it) => it.id !== "unlock")
                .slice(0, 4)
                .map((it) => (
                  <li key={it.id}>
                    <Link
                      to={STEP_LINKS[it.id] ?? "/more/setup"}
                      className={
                        it.ok
                          ? "stepper__item stepper__item--done"
                          : "stepper__item stepper__item--warn"
                      }
                    >
                      {it.ok ? (
                        <CheckCircle2 size={16} aria-hidden="true" />
                      ) : (
                        <Circle size={16} aria-hidden="true" />
                      )}
                      <span>{it.label}</span>
                    </Link>
                  </li>
                ))}
            </ol>
          </div>
        </details>
      )}

      <div className="card-grid" aria-label="Quick create">
        <Link className="format-card" to="/produce?pipeline=shorts">
          <div className="format-card__top">
            <div className="aspect-frame aspect-frame--9x16 aspect-frame--active">9:16</div>
            <Video size={18} aria-hidden="true" />
          </div>
          <div className="stack-xs">
            <h2>Create Short</h2>
            <p className="muted">Fast vertical clip from queue or custom script.</p>
          </div>
        </Link>

        <Link className="format-card" to="/produce?pipeline=long">
          <div className="format-card__top">
            <div className="aspect-frame aspect-frame--16x9">16:9</div>
            <Film size={18} aria-hidden="true" />
          </div>
          <div className="stack-xs">
            <h2>Create Long Video</h2>
            <p className="muted">Educational explainer paired with the AI topic curator.</p>
          </div>
        </Link>

        <Link className="format-card" to="/cinema?tab=launch">
          <div className="format-card__top">
            <div className="aspect-frame aspect-frame--16x9 aspect-frame--active">24p</div>
            <Clapperboard size={18} aria-hidden="true" />
          </div>
          <div className="stack-xs">
            <h2>Cinema Episode</h2>
            <p className="muted">Canon cast, Casting Room chat, lip-sync &amp; spend cap.</p>
          </div>
        </Link>
      </div>

      {ready && (
        <div className="panel">
          <div className="row-between">
            <h2>Readiness &amp; Compute</h2>
            <Link className="btn btn--sm btn--ghost" to="/more/health">
              <Activity size={15} aria-hidden="true" />
              <span>Health &amp; Farmer</span>
            </Link>
          </div>
          <div className="row-actions">
            <span className={`badge ${ready.openrouter_configured ? "badge--ok" : "badge--warn"}`}>
              <span className={`status-dot ${ready.openrouter_configured ? "status-dot--ok" : "status-dot--warn"}`} />
              OpenRouter {ready.openrouter_configured ? "Ready" : "Missing"}
            </span>
            <span className={`badge ${ready.channel_oauth_ready ? "badge--ok" : "badge--warn"}`}>
              <span className={`status-dot ${ready.channel_oauth_ready ? "status-dot--ok" : "status-dot--warn"}`} />
              YouTube OAuth {ready.channel_oauth_ready ? "Connected" : "Missing"}
            </span>
            <span className={`badge ${ready.uploads_paused ? "badge--warn" : "badge--ok"}`}>
              Uploads {ready.uploads_paused ? "Paused" : "Live"}
            </span>
            {sched && (
              <Link className="badge badge--info" to="/more/health">
                Farmer: {sched.status_label}
              </Link>
            )}
            {hub && (
              <span className={`badge ${hub.online ? "badge--ok" : "badge--info"}`}>
                {hub.online
                  ? `Colab ${hub.profile || hub.gpu || "Online"}`
                  : "Colab Offline (API Failover)"}
              </span>
            )}
          </div>
        </div>
      )}

      {status && (
        <div className="metrics">
          <article className="metric">
            <span className="hint">Voice Engine</span>
            <strong>{status.infra.effective_voice_provider ?? "Unknown"}</strong>
          </article>
          <article className="metric">
            <span className="hint">Redis Queue</span>
            <strong>{status.infra.redis_online ? "Online" : "Offline"}</strong>
          </article>
          <article className="metric">
            <span className="hint">Shorts / Long Made</span>
            <strong className="tabular">
              {status.activity.generated_shorts ?? 0} / {status.activity.generated_long ?? 0}
            </strong>
          </article>
          {pubStats && (
            <article className="metric">
              <span className="hint">Publish Catalog</span>
              <strong className="tabular">
                {pubStats.publish_runs} runs / {pubStats.generations} assets
              </strong>
            </article>
          )}
          {cinStats && (
            <article className="metric">
              <span className="hint">Cinema Catalog</span>
              <strong className="tabular">
                {cinStats.cinema_universes} universes / {cinStats.cinema_runs} runs
              </strong>
            </article>
          )}
        </div>
      )}

      <EffectiveModelMap data={effCfg} compact />

      {warnings.length > 0 && (
        <div className="panel">
          <h2>Pairing Warnings</h2>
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
          <h2>Recent Runs</h2>
          <Link className="btn btn--sm btn--ghost" to="/topics">
            Manage Queues
          </Link>
        </div>
        {runs.length === 0 ? (
          <div className="empty-state">
            <p className="muted">No control-plane runs recorded yet.</p>
            <div className="row-actions">
              <Link className="btn btn--primary btn--sm" to="/produce?pipeline=shorts">
                Create First Short
              </Link>
              <Link className="btn btn--sm" to="/guide">
                Read Setup Guide
              </Link>
            </div>
          </div>
        ) : (
          <ul className="run-list">
            {runs.map((run) => {
              const when = formatRelativeTime(run.created_at);
              return (
                <li key={run.run_id}>
                  <div className="stack-xs">
                    <div className="row-actions">
                      <strong>{run.pipeline}</strong>
                      {run.channel && <span className="badge">{run.channel}</span>}
                      <span className="muted">{run.stage}</span>
                      {when && <span className="hint tabular">{when}</span>}
                    </div>
                    {run.error && <span className="hint">{run.error}</span>}
                  </div>
                  <div className="row-actions">
                    <span className={`badge ${runStatusBadge(run.status)}`}>{run.status}</span>
                    <Link
                      className="btn btn--sm btn--ghost"
                      to={`/workflows?tab=map&run=${encodeURIComponent(run.run_id)}`}
                    >
                      Graph
                    </Link>
                    <button
                      type="button"
                      className="btn btn--sm"
                      onClick={() => setTraceRunId(run.run_id)}
                    >
                      Inspect Trace
                    </button>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      {traceRunId && (
        <TraceDrawer runId={traceRunId} onClose={() => setTraceRunId(null)} />
      )}
    </section>
  );
}
