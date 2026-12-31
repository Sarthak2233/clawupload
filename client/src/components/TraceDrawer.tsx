import { useEffect, useState } from "react";
import { api, formatApiError, type RunTrace } from "../api/client";

type Props = {
  runId: string;
  onClose: () => void;
};

export function TraceDrawer({ runId, onClose }: Props) {
  const [trace, setTrace] = useState<RunTrace | null>(null);
  const [filter, setFilter] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    api
      .getRunTrace(runId, filter || undefined)
      .then((res) => {
        if (active) setTrace(res);
      })
      .catch((e) => {
        if (active) setError(formatApiError(e));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [runId, filter]);

  return (
    <section className="panel" aria-label={`Decision and model trace for ${runId}`}>
      <div className="panel__head">
        <div>
          <h2>Decision &amp; Model Trace</h2>
          <p className="muted">Run {runId.slice(0, 12)}</p>
        </div>
        <div className="row-actions">
          <select
            aria-label="Filter trace event type"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
          >
            <option value="">All events</option>
            <option value="route_decision">Routing decisions</option>
            <option value="model_io">Model calls</option>
            <option value="spend_gate">Spend checks</option>
            <option value="lipsync">Lip-sync</option>
            <option value="frame_chain">Shot chaining</option>
          </select>
          <button type="button" className="btn btn--sm" onClick={onClose}>
            Close
          </button>
        </div>
      </div>

      {loading && <p className="muted">Loading trace…</p>}
      {error && <p className="badge badge--warn">{error}</p>}

      {trace && (
        <>
          <div className="row-actions">
            <span className="badge badge--info">{trace.summary.event_count} events</span>
            <span className="badge">Colab {trace.summary.colab_calls}</span>
            <span className="badge">OpenRouter {trace.summary.openrouter_calls}</span>
            <span className="badge">Cache {trace.summary.cache_hits}</span>
            <span className="badge">MuseTalk {trace.summary.musetalk_calls}</span>
            <span className="badge">gTTS {trace.summary.gtts_calls}</span>
            <span className="badge badge--ok">
              Est ${trace.summary.total_estimated_usd.toFixed(4)}
            </span>
            {trace.summary.errors > 0 && (
              <span className="badge badge--warn">Errors {trace.summary.errors}</span>
            )}
          </div>

          {trace.events.length === 0 ? (
            <p className="muted">No events match this filter.</p>
          ) : (
            <ul className="run-list">
              {trace.events.map((ev) => (
                <li key={`${ev.seq}-${ev.event_type}`} style={{ alignItems: "flex-start" }}>
                  <div className="stack" style={{ gap: "var(--space-1)", flex: 1 }}>
                    <div className="row-actions">
                      <span className="badge badge--info">#{ev.seq} {ev.event_type}</span>
                      {ev.chosen_backend && (
                        <span className="badge badge--ok">{String(ev.chosen_backend)}</span>
                      )}
                      {ev.reason && <span className="badge">{String(ev.reason)}</span>}
                      {ev.model && <span className="muted">{String(ev.model)}</span>}
                      {typeof ev.latency_ms === "number" && (
                        <span className="hint">{ev.latency_ms} ms</span>
                      )}
                      {typeof ev.estimated_usd === "number" && (
                        <span className="hint">${ev.estimated_usd.toFixed(4)}</span>
                      )}
                      {ev.voice_timbre_warning && (
                        <span className="badge badge--warn">timbre warning</span>
                      )}
                    </div>
                    {(ev.prompt_preview || ev.response_preview) && (
                      <details className="disclosure">
                        <summary>Prompt / response preview</summary>
                        <div className="disclosure__body">
                          {ev.prompt_preview && (
                            <pre className="screenplay">{String(ev.prompt_preview)}</pre>
                          )}
                          {ev.response_preview && (
                            <pre className="screenplay">{String(ev.response_preview)}</pre>
                          )}
                        </div>
                      </details>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </section>
  );
}
