import { useCallback, useEffect, useState } from "react";
import { OctagonX, Play, RefreshCw, ShieldCheck } from "lucide-react";
import {
  api,
  formatApiError,
  type RunPodPlan,
  type RunPodSession,
  type RunPodStatus,
} from "../api/client";
import { useChannel } from "../state/channel";
import { Switch } from "./Switch";
import { useToast } from "./Toast";

export function RunPodBatchPanel() {
  const { active } = useChannel();
  const { push } = useToast();
  const [status, setStatus] = useState<RunPodStatus | null>(null);
  const [plan, setPlan] = useState<RunPodPlan | null>(null);
  const [comparisons, setComparisons] = useState<RunPodPlan[]>([]);
  const [history, setHistory] = useState<RunPodSession[]>([]);
  const [gpuKey, setGpuKey] = useState("l40s");
  const [spot, setSpot] = useState(true);
  const [maxUsd, setMaxUsd] = useState("5.00");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [st, pl, hi] = await Promise.all([
        api.runpodStatus(active || undefined),
        api.runpodPlan(active || undefined, gpuKey, spot),
        api.runpodHistory(active || undefined).catch(() => ({ sessions: [] })),
      ]);
      setStatus(st);
      setPlan(pl.plan);
      setComparisons(pl.comparisons ?? []);
      setHistory(hi.sessions ?? []);
      setMaxUsd(String(st.max_session_usd.toFixed(2)));
    } catch (e) {
      setError(formatApiError(e));
    }
  }, [active, gpuKey, spot]);

  useEffect(() => {
    void load();
  }, [load]);

  const launch = async () => {
    setBusy(true);
    setError(null);
    try {
      const res = await api.runpodLaunch({
        channel: active || undefined,
        gpu_key: gpuKey,
        spot,
        max_session_usd: Number(maxUsd || 5.0),
      });
      push(`Launched RunPod pod ${res.session.pod_id} (${res.session.gpu_key})`, "ok");
      await load();
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const stopAll = async () => {
    setBusy(true);
    setError(null);
    try {
      const res = await api.runpodStop(active || undefined);
      push(
        res.terminated.length > 0
          ? `Terminated ${res.terminated.length} pod(s) ($0/hr, $0/mo)`
          : "No active RunPod pods running",
        "ok",
      );
      await load();
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const liveSessions = status?.active_sessions ?? [];
  const capOk = plan ? plan.estimated_usd <= Number(maxUsd || 5.0) : true;

  return (
    <div className="panel stack">
      <div className="panel__head">
        <div>
          <h2>RunPod Ephemeral Batch GPU</h2>
          <p className="muted">
            Manual launch only. Pods run <code>volumeInGb=0</code> (Container Disk = $0/mo idle),
            checkpoint every clip to Cloudflare R2, and self-terminate via REST API v2.
          </p>
        </div>
        <div className="row-actions">
          <button type="button" className="btn btn--sm btn--ghost" onClick={() => void load()}>
            <RefreshCw size={14} aria-hidden="true" />
            <span>Refresh</span>
          </button>
          <button
            type="button"
            className="btn btn--sm btn--danger"
            disabled={busy}
            onClick={() => void stopAll()}
          >
            <OctagonX size={14} aria-hidden="true" />
            <span>STOP NOW</span>
          </button>
        </div>
      </div>

      {error && (
        <p className="badge badge--err badge--wrap" role="alert">
          {error}
        </p>
      )}

      {status && (
        <div className="row-actions">
          <span className={`badge ${status.runpod_present ? "badge--ok" : "badge--warn"}`}>
            RunPod Key: {status.runpod_source}
          </span>
          <span className={`badge ${status.r2_configured ? "badge--ok" : "badge--warn"}`}>
            R2 Transit: {status.r2_source}
            {status.r2_bucket ? ` (${status.r2_bucket})` : ""}
          </span>
          <span className="badge badge--info tabular">
            Pending Queue: {status.pending_count} job(s)
          </span>
          <span className="badge">
            <ShieldCheck size={13} aria-hidden="true" />
            {status.storage_mode === "ephemeral" ? "$0/mo Idle Storage" : "Network Volume"}
          </span>
        </div>
      )}

      {liveSessions.length > 0 && (
        <div className="panel panel--inset stack-xs">
          <strong>Active Pod(s)</strong>
          {liveSessions.map((s) => (
            <div key={s.pod_id} className="row-between tabular">
              <span>
                <code className="mono">{s.pod_id}</code> ({s.gpu_key})
              </span>
              <strong>
                {s.elapsed_minutes ?? 0}m · ${s.estimated_usd.toFixed(4)} / ${s.max_session_usd.toFixed(2)}
              </strong>
            </div>
          ))}
        </div>
      )}

      <div className="field-grid">
        <label className="field">
          GPU Tier
          <select value={gpuKey} onChange={(e) => setGpuKey(e.target.value)}>
            <option value="l40s">L40S (48 GB · Best Balance)</option>
            <option value="h100_80gb">H100 (80 GB · Fastest)</option>
            <option value="rtx_4090">RTX 4090 (24 GB · Draft)</option>
          </select>
        </label>
        <label className="field">
          Hard Session Cap ($)
          <input
            type="number"
            min={0.5}
            max={50}
            step={0.5}
            value={maxUsd}
            onChange={(e) => setMaxUsd(e.target.value)}
          />
        </label>
      </div>

      <Switch
        label="Prefer Spot GPU (40–60% cheaper)"
        description="Per-clip R2 checkpointing preserves completed work if Spot is preempted."
        checked={spot}
        onChange={setSpot}
      />

      {comparisons.length > 0 && (
        <div className="table-wrapper" role="region" aria-label="RunPod GPU cost comparison">
          <table className="pair-table responsive-table">
            <thead>
              <tr>
                <th>GPU</th>
                <th>Rate</th>
                <th>Est. Time</th>
                <th>RunPod Est.</th>
                <th>OpenRouter Equiv.</th>
                <th>Savings</th>
              </tr>
            </thead>
            <tbody>
              {comparisons.map((c) => (
                <tr key={c.gpu_key}>
                  <th>{c.gpu_label}</th>
                  <td className="tabular">${c.hourly_usd.toFixed(2)}/hr</td>
                  <td className="tabular">~{c.total_minutes.toFixed(1)} min</td>
                  <td className="tabular">
                    <strong>${c.estimated_usd.toFixed(2)}</strong>
                  </td>
                  <td className="tabular">${c.equivalent_openrouter_usd.toFixed(2)}</td>
                  <td>
                    <span className="badge badge--ok tabular">{c.savings_pct.toFixed(0)}%</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div className="row-actions">
        <button
          type="button"
          className="btn btn--primary"
          disabled={
            busy ||
            !status?.runpod_present ||
            (status?.pending_count ?? 0) === 0 ||
            !capOk
          }
          onClick={() => void launch()}
        >
          <Play size={15} aria-hidden="true" />
          <span>{busy ? "Working…" : "Launch Batch Pod"}</span>
        </button>
        {!capOk && (
          <span className="badge badge--err">
            Projected ${plan?.estimated_usd.toFixed(2)} exceeds cap ${Number(maxUsd || 5).toFixed(2)}
          </span>
        )}
      </div>

      {history.length > 0 && (
        <details className="disclosure">
          <summary>Recent Pod Spend History ({history.length})</summary>
          <div className="disclosure__body">
            {history.slice(0, 8).map((s) => (
              <div key={s.pod_id} className="row-between tabular hint">
                <span>
                  {s.gpu_key} · {s.status} ({s.end_reason || "running"})
                </span>
                <strong>${s.estimated_usd.toFixed(4)}</strong>
              </div>
            ))}
          </div>
        </details>
      )}
    </div>
  );
}
