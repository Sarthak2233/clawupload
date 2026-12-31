import { Activity, CheckCircle2, Circle, Play } from "lucide-react";
import { TraceDrawer } from "../TraceDrawer";

export const STAGES = ["Story", "CanonRefs", "Board", "Picture"] as const;
const ALL_GATES = [...STAGES, "Render"] as const;

export type MovieRun = {
  universe_id: string;
  run_id: string;
  blocked_reason?: string | null;
  has_final?: boolean;
  screenplay?: boolean;
  approvals?: Record<string, { status?: string }>;
  qc_report?: { status?: string; master?: { status?: string } };
  screenplay_md?: string;
  shot_list?: unknown[] | { scenes?: Record<string, unknown>[] };
  render_mode?: string | null;
  profile?: string | null;
  characters?: string[] | null;
  outfits?: Record<string, string> | null;
  spend_summary?: { spent_usd?: number; cap_usd?: number } | null;
  voice_timbre_warning?: boolean;
  lipsync_pending_count?: number;
};

type Props = {
  runs: MovieRun[];
  selected: MovieRun | null;
  note: string;
  busy: boolean;
  traceRunId: string | null;
  canResume: boolean;
  onNoteChange: (val: string) => void;
  onOpenRun: (row: MovieRun) => Promise<void>;
  onApprove: (stage: (typeof STAGES)[number], rejected: boolean) => Promise<void>;
  onResume: () => Promise<void>;
  onOpenTrace: (runId: string | null) => void;
  onJumpToLaunch: () => void;
};

function extractShots(shotList: MovieRun["shot_list"]): Record<string, unknown>[] {
  if (!shotList) return [];
  if (Array.isArray(shotList)) return shotList as Record<string, unknown>[];
  if (typeof shotList === "object" && Array.isArray(shotList.scenes)) {
    const out: Record<string, unknown>[] = [];
    for (const scene of shotList.scenes) {
      const inner = scene.shots;
      if (Array.isArray(inner)) {
        for (const s of inner) {
          out.push(s as Record<string, unknown>);
        }
      } else {
        out.push(scene);
      }
    }
    return out;
  }
  return [];
}

export function MovieRunsTab(props: Props) {
  const { runs, selected, busy, traceRunId } = props;
  const shots = extractShots(selected?.shot_list);

  return (
    <>
      <div className="panel">
        <h2>Movie Runs &amp; Approval Gates</h2>
        {runs.length === 0 ? (
          <div className="empty-state">
            <p className="muted">No cinema runs on disk yet.</p>
            <button
              type="button"
              className="btn btn--primary btn--sm"
              onClick={props.onJumpToLaunch}
            >
              Launch First Episode
            </button>
          </div>
        ) : (
          <div className="stack-sm">
            {runs.map((row) => {
              const isSel = selected?.run_id === row.run_id;
              return (
                <div
                  key={`${row.universe_id}-${row.run_id}`}
                  className={`run-row ${isSel ? "run-row--selected" : ""}`}
                >
                  <button
                    type="button"
                    className="btn btn--sm"
                    onClick={() => void props.onOpenRun(row)}
                  >
                    {row.universe_id} / {row.run_id.slice(0, 8)}
                  </button>
                  <div className="row-actions">
                    {row.render_mode && <span className="badge">{row.render_mode}</span>}
                    {row.spend_summary && typeof row.spend_summary.spent_usd === "number" && (
                      <span className="badge tabular">
                        ${row.spend_summary.spent_usd.toFixed(2)}
                      </span>
                    )}
                    {row.voice_timbre_warning && (
                      <span className="badge badge--warn">timbre warning</span>
                    )}
                    {(row.lipsync_pending_count ?? 0) > 0 && (
                      <span className="badge badge--warn">
                        lipsync_pending ({row.lipsync_pending_count})
                      </span>
                    )}
                    {row.blocked_reason && (
                      <span className="badge badge--err">{row.blocked_reason}</span>
                    )}
                    {row.has_final && <span className="badge badge--ok">final.mp4</span>}
                    <button
                      type="button"
                      className="btn btn--sm btn--ghost"
                      onClick={() => props.onOpenTrace(row.run_id)}
                    >
                      <Activity size={14} aria-hidden="true" />
                      <span>Trace</span>
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {selected && (
        <div className="panel">
          <div className="panel__head">
            <div>
              <h2>
                {selected.universe_id} / {selected.run_id}
              </h2>
              {selected.qc_report && (
                <p className="muted">
                  QC {selected.qc_report.status ?? "unknown"}
                  {selected.qc_report.master
                    ? ` · master ${selected.qc_report.master.status}`
                    : ""}
                  {selected.render_mode ? ` · mode ${selected.render_mode}` : ""}
                </p>
              )}
            </div>
            <button
              type="button"
              className="btn btn--sm"
              onClick={() => props.onOpenTrace(selected.run_id)}
            >
              <Activity size={14} aria-hidden="true" />
              <span>View Trace</span>
            </button>
          </div>

          <ol className="stepper" aria-label="Approval stages">
            {ALL_GATES.map((gate) => {
              const statusStr =
                gate === "Render"
                  ? selected.has_final
                    ? "approved"
                    : "pending"
                  : selected.approvals?.[gate]?.status ?? "pending";
              const cls =
                statusStr === "approved"
                  ? "stepper__item stepper__item--done"
                  : statusStr === "rejected"
                    ? "stepper__item stepper__item--warn"
                    : "stepper__item";
              return (
                <li key={gate} className={cls}>
                  {statusStr === "approved" ? (
                    <CheckCircle2 size={15} aria-hidden="true" />
                  ) : (
                    <Circle size={15} aria-hidden="true" />
                  )}
                  <span>
                    {gate}
                    {statusStr !== "pending" ? ` · ${statusStr}` : ""}
                  </span>
                </li>
              );
            })}
          </ol>

          {selected.blocked_reason && (
            <p className="badge badge--err badge--wrap">{selected.blocked_reason}</p>
          )}
          {selected.voice_timbre_warning && (
            <p className="badge badge--warn badge--wrap">
              Voice timbre warning detected on one or more dialogue shots.
            </p>
          )}
          {(selected.lipsync_pending_count ?? 0) > 0 && (
            <p className="badge badge--warn badge--wrap">
              {selected.lipsync_pending_count} shot(s) awaiting lip-sync completion.
            </p>
          )}

          {selected.screenplay_md && (
            <pre className="screenplay">{selected.screenplay_md}</pre>
          )}

          {shots.length > 0 && (
            <details className="disclosure">
              <summary>Shot list ({shots.length} shots)</summary>
              <div className="disclosure__body">
                <ul className="inline-list muted">
                  {shots.map((rec, idx) => (
                    <li key={idx}>
                      #{idx + 1} · {String(rec.shot_type ?? rec.kind ?? "shot")} ·{" "}
                      {String(rec.duration_sec ?? rec.duration ?? "—")}s{" "}
                      {rec.description || rec.action
                        ? `— ${String(rec.description ?? rec.action)}`
                        : ""}
                    </li>
                  ))}
                </ul>
              </div>
            </details>
          )}

          <label className="field">
            Approval / rejection note
            <input
              value={props.note}
              onChange={(e) => props.onNoteChange(e.target.value)}
              placeholder="Optional note recorded with your decision…"
            />
          </label>

          <div className="stage-gate-grid">
            {STAGES.map((stage) => (
              <div key={stage} className="stage-gate-card">
                <strong>{stage}</strong>
                <div className="row-actions">
                  <button
                    type="button"
                    className="btn btn--sm btn--primary"
                    disabled={busy}
                    onClick={() => void props.onApprove(stage, false)}
                  >
                    Approve
                  </button>
                  <button
                    type="button"
                    className="btn btn--sm btn--danger"
                    disabled={busy}
                    onClick={() => void props.onApprove(stage, true)}
                  >
                    Reject
                  </button>
                </div>
              </div>
            ))}
          </div>

          <div className="row-actions">
            <button
              type="button"
              className="btn btn--primary"
              onClick={() => void props.onResume()}
              disabled={busy || !props.canResume}
            >
              <Play size={15} aria-hidden="true" />
              <span>Resume Render</span>
            </button>
          </div>
        </div>
      )}

      {traceRunId && (
        <TraceDrawer runId={traceRunId} onClose={() => props.onOpenTrace(null)} />
      )}
    </>
  );
}
