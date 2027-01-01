import { AlertTriangle, Check, Clock, Pause, Slash, X } from "lucide-react";
import type { GraphNodeStatus, WorkflowNodeState } from "../../api/client";

type Props = {
  title: string;
  subtitle: string;
  nodes: WorkflowNodeState[];
  selectedId: string | null;
  onSelect: (id: string) => void;
};

function statusLabel(status: GraphNodeStatus): string {
  switch (status) {
    case "running":
      return "Running";
    case "waiting_gate":
      return "Waiting approval";
    case "completed":
      return "Done";
    case "skipped":
      return "Skipped";
    case "blocked":
      return "Blocked by cap";
    case "failed":
      return "Failed";
    default:
      return "Pending";
  }
}

function statusBadgeClass(status: GraphNodeStatus): string {
  switch (status) {
    case "running":
      return "badge--info";
    case "waiting_gate":
      return "badge--warn";
    case "completed":
      return "badge--ok";
    case "blocked":
    case "failed":
      return "badge--err";
    default:
      return "";
  }
}

function renderMarker(status: GraphNodeStatus, idx: number) {
  if (status === "completed") return <Check size={14} aria-hidden="true" />;
  if (status === "waiting_gate") return <Pause size={13} aria-hidden="true" />;
  if (status === "failed" || status === "blocked") return <X size={14} aria-hidden="true" />;
  if (status === "skipped") return <Slash size={12} aria-hidden="true" />;
  if (status === "running") return <Clock size={13} aria-hidden="true" />;
  return <span>{idx + 1}</span>;
}

export function WorkflowGraphRail({ title, subtitle, nodes, selectedId, onSelect }: Props) {
  return (
    <section className="wf-stage-shell" aria-label={title}>
      <div className="stack-xs">
        <h2>{title}</h2>
        <p className="muted">{subtitle}</p>
      </div>

      <ol className="wf-rail">
        {nodes.map((node, idx) => {
          const isSelected = selectedId === node.id;
          const usd = node.events.reduce((acc, ev) => {
            const v = ev.estimated_usd;
            return typeof v === "number" ? acc + v : acc;
          }, 0);
          return (
            <li key={node.id} className="wf-rail__item">
              <span className={`wf-rail__marker wf-rail__marker--${node.status}`} aria-hidden="true">
                {renderMarker(node.status, idx)}
              </span>
              <button
                type="button"
                className={`wf-node-btn wf-node-btn--${node.status} ${isSelected ? "wf-node-btn--selected" : ""}`}
                aria-pressed={isSelected}
                onClick={() => onSelect(node.id)}
              >
                <div className="row-between">
                  <span className="wf-node-title">{node.title}</span>
                  <div className="row-actions">
                    {usd > 0 && <span className="hint mono tabular">${usd.toFixed(4)}</span>}
                    {node.events.length > 0 && (
                      <span className="badge tabular">{node.events.length} ev</span>
                    )}
                    <span className={`badge ${statusBadgeClass(node.status)}`}>
                      {node.status === "blocked" && <AlertTriangle size={12} aria-hidden="true" />}
                      {statusLabel(node.status)}
                    </span>
                  </div>
                </div>
                <span className="wf-node-sub">{node.sub}</span>
                {node.branch && <span className="wf-node-branch">{node.branch}</span>}
              </button>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
