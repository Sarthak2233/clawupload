import { AlertTriangle, Cpu } from "lucide-react";
import { Link } from "react-router-dom";
import type { EffectiveConfigPayload } from "../api/client";

const ROWS: { key: string; label: string }[] = [
  { key: "script_publish", label: "Script LLM (Shorts / Long)" },
  { key: "script_cinema", label: "Script & Casting LLM (Cinema)" },
  { key: "image", label: "Image Generation" },
  { key: "video", label: "Video Clips" },
  { key: "voice", label: "Voice / Narration" },
  { key: "lipsync", label: "Lip-Sync (Cinema)" },
  { key: "cinema_visual_backend", label: "Cinema Visual Backend" },
];

function backendLabel(backend: string): string {
  if (backend === "colab_hub") return "Colab Hub";
  if (backend === "openrouter") return "OpenRouter";
  if (backend === "gtts") return "Free CPU";
  return backend;
}

export function EffectiveModelMap({
  data,
  compact = false,
  onQuickFixBackend,
}: {
  data: EffectiveConfigPayload | null;
  compact?: boolean;
  onQuickFixBackend?: () => void;
}) {
  if (!data) return null;
  const backendVal = String(data.values["cinema.visual_backend"] ?? "placeholder");

  return (
    <div className="panel">
      <div className="panel__head">
        <div>
          <h2 className="row-actions">
            <Cpu size={16} aria-hidden="true" />
            <span>Active Compute &amp; Model Map</span>
          </h2>
          <p className="muted">
            Live resolution order: <code>.env</code> &gt; Channel Profile &gt; Global State &gt;
            YAML Default.
          </p>
        </div>
        <Link className="btn btn--sm btn--ghost" to="/more/config">
          Tune in Settings
        </Link>
      </div>

      {data.warnings.length > 0 && (
        <div className="stack-xs">
          {data.warnings.map((w) => (
            <div key={w} className="panel panel--inset warning-row">
              <span className="warning-row__text muted">
                <AlertTriangle size={15} aria-hidden="true" />
                <span>{w}</span>
              </span>
              {backendVal === "placeholder" && w.includes("placeholder") && onQuickFixBackend && (
                <button
                  type="button"
                  className="btn btn--sm btn--primary"
                  onClick={onQuickFixBackend}
                >
                  Use Colab Hub
                </button>
              )}
            </div>
          ))}
        </div>
      )}

      <div className="table-wrapper" role="region" aria-label="Effective model and backend routing">
        <table className="pair-table responsive-table">
          <thead>
            <tr>
              <th>Task</th>
              <th>Backend</th>
              <th>Effective Model / Engine</th>
              <th>Unit Price</th>
              <th>Source</th>
            </tr>
          </thead>
          <tbody>
            {(compact ? ROWS.slice(0, 5) : ROWS).map(({ key, label }) => {
              const entry = data.model_map[key];
              if (!entry) return null;
              const backendTone =
                entry.backend === "colab_hub"
                  ? "badge--ok"
                  : entry.backend === "placeholder"
                    ? "badge--warn"
                    : entry.backend === "openrouter"
                      ? "badge--info"
                      : "";
              const sourceTone = entry.source === "env" ? "badge--brand" : "";
              const priceTone =
                entry.pricing_source === "live"
                  ? "badge--ok"
                  : entry.pricing_source === "yaml_fallback"
                    ? "badge--warn"
                    : "";
              return (
                <tr key={key}>
                  <th>{label}</th>
                  <td data-label="Backend">
                    <span className={`badge ${backendTone}`}>{backendLabel(entry.backend)}</span>
                  </td>
                  <td data-label="Model / Engine">
                    <code className="mono">{entry.model}</code>
                  </td>
                  <td data-label="Unit Price" className="tabular">
                    {entry.unit_price_label ? (
                      <span className={`badge ${priceTone}`}>{entry.unit_price_label}</span>
                    ) : (
                      <span className="hint">—</span>
                    )}
                  </td>
                  <td data-label="Source">
                    <span className={`badge ${sourceTone}`}>{entry.source}</span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
