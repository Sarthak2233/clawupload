import type { EffectiveRouting } from "../api/client";

type Props = {
  routing: EffectiveRouting;
  presetValue: string;
  routesValue: Record<string, { primary: string; fallback: string }>;
  onPresetChange: (preset: string) => void;
  onRouteChange: (task: string, field: "primary" | "fallback", value: string) => void;
};

const TASK_ORDER = [
  "llm",
  "critic",
  "image",
  "video",
  "voice",
  "lipsync",
  "transcribe",
  "repair",
] as const;

export function ComputeRoutingPanel({
  routing,
  presetValue,
  routesValue,
  onPresetChange,
  onRouteChange,
}: Props) {
  const isCustom = presetValue === "custom";
  const activePresetMeta = routing.presets.find((p) => p.id === presetValue);
  const shownRoutes = isCustom
    ? { ...routing.routes, ...routesValue }
    : (activePresetMeta?.routes ?? routing.routes);

  return (
    <div className="panel panel--inset stack-sm">
      <div className="row-between">
        <div>
          <h3>Task Routing Matrix (Single Source of Truth)</h3>
          <p className="hint">
            Pick one preset below — every pipeline (Shorts, Long, Movie) routes from this table.
          </p>
        </div>
        {routing.env_overridden && (
          <span className="badge badge--brand">ENV override active</span>
        )}
      </div>

      <div className="card-grid">
        {routing.presets.map((p) => {
          const active = presetValue === p.id;
          return (
            <button
              key={p.id}
              type="button"
              className={`btn ${active ? "btn--primary" : ""}`}
              aria-pressed={active}
              onClick={() => onPresetChange(p.id)}
            >
              <span>{p.label}</span>
            </button>
          );
        })}
      </div>

      {activePresetMeta && (
        <p className="muted">{activePresetMeta.summary}</p>
      )}

      <div className="table-wrap">
        <table className="data-table">
          <thead>
            <tr>
              <th>Task</th>
              <th>Primary</th>
              <th>Fallback</th>
            </tr>
          </thead>
          <tbody>
            {TASK_ORDER.map((task) => {
              const meta = routing.task_meta[task];
              const row = shownRoutes[task] ?? { primary: "openrouter", fallback: "none" };
              return (
                <tr key={task}>
                  <td>
                    <strong>{meta?.label ?? task}</strong>
                    {meta?.hint && <div className="hint">{meta.hint}</div>}
                  </td>
                  <td>
                    {isCustom ? (
                      <select
                        aria-label={`${task} primary provider`}
                        value={row.primary}
                        onChange={(e) => onRouteChange(task, "primary", e.target.value)}
                      >
                        {(meta?.options ?? ["openrouter"]).map((opt) => (
                          <option key={opt} value={opt}>
                            {opt}
                          </option>
                        ))}
                      </select>
                    ) : (
                      <span className="badge badge--info">{row.primary}</span>
                    )}
                  </td>
                  <td>
                    {isCustom ? (
                      <select
                        aria-label={`${task} fallback provider`}
                        value={row.fallback}
                        onChange={(e) => onRouteChange(task, "fallback", e.target.value)}
                      >
                        {(meta?.fallback_options ?? ["none"]).map((opt) => (
                          <option key={opt} value={opt}>
                            {opt}
                          </option>
                        ))}
                      </select>
                    ) : (
                      <span className="badge">{row.fallback}</span>
                    )}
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
