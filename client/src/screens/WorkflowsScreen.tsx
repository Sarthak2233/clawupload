import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { RefreshCw } from "lucide-react";
import {
  api,
  ApiError,
  formatApiError,
  type WorkflowGraphPayload,
  type WorkflowRunItem,
} from "../api/client";
import { DiagramsGalleryTab } from "../components/workflows/DiagramsGalleryTab";
import { NodeInspectorPanel } from "../components/workflows/NodeInspectorPanel";
import { WorkflowGraphRail } from "../components/workflows/WorkflowGraphRail";
import { useToast } from "../components/Toast";
import { useChannel } from "../state/channel";
import "../components/workflows/WorkflowsScreen.css";

type TabId = "runs" | "map" | "diagrams";

const TERMINAL_STATUSES = new Set(["completed", "failed", "stalled", "blocked", "waiting_gate"]);

function parseTab(raw: string | null): TabId {
  if (raw === "map") return "map";
  if (raw === "diagrams") return "diagrams";
  return "runs";
}

function statusBadge(status: string): string {
  if (status === "completed") return "badge--ok";
  if (status === "waiting_gate") return "badge--warn";
  if (status === "running") return "badge--info";
  if (status === "failed" || status === "blocked" || status === "stalled") return "badge--err";
  return "";
}

export function WorkflowsScreen() {
  const { active } = useChannel();
  const { push } = useToast();
  const [params, setParams] = useSearchParams();
  const tab = parseTab(params.get("tab"));
  const selectedRunParam = params.get("run") ?? "";

  const [pipeFilter, setPipeFilter] = useState<string>("");
  const [livePoll, setLivePoll] = useState(true);
  const [runs, setRuns] = useState<WorkflowRunItem[]>([]);
  const [graph, setGraph] = useState<WorkflowGraphPayload | null>(null);
  const [threadView, setThreadView] = useState<"crew" | "review">("crew");
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [note, setNote] = useState("");
  const [decisionBusy, setDecisionBusy] = useState(false);
  const [staleError, setStaleError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [announce, setAnnounce] = useState("");
  const lastAnnounceRef = useRef("");
  const backoffRef = useRef(2000);

  const setQuery = useCallback(
    (patch: Record<string, string | null>) => {
      const next = new URLSearchParams(params);
      for (const [k, v] of Object.entries(patch)) {
        if (v === null || v === "") next.delete(k);
        else next.set(k, v);
      }
      setParams(next, { replace: true });
    },
    [params, setParams],
  );

  // Reset stale runs/graph synchronously when switching active channel
  useEffect(() => {
    setRuns([]);
    setGraph(null);
    setSelectedNodeId(null);
    setStaleError(null);
  }, [active]);

  const fetchAll = useCallback(
    async (signal?: AbortSignal) => {
      if (!active) {
        setRuns([]);
        setGraph(null);
        return;
      }
      setLoading(true);
      try {
        const res = await api.listWorkflowRuns(
          {
            channel: active,
            include_unscoped: false,
            pipeline: pipeFilter || undefined,
            limit: 60,
          },
          signal,
        );
        setRuns(res.runs);
        setStaleError(null);
        backoffRef.current = 2000;

        const targetRun =
          selectedRunParam || (tab === "map" ? res.runs[0]?.run_id ?? "" : "");
        if (targetRun) {
          const g = await api.getWorkflowGraph(targetRun, undefined, signal, active);
          setGraph(g);
          setSelectedNodeId((cur) => {
            if (cur && g.nodes.some((n) => n.id === cur)) return cur;
            return g.active_node ?? g.nodes[0]?.id ?? null;
          });
          const key = `${g.run_id}:${g.status}:${g.active_node ?? ""}:${g.waiting_gate ?? ""}`;
          if (key !== lastAnnounceRef.current) {
            lastAnnounceRef.current = key;
            setAnnounce(
              g.waiting_gate
                ? `Run ${g.run_id.slice(0, 8)} is waiting for ${g.waiting_gate} approval.`
                : `Run ${g.run_id.slice(0, 8)} is ${g.status} at ${g.active_node ?? g.phase}.`,
            );
          }
        }
      } catch (e) {
        if (signal?.aborted) return;
        if (e instanceof ApiError && (e.status === 401 || e.status === 403 || e.status === 404)) {
          setLivePoll(false);
        } else {
          backoffRef.current = Math.min(30000, backoffRef.current * 2);
        }
        setStaleError(formatApiError(e));
      } finally {
        if (!signal?.aborted) setLoading(false);
      }
    },
    [active, pipeFilter, selectedRunParam, tab],
  );

  // Chained setTimeout polling with AbortController & visibility awareness
  useEffect(() => {
    const ctrl = new AbortController();
    let timer: number | null = null;
    let disposed = false;

    const tick = async () => {
      if (disposed || document.visibilityState === "hidden") {
        if (!disposed && livePoll) {
          timer = window.setTimeout(() => void tick(), 4000);
        }
        return;
      }
      await fetchAll(ctrl.signal);
      if (disposed || !livePoll) return;
      const shouldStop =
        tab === "diagrams" ||
        (tab === "map" && graph !== null && TERMINAL_STATUSES.has(graph.status));
      if (!shouldStop) {
        timer = window.setTimeout(() => void tick(), backoffRef.current);
      }
    };

    void tick();
    return () => {
      disposed = true;
      ctrl.abort();
      if (timer !== null) window.clearTimeout(timer);
    };
  }, [fetchAll, livePoll, tab, graph?.status]);

  const activeNodes = useMemo(() => {
    if (!graph) return [];
    if (threadView === "review" && graph.review_thread) {
      return graph.review_thread.nodes;
    }
    return graph.nodes;
  }, [graph, threadView]);

  const selectedNode = useMemo(
    () => activeNodes.find((n) => n.id === selectedNodeId) ?? activeNodes[0] ?? null,
    [activeNodes, selectedNodeId],
  );

  const openRunMap = (runId: string) => {
    setThreadView("crew");
    setSelectedNodeId(null);
    setQuery({ tab: "map", run: runId });
  };

  const handleGateDecision = async (approved: boolean) => {
    if (!graph || !graph.universe_id || !graph.waiting_gate) return;
    setDecisionBusy(true);
    try {
      if (graph.gate_source === "repair_interrupt") {
        await api.approveMovieRepair(graph.universe_id, graph.run_id, approved, note);
      } else {
        await api.approveMovie(
          graph.universe_id,
          graph.run_id,
          graph.waiting_gate,
          note,
          !approved,
        );
      }
      push(
        approved
          ? `Approved ${graph.waiting_gate} for ${graph.run_id.slice(0, 8)}.`
          : `Rejected ${graph.waiting_gate}.`,
        "ok",
      );
      setNote("");
      await fetchAll();
    } catch (e) {
      push(formatApiError(e), "err");
    } finally {
      setDecisionBusy(false);
    }
  };

  const filteredRuns = runs;
  const activeChannelLabel = active || "No channel selected";

  return (
    <section className="stack" aria-labelledby="workflows-heading">
      <div className="page-header">
        <div className="page-header__copy">
          <h1 id="workflows-heading">Workflows &amp; LangGraph</h1>
          <p className="muted">
            Inspect active pipeline runs, which LangGraph agent is running, and saved checkpoint gates for{" "}
            <strong>{activeChannelLabel}</strong>.
          </p>
        </div>
        <div className="row-actions">
          <button
            type="button"
            className="btn btn--sm"
            aria-pressed={livePoll}
            onClick={() => setLivePoll((v) => !v)}
          >
            <span
              className={`wf-live-dot ${livePoll ? "wf-live-dot--active" : ""}`}
              aria-hidden="true"
            />
            <span>{livePoll ? "Live polling on" : "Paused"}</span>
          </button>
          <button
            type="button"
            className="btn btn--sm"
            disabled={loading}
            onClick={() => void fetchAll()}
          >
            <RefreshCw size={14} aria-hidden="true" />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      <p className="visually-hidden" aria-live="polite">
        {announce}
      </p>

      {staleError && (
        <p className="badge badge--warn" role="alert">
          Showing last synced data ({staleError}).
        </p>
      )}

      <div role="tablist" aria-label="Workflow views" className="wf-tablist">
        <button
          type="button"
          role="tab"
          id="wf-tab-runs"
          className="wf-tab"
          aria-selected={tab === "runs"}
          onClick={() => setQuery({ tab: "runs" })}
        >
          Runs ({filteredRuns.length})
        </button>
        <button
          type="button"
          role="tab"
          id="wf-tab-map"
          className="wf-tab"
          aria-selected={tab === "map"}
          onClick={() => setQuery({ tab: "map" })}
        >
          Execution Map
        </button>
        <button
          type="button"
          role="tab"
          id="wf-tab-diagrams"
          className="wf-tab"
          aria-selected={tab === "diagrams"}
          onClick={() => setQuery({ tab: "diagrams" })}
        >
          Diagrams (12)
        </button>
      </div>

      <div
        role="tabpanel"
        aria-labelledby="wf-tab-runs"
        hidden={tab !== "runs"}
        tabIndex={tab === "runs" && filteredRuns.length === 0 ? 0 : undefined}
      >
        <div className="wf-panel-inner stack">
          <div className="row-between">
            <div className="row-actions">
              <select
                className="inline-select"
                aria-label="Filter pipeline type"
                value={pipeFilter}
                onChange={(e) => setPipeFilter(e.target.value)}
              >
                <option value="">All pipelines</option>
                <option value="movie">Cinema / Movie</option>
                <option value="shorts">Shorts (9:16)</option>
                <option value="long">Long-Form (16:9)</option>
              </select>
            </div>
          </div>

          {filteredRuns.length === 0 ? (
            <div className="empty-state">
              <p className="muted">No runs recorded for {activeChannelLabel} yet.</p>
              <p className="hint">
                Start a Short, Long video, or Cinema episode to see live stages and LangGraph checkpoints here.
              </p>
            </div>
          ) : (
            <div className="wf-run-rail">
              {filteredRuns.map((row) => (
                <button
                  key={row.run_id}
                  type="button"
                  className={`wf-run-btn wf-run-btn--${row.status}`}
                  aria-current={selectedRunParam === row.run_id ? "true" : undefined}
                  onClick={() => openRunMap(row.run_id)}
                >
                  <div className="row-between">
                    <strong>
                      {row.pipeline} {row.universe_id ? `(${row.universe_id})` : ""}
                    </strong>
                    <span className={`badge ${statusBadge(row.status)}`}>{row.status}</span>
                  </div>
                  <div className="row-actions">
                    <span className="hint mono">{row.run_id.slice(0, 14)}</span>
                    <span className="badge">{row.channel ?? "unscoped"}</span>
                    <span className="hint">{row.phase}</span>
                    {row.summary && row.summary.total_estimated_usd > 0 && (
                      <span className="hint mono tabular">
                        ${row.summary.total_estimated_usd.toFixed(4)}
                      </span>
                    )}
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      <div
        role="tabpanel"
        aria-labelledby="wf-tab-map"
        hidden={tab !== "map"}
        tabIndex={tab === "map" && !graph ? 0 : undefined}
      >
        <div className="wf-panel-inner stack">
          {!graph ? (
            <div className="empty-state">
              <p className="muted">Select a run from the Runs tab to inspect its stage or LangGraph state.</p>
              <button
                type="button"
                className="btn btn--sm"
                onClick={() => setQuery({ tab: "runs" })}
              >
                Browse Runs
              </button>
            </div>
          ) : (
            <>
              <div className="wf-summary-strip">
                <span className="wf-summary-stat">
                  Run <strong>{graph.run_id.slice(0, 12)}</strong>
                </span>
                <span className="wf-summary-stat">
                  Channel <strong>{graph.channel ?? "unscoped"}</strong>
                </span>
                <span className="wf-summary-stat">
                  State <strong>{graph.status}</strong>
                </span>
                <span className="wf-summary-stat">
                  Source <strong>{graph.checkpoint_source}</strong>
                </span>
                <span className="wf-summary-stat">
                  RunPod <strong>{graph.summary.runpod_calls ?? 0}</strong>
                </span>
                <span className="wf-summary-stat">
                  OpenRouter <strong>{graph.summary.openrouter_calls}</strong>
                </span>
                <span className="wf-summary-stat">
                  Colab <strong>{graph.summary.colab_calls}</strong>
                </span>
                <span className="wf-summary-stat">
                  Est <strong>${graph.summary.total_estimated_usd.toFixed(4)}</strong>
                </span>
              </div>

              {graph.pipeline === "movie" && graph.review_thread && (
                <div className="row-actions">
                  <button
                    type="button"
                    className={`btn btn--sm ${threadView === "crew" ? "btn--primary" : ""}`}
                    onClick={() => {
                      setThreadView("crew");
                      setSelectedNodeId(graph.active_node ?? graph.nodes[0]?.id ?? null);
                    }}
                  >
                    CinemaCrewGraph
                  </button>
                  <button
                    type="button"
                    className={`btn btn--sm ${threadView === "review" ? "btn--primary" : ""}`}
                    onClick={() => {
                      setThreadView("review");
                      setSelectedNodeId(
                        graph.review_thread?.active_node ??
                          graph.review_thread?.nodes[0]?.id ??
                          null,
                      );
                    }}
                  >
                    CinemaReviewLoop
                  </button>
                </div>
              )}

              <div className="wf-map-grid">
                <WorkflowGraphRail
                  title={
                    threadView === "review" && graph.review_thread
                      ? `CinemaReviewLoop (${graph.review_thread.thread_id})`
                      : graph.pipeline === "movie"
                        ? `CinemaCrewGraph (${graph.thread_id ?? graph.run_id})`
                        : graph.pipeline === "long"
                          ? "Long-Form Pipeline (16:9)"
                          : "Shorts Pipeline (9:16)"
                  }
                  subtitle={
                    graph.pipeline === "movie"
                      ? "Runs on CPU and APIs while GPU is off ($0/hr). Click any node to inspect its checkpoint and events."
                      : "Deterministic straight-line vertical wrapped by run_worker.py tracing."
                  }
                  nodes={activeNodes}
                  selectedId={selectedNode?.id ?? null}
                  onSelect={setSelectedNodeId}
                />

                <NodeInspectorPanel
                  node={selectedNode}
                  checkpointSource={graph.checkpoint_source}
                  stateSummary={
                    threadView === "review" && graph.review_thread
                      ? graph.review_thread.values
                      : graph.state_summary
                  }
                  checkpoints={
                    threadView === "review" && graph.review_thread
                      ? graph.review_thread.checkpoints
                      : graph.checkpoints
                  }
                  waitingGate={
                    threadView === "review" && graph.review_thread
                      ? graph.review_thread.waiting_gate
                      : graph.waiting_gate
                  }
                  gateSource={
                    threadView === "review" && graph.review_thread
                      ? graph.review_thread.gate_source
                      : graph.gate_source
                  }
                  note={note}
                  busy={decisionBusy}
                  onNoteChange={setNote}
                  onDecision={(approved) => void handleGateDecision(approved)}
                />
              </div>
            </>
          )}
        </div>
      </div>

      <div
        role="tabpanel"
        aria-labelledby="wf-tab-diagrams"
        hidden={tab !== "diagrams"}
      >
        <div className="wf-panel-inner">
          {tab === "diagrams" && <DiagramsGalleryTab />}
        </div>
      </div>
    </section>
  );
}
