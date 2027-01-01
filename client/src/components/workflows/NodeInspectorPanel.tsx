import type { WorkflowCheckpoint, WorkflowNodeState } from "../../api/client";

type Props = {
  node: WorkflowNodeState | null;
  checkpointSource: string;
  stateSummary: Record<string, unknown>;
  checkpoints: WorkflowCheckpoint[];
  waitingGate: string | null;
  gateSource: string | null;
  note: string;
  busy: boolean;
  onNoteChange: (val: string) => void;
  onDecision: (approved: boolean) => void;
};

export function NodeInspectorPanel({
  node,
  checkpointSource,
  stateSummary,
  checkpoints,
  waitingGate,
  gateSource,
  note,
  busy,
  onNoteChange,
  onDecision,
}: Props) {
  const showGateActions = Boolean(
    node && node.status === "waiting_gate" && waitingGate && gateSource,
  );
  const summaryEntries = Object.entries(stateSummary);

  return (
    <aside className="wf-inspector" aria-label="Node and checkpoint inspector">
      <div className="row-between">
        <h2>Inspector</h2>
        <span className="badge mono">{checkpointSource}</span>
      </div>

      {!node ? (
        <p className="muted">Select any stage on the rail to inspect its module, checkpoint data, and events.</p>
      ) : (
        <dl className="wf-kv">
          <div>
            <dt>Stage or agent</dt>
            <dd>{node.title}</dd>
          </div>
          <div>
            <dt>Implementation</dt>
            <dd>{node.module}</dd>
          </div>
          <div>
            <dt>Artifact output</dt>
            <dd>{node.artifact}</dd>
          </div>
          <div>
            <dt>Transition rule</dt>
            <dd>{node.rule}</dd>
          </div>
        </dl>
      )}

      {showGateActions && (
        <div className="panel panel--accent stack-sm">
          <h3>Waiting for {waitingGate} approval</h3>
          <p className="hint">
            Backing store: <span className="mono">{gateSource}</span>
          </p>
          <label className="field">
            <span>Decision note (optional)</span>
            <input
              type="text"
              value={note}
              placeholder="Looks good — proceed"
              onChange={(e) => onNoteChange(e.target.value)}
            />
          </label>
          <div className="row-actions">
            <button
              type="button"
              className="btn btn--primary btn--sm"
              disabled={busy}
              onClick={() => onDecision(true)}
            >
              Approve {waitingGate}
            </button>
            <button
              type="button"
              className="btn btn--sm"
              disabled={busy}
              onClick={() => onDecision(false)}
            >
              Reject
            </button>
          </div>
        </div>
      )}

      {summaryEntries.length > 0 && (
        <div className="stack-xs">
          <h3>Saved checkpoint state</h3>
          <dl className="wf-kv">
            {summaryEntries.slice(0, 12).map(([k, v]) => (
              <div key={k}>
                <dt>{k}</dt>
                <dd>{Array.isArray(v) ? v.join(", ") : String(v)}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}

      {node && (
        <div className="stack-xs">
          <h3>Matched trace events ({node.events.length})</h3>
          {node.events.length === 0 ? (
            <p className="hint">No events emitted for this stage yet.</p>
          ) : (
            <ul className="wf-event-list">
              {node.events.map((ev, idx) => (
                <li key={`${String(ev.seq ?? idx)}-${idx}`} className="wf-event-item">
                  <div className="row-between">
                    <span className="badge mono">{String(ev.event_type ?? "event")}</span>
                    {ev.status != null && <span className="hint mono">{String(ev.status)}</span>}
                  </div>
                  {(ev.chosen_backend != null || ev.provider != null) && (
                    <span className="hint mono">
                      Backend: {String(ev.chosen_backend ?? ev.provider)}
                    </span>
                  )}
                  {ev.phase != null && <span className="hint mono">Phase: {String(ev.phase)}</span>}
                  {typeof ev.estimated_usd === "number" && (
                    <span className="hint mono tabular">Est ${ev.estimated_usd.toFixed(4)}</span>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {checkpoints.length > 0 && (
        <details className="disclosure">
          <summary>Recent checkpoints ({checkpoints.length})</summary>
          <div className="disclosure__body">
            <ul className="wf-event-list">
              {checkpoints.slice(0, 8).map((cp) => (
                <li key={cp.checkpoint_id} className="wf-event-item">
                  <span className="mono hint">{cp.checkpoint_id.slice(0, 16)}</span>
                  <span className="hint">
                    Step {cp.step ?? "?"} {cp.nodes.length ? `(${cp.nodes.join(", ")})` : ""}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        </details>
      )}
    </aside>
  );
}
