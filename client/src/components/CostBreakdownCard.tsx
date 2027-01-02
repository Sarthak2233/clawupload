import { useCallback, useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { api, type VerticalCostEstimate } from "../api/client";

type Props = {
  pipeline: "shorts" | "long" | "movie";
  channel?: string;
  numScenes?: number;
  numImages?: number;
  durationSec?: number;
  renderMode?: "hybrid" | "all_video";
  resolution?: string;
  promptChars?: number;
  title?: string;
};

function sourceBadgeClass(source: string): string {
  if (source === "live") return "badge--ok";
  if (source === "colab_hub" || source === "free") return "badge--info";
  return "badge--warn";
}

function sourceLabel(source: string): string {
  if (source === "live") return "live";
  if (source === "colab_hub") return "Colab Hub";
  if (source === "free") return "free";
  if (source === "dynamic_router") return "dynamic";
  return "fallback";
}

function backendBadgeClass(backend: string): string {
  if (backend === "colab_hub") return "badge--ok";
  if (backend === "openrouter") return "badge--info";
  return "";
}

function backendLabel(backend: string): string {
  if (backend === "colab_hub") return "Colab Hub";
  if (backend === "openrouter") return "OpenRouter";
  return "Free CPU";
}

export function CostBreakdownCard({
  pipeline,
  channel,
  numScenes,
  numImages,
  durationSec,
  renderMode,
  resolution,
  promptChars,
  title = "Estimated Run Cost",
}: Props) {
  const [data, setData] = useState<VerticalCostEstimate | null>(null);
  const [loading, setLoading] = useState(false);

  const load = useCallback(
    async (forceRefresh = false) => {
      setLoading(true);
      try {
        const res = await api.pricingEstimate({
          pipeline,
          channel,
          num_scenes: numScenes,
          num_images: numImages,
          duration_sec: durationSec,
          render_mode: renderMode,
          resolution,
          prompt_chars: promptChars,
          refresh: forceRefresh,
        });
        setData(res);
      } catch {
        setData(null);
      } finally {
        setLoading(false);
      }
    },
    [pipeline, channel, numScenes, numImages, durationSec, renderMode, resolution, promptChars],
  );

  useEffect(() => {
    const t = window.setTimeout(() => void load(false), 180);
    return () => window.clearTimeout(t);
  }, [load]);

  if (!data) {
    return (
      <div className="panel panel--inset stack-xs">
        <div className="row-between">
          <strong>{title}</strong>
          <span className="hint">{loading ? "Calculating…" : "Unavailable"}</span>
        </div>
      </div>
    );
  }

  const capPct =
    data.max_movie_cost_usd && data.max_movie_cost_usd > 0
      ? Math.min(100, Math.round((data.total_with_retakes_usd / data.max_movie_cost_usd) * 100))
      : 0;

  return (
    <div className="panel panel--inset stack-sm">
      <div className="row-between">
        <strong>{title}</strong>
        <button
          type="button"
          className="btn btn--sm btn--ghost"
          disabled={loading}
          onClick={() => void load(true)}
          aria-label="Refresh live OpenRouter prices"
        >
          <RefreshCw size={13} aria-hidden="true" />
          <span>{loading ? "Refreshing…" : "Refresh"}</span>
        </button>
      </div>

      <div className="stack-xs">
        {data.items.map((item) => (
          <div key={item.task} className="stack-xs">
            <div className="row-between">
              <span className="muted">
                {item.label}{" "}
                <span className={`badge ${backendBadgeClass(item.backend)}`}>
                  {backendLabel(item.backend)}
                </span>
              </span>
              <strong className="tabular">${item.cost_usd.toFixed(4)}</strong>
            </div>
            <div className="row-between hint tabular">
              <span>
                {item.unit_label} · {item.unit_price_label}
              </span>
              <span className={`badge ${sourceBadgeClass(item.source)}`}>
                {sourceLabel(item.source)}
              </span>
            </div>
          </div>
        ))}
      </div>

      <hr className="divider" />

      <div className="row-between tabular">
        <span className="hint">Est. 1× total (+{data.deposit_fee_pct}% fee)</span>
        <strong>${data.total_1x_usd.toFixed(3)}</strong>
      </div>

      {data.retake_multiplier > 1 && (
        <div className="row-between tabular">
          <span className="hint">With retakes ({data.retake_multiplier}×)</span>
          <strong>${data.total_with_retakes_usd.toFixed(2)}</strong>
        </div>
      )}

      {data.max_movie_cost_usd !== null && (
        <div className="stack-xs">
          <div className="row-between tabular">
            <span className="hint">Hard Spend Cap</span>
            <strong>${data.max_movie_cost_usd.toFixed(2)}</strong>
          </div>
          <progress
            className={`cap-meter ${
              !data.within_cap
                ? "cap-meter--err"
                : capPct >= 75
                  ? "cap-meter--warn"
                  : "cap-meter--ok"
            }`}
            max={100}
            value={capPct}
            aria-label={`Projected spend $${data.total_with_retakes_usd.toFixed(2)} of $${data.max_movie_cost_usd.toFixed(2)} cap`}
          />
          <span className={`badge ${data.within_cap ? "badge--ok" : "badge--err"}`}>
            {data.within_cap ? "Within Cap" : "Exceeds Cap"}
          </span>
        </div>
      )}

      {data.colab_hub_online && data.if_colab_offline_usd > 0 && (
        <p className="hint tabular">
          If Colab goes offline: ~${data.if_colab_offline_usd.toFixed(3)} via OpenRouter failover.
        </p>
      )}

      {data.runpod_batch_estimate && data.runpod_batch_estimate.estimated_usd > 0 && (
        <div className="row-between hint tabular">
          <span>
            RunPod Batch ({data.runpod_batch_estimate.gpu_key}
            {data.runpod_batch_estimate.spot ? " Spot" : ""}): ~
            {data.runpod_batch_estimate.total_minutes.toFixed(0)}m
          </span>
          <span className="badge badge--ok">
            ~${data.runpod_batch_estimate.estimated_usd.toFixed(2)}
            {data.runpod_batch_estimate.savings_pct > 0
              ? ` · save ${data.runpod_batch_estimate.savings_pct.toFixed(0)}%`
              : ""}
          </span>
        </div>
      )}
    </div>
  );
}
