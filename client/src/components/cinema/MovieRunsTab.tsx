import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Activity, CheckCircle2, Circle, GitBranch, Play, Save, Sparkles } from "lucide-react";
import {
  api,
  formatApiError,
  type CostGateSummary,
  type MovieEditNotesPayload,
} from "../../api/client";
import { useChannel } from "../../state/channel";
import { TraceDrawer } from "../TraceDrawer";

export const STAGES = ["Story", "CanonRefs", "Board", "Picture"] as const;
const ALL_GATES = [...STAGES, "Render"] as const;

export type MovieRun = {
  universe_id: string;
  run_id: string;
  channel?: string | null;
  story_mode?: string | null;
  episode_number?: number | null;
  planned_episodes?: number | null;
  release_state?: "draft" | "releasing" | "released" | "completed" | string;
  blocked_reason?: string | null;
  has_final?: boolean;
  screenplay?: boolean;
  approvals?: Record<string, { status?: string }>;
  qc_report?: { status?: string; master?: { status?: string } };
  screenplay_md?: string;
  beat_sheet?: {
    title?: string;
    premise?: string;
    scenes?: Record<string, unknown>[];
    [k: string]: unknown;
  };
  shot_list?: unknown[] | { scenes?: Record<string, unknown>[] };
  render_mode?: string | null;
  profile?: string | null;
  characters?: string[] | null;
  outfits?: Record<string, string> | null;
  spend_summary?: { spent_usd?: number; cap_usd?: number } | null;
  cost_gate?: CostGateSummary | null;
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
  onReleased?: () => Promise<void>;
  onScriptSaved?: () => Promise<void>;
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
  const { active } = useChannel();
  const { runs, selected, busy, traceRunId } = props;
  const shots = extractShots(selected?.shot_list);
  const [editPayload, setEditPayload] = useState<MovieEditNotesPayload | null>(null);
  const [reviewBusy, setReviewBusy] = useState(false);
  const [reviewMsg, setReviewMsg] = useState<string | null>(null);
  const [draftTitle, setDraftTitle] = useState("");
  const [draftPremise, setDraftPremise] = useState("");
  const [draftScreenplay, setDraftScreenplay] = useState("");
  const [draftScenes, setDraftScenes] = useState<Record<string, unknown>[]>([]);
  const [draftBusy, setDraftBusy] = useState(false);
  const [draftMsg, setDraftMsg] = useState<string | null>(null);

  useEffect(() => {
    setReviewMsg(null);
    setDraftMsg(null);
    if (!selected) {
      setEditPayload(null);
      setDraftTitle("");
      setDraftPremise("");
      setDraftScreenplay("");
      setDraftScenes([]);
      return;
    }
    setDraftTitle(String(selected.beat_sheet?.title ?? ""));
    setDraftPremise(String(selected.beat_sheet?.premise ?? ""));
    setDraftScreenplay(String(selected.screenplay_md ?? ""));
    setDraftScenes(
      Array.isArray(selected.beat_sheet?.scenes)
        ? selected.beat_sheet.scenes.map((s) => ({ ...s }))
        : [],
    );
    void api
      .getMovieEditNotes(selected.universe_id, selected.run_id)
      .then((res) => setEditPayload(res))
      .catch(() => setEditPayload(null));
  }, [selected]);

  const isDraftEditable =
    selected !== null &&
    !selected.has_final &&
    !["releasing", "released", "completed"].includes(String(selected.release_state ?? "draft"));

  const saveDraft = async () => {
    if (!selected) return;
    setDraftBusy(true);
    setDraftMsg(null);
    try {
      const res = await api.updateMovieScript(selected.universe_id, selected.run_id, {
        channel: active || undefined,
        title: draftTitle,
        premise: draftPremise,
        scenes: draftScenes,
        screenplay_md: draftScreenplay,
      });
      setDraftMsg(
        `Saved draft edits · continuity ${res.continuity_report.status ?? "ok"} · est $${res.cost_gate.estimated_usd.toFixed(2)}`,
      );
      if (props.onScriptSaved) await props.onScriptSaved();
    } catch (e) {
      setDraftMsg(formatApiError(e));
    } finally {
      setDraftBusy(false);
    }
  };

  const releaseEpisode = async () => {
    if (!selected) return;
    setDraftBusy(true);
    setDraftMsg(null);
    try {
      const res = await api.releaseMovieRun(selected.universe_id, selected.run_id, {
        channel: active || undefined,
        note: props.note || "Released from Cinema Studio",
      });
      setDraftMsg(`Episode released (${res.release_state}) — rendering started.`);
      if (props.onReleased) await props.onReleased();
    } catch (e) {
      setDraftMsg(formatApiError(e));
    } finally {
      setDraftBusy(false);
    }
  };

  const runReview = async () => {
    if (!selected) return;
    setReviewBusy(true);
    setReviewMsg(null);
    try {
      const res = await api.reviewMovie(selected.universe_id, selected.run_id);
      setReviewMsg(`Director Review complete (${res.phase}) · ${res.dirty_shots.length} dirty shot(s)`);
      const next = await api.getMovieEditNotes(selected.universe_id, selected.run_id);
      setEditPayload(next);
    } catch (e) {
      setReviewMsg(formatApiError(e));
    } finally {
      setReviewBusy(false);
    }
  };

  const decideRepair = async (approved: boolean) => {
    if (!selected) return;
    setReviewBusy(true);
    setReviewMsg(null);
    try {
      const res = await api.approveMovieRepair(selected.universe_id, selected.run_id, approved, props.note);
      setReviewMsg(approved ? `Repair approved (${res.phase})` : `Repair rejected (${res.phase})`);
      if (approved && res.dirty_shots.length > 0) {
        const enq = await api.enqueueRunPodMovie({
          universe: selected.universe_id,
          run_id: selected.run_id,
          dirty_only: true,
          channel: active || undefined,
        });
        setReviewMsg(`Repair approved · enqueued ${enq.enqueued} dirty-shot job(s)`);
      }
    } catch (e) {
      setReviewMsg(formatApiError(e));
    } finally {
      setReviewBusy(false);
    }
  };

  const gate = editPayload?.cost_gate ?? selected?.cost_gate ?? null;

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
                    <Link
                      className="btn btn--sm btn--ghost"
                      to={`/workflows?tab=map&run=${encodeURIComponent(row.run_id)}`}
                    >
                      <GitBranch size={14} aria-hidden="true" />
                      <span>Graph</span>
                    </Link>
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

          {isDraftEditable && (
            <div className="panel panel--inset stack-sm">
              <div className="row-between">
                <div>
                  <h3>Script &amp; Scene Review (Draft — $0 GPU)</h3>
                  <p className="hint">
                    Edit the title, premise, scenes, and screenplay before releasing to production compute.
                  </p>
                </div>
                <span className="badge badge--info">{selected.release_state ?? "draft"}</span>
              </div>
              <div className="field-grid">
                <label className="field">
                  Episode title
                  <input
                    value={draftTitle}
                    onChange={(e) => setDraftTitle(e.target.value)}
                  />
                </label>
                <label className="field">
                  Premise
                  <input
                    value={draftPremise}
                    onChange={(e) => setDraftPremise(e.target.value)}
                  />
                </label>
              </div>
              {draftScenes.length > 0 && (
                <details className="disclosure" open>
                  <summary>Scenes ({draftScenes.length})</summary>
                  <div className="disclosure__body stack-sm">
                    {draftScenes.map((sc, idx) => (
                      <div key={idx} className="stack-xs">
                        <strong className="hint">Scene #{idx + 1}</strong>
                        <label className="field">
                          Narration
                          <textarea
                            rows={2}
                            value={String(sc.narration ?? "")}
                            onChange={(e) =>
                              setDraftScenes((prev) =>
                                prev.map((row, i) =>
                                  i === idx ? { ...row, narration: e.target.value } : row,
                                ),
                              )
                            }
                          />
                        </label>
                        <label className="field">
                          Visual prompt
                          <input
                            value={String(sc.visual_prompt ?? "")}
                            onChange={(e) =>
                              setDraftScenes((prev) =>
                                prev.map((row, i) =>
                                  i === idx ? { ...row, visual_prompt: e.target.value } : row,
                                ),
                              )
                            }
                          />
                        </label>
                      </div>
                    ))}
                  </div>
                </details>
              )}
              <label className="field">
                Screenplay markdown
                <textarea
                  rows={6}
                  value={draftScreenplay}
                  onChange={(e) => setDraftScreenplay(e.target.value)}
                />
              </label>
              {draftMsg && <span className="badge badge--info badge--wrap">{draftMsg}</span>}
              <div className="row-actions">
                <button
                  type="button"
                  className="btn"
                  disabled={draftBusy}
                  onClick={() => void saveDraft()}
                >
                  <Save size={14} aria-hidden="true" />
                  <span>{draftBusy ? "Saving…" : "Save Draft Edits"}</span>
                </button>
                <button
                  type="button"
                  className="btn btn--primary"
                  disabled={draftBusy}
                  onClick={() => void releaseEpisode()}
                >
                  <Play size={14} aria-hidden="true" />
                  <span>Release Episode</span>
                </button>
              </div>
            </div>
          )}

          {!isDraftEditable && selected.screenplay_md && (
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

          {gate && (
            <div className="panel panel--inset row-between">
              <div className="row-actions">
                <span className={`badge ${gate.within_cap ? "badge--ok" : "badge--err"} tabular`}>
                  {gate.provider}: ${gate.estimated_usd.toFixed(2)} / ${gate.cap_usd.toFixed(2)} cap
                </span>
                {typeof gate.openrouter_equivalent_usd === "number" &&
                  gate.provider === "runpod" &&
                  gate.openrouter_equivalent_usd > gate.estimated_usd && (
                    <span className="badge badge--info tabular">
                      OpenRouter equiv: ${gate.openrouter_equivalent_usd.toFixed(2)} · saved{" "}
                      {(gate.savings_pct ?? 0).toFixed(0)}%
                    </span>
                  )}
              </div>
              <span className="hint">{gate.within_cap ? "Within provider cap" : gate.reason}</span>
            </div>
          )}

          <div className="panel panel--inset stack-sm">
            <div className="row-between">
              <div>
                <h3>Director Review &amp; Surgical Re-Edit (GPU OFF)</h3>
                <p className="hint">
                  Applies $0 FFmpeg timing/grade fixes automatically and pauses for approval before any GPU repair batch.
                </p>
              </div>
              <button
                type="button"
                className="btn btn--sm"
                disabled={reviewBusy}
                onClick={() => void runReview()}
              >
                <Sparkles size={14} aria-hidden="true" />
                <span>{reviewBusy ? "Reviewing…" : "Run Director Review"}</span>
              </button>
            </div>
            {reviewMsg && <span className="badge badge--info badge--wrap">{reviewMsg}</span>}
            {editPayload?.edit_notes && (
              <div className="stack-xs">
                <div className="row-actions">
                  <span className="badge">Pass {editPayload.edit_notes.pass_index}</span>
                  <span
                    className={`badge ${
                      editPayload.edit_notes.verdict === "pass" ? "badge--ok" : "badge--warn"
                    }`}
                  >
                    {editPayload.edit_notes.verdict}
                  </span>
                  <span className="badge tabular">
                    {editPayload.edit_notes.cpu_notes.length} FFmpeg ($0)
                  </span>
                  <span className="badge tabular">
                    {editPayload.edit_notes.gpu_notes.length} GPU repairs
                  </span>
                </div>
                {editPayload.edit_notes.gpu_notes.length > 0 && (
                  <>
                    <ul className="inline-list muted">
                      {editPayload.edit_notes.gpu_notes.map((n, idx) => (
                        <li key={idx}>
                          Shot #{n.shot_index} · {n.start_sec.toFixed(1)}s–{n.end_sec.toFixed(1)}s (f
                          {n.start_frame}–{n.end_frame}) · <code>{n.action}</code> — {n.rationale}
                        </li>
                      ))}
                    </ul>
                    <div className="row-actions">
                      <button
                        type="button"
                        className="btn btn--sm btn--primary"
                        disabled={reviewBusy}
                        onClick={() => void decideRepair(true)}
                      >
                        Approve Repair Batch
                      </button>
                      <button
                        type="button"
                        className="btn btn--sm btn--danger"
                        disabled={reviewBusy}
                        onClick={() => void decideRepair(false)}
                      >
                        Reject Repair
                      </button>
                    </div>
                  </>
                )}
              </div>
            )}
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
