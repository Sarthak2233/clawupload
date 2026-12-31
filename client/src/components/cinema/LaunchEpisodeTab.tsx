import { Clapperboard, Play, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";
import type { MovieCostEstimate } from "../../api/client";
import { Switch } from "../Switch";
import type { UniverseDetail } from "./CastModelsTab";

export type MovieProfile = "movie_16x9" | "movie_9x16" | "movie_pilot_90s";

const PROFILE_BOUNDS: Record<MovieProfile, { min: number; max: number; step: number }> = {
  movie_pilot_90s: { min: 45, max: 90, step: 5 },
  movie_16x9: { min: 180, max: 900, step: 30 },
  movie_9x16: { min: 60, max: 300, step: 15 },
};

type Props = {
  universe: string;
  detail: UniverseDetail | null;
  profile: MovieProfile;
  renderMode: "hybrid" | "all_video";
  duration: number;
  selectedChars: string[];
  outfits: Record<string, string>;
  premise: string;
  plotPrompt: string;
  reviewOnly: boolean;
  estimate: MovieCostEstimate | null;
  visualBackend: string;
  busy: boolean;
  onProfileChange: (next: MovieProfile) => void;
  onRenderModeChange: (next: "hybrid" | "all_video") => void;
  onDurationChange: (sec: number) => void;
  onToggleChar: (charId: string) => void;
  onOutfitChange: (charId: string, outfitId: string) => void;
  onPremiseChange: (val: string) => void;
  onPlotPromptChange: (val: string) => void;
  onReviewOnlyChange: (val: boolean) => void;
  onJumpToCast: () => void;
  onStart: () => Promise<void>;
};

export function LaunchEpisodeTab(props: Props) {
  const {
    universe,
    detail,
    profile,
    renderMode,
    duration,
    selectedChars,
    outfits,
    estimate,
    reviewOnly,
    visualBackend,
    busy,
  } = props;

  const bounds = PROFILE_BOUNDS[profile];
  const clampedDuration = Math.min(bounds.max, Math.max(bounds.min, duration));
  const capPct =
    estimate && estimate.max_movie_cost_usd > 0
      ? Math.min(100, Math.round((estimate.estimated_usd_with_retakes / estimate.max_movie_cost_usd) * 100))
      : 0;
  const overCap = Boolean(estimate && !estimate.within_cap && !reviewOnly);

  return (
    <div className="split-layout">
      <div className="stack">
        <div className="panel">
          <h2>1. Episode Format</h2>
          <div className="card-grid--formats">
            <button
              type="button"
              className={`format-card ${profile === "movie_pilot_90s" ? "format-card--selected" : ""}`}
              aria-pressed={profile === "movie_pilot_90s"}
              onClick={() => props.onProfileChange("movie_pilot_90s")}
            >
              <div className="format-card__top">
                <div
                  className={`aspect-frame aspect-frame--16x9 ${profile === "movie_pilot_90s" ? "aspect-frame--active" : ""}`}
                >
                  90s
                </div>
                <span className="badge badge--brand">Recommended</span>
              </div>
              <div className="stack-xs">
                <h3>90s Pilot Test</h3>
                <p className="muted">Lowest-cost live check for cast, voice, and lip-sync.</p>
              </div>
            </button>

            <button
              type="button"
              className={`format-card ${profile === "movie_16x9" ? "format-card--selected" : ""}`}
              aria-pressed={profile === "movie_16x9"}
              onClick={() => props.onProfileChange("movie_16x9")}
            >
              <div className="format-card__top">
                <div
                  className={`aspect-frame aspect-frame--16x9 ${profile === "movie_16x9" ? "aspect-frame--active" : ""}`}
                >
                  16:9
                </div>
                <Clapperboard size={18} aria-hidden="true" />
              </div>
              <div className="stack-xs">
                <h3>Widescreen Episode</h3>
                <p className="muted">Cinematic horizontal episode (3–15 min).</p>
              </div>
            </button>

            <button
              type="button"
              className={`format-card ${profile === "movie_9x16" ? "format-card--selected" : ""}`}
              aria-pressed={profile === "movie_9x16"}
              onClick={() => props.onProfileChange("movie_9x16")}
            >
              <div className="format-card__top">
                <div
                  className={`aspect-frame aspect-frame--9x16 ${profile === "movie_9x16" ? "aspect-frame--active" : ""}`}
                >
                  9:16
                </div>
                <Sparkles size={18} aria-hidden="true" />
              </div>
              <div className="stack-xs">
                <h3>Vertical Drama</h3>
                <p className="muted">Portrait episodic story (1–5 min).</p>
              </div>
            </button>
          </div>

          <div className="field-grid">
            <label className="field">
              Render mode
              <select
                value={renderMode}
                onChange={(e) => props.onRenderModeChange(e.target.value as "hybrid" | "all_video")}
              >
                <option value="hybrid">Hybrid (shot-list mix, lower cost)</option>
                <option value="all_video">All-Video (I2V every shot)</option>
              </select>
            </label>
            <label className="field">
              <span className="row-between">
                <span>Target duration</span>
                <strong className="tabular">{clampedDuration}s</strong>
              </span>
              <input
                type="range"
                min={bounds.min}
                max={bounds.max}
                step={bounds.step}
                value={clampedDuration}
                onChange={(e) => props.onDurationChange(Number(e.target.value))}
              />
              <span className="hint tabular">
                Profile range: {bounds.min}s–{bounds.max}s
              </span>
            </label>
          </div>
        </div>

        <div className="panel">
          <div className="panel__head">
            <h2>2. Cast &amp; Outfits</h2>
            <button type="button" className="btn btn--sm btn--ghost" onClick={props.onJumpToCast}>
              Manage Models
            </button>
          </div>
          {detail && detail.characters.length > 0 ? (
            <div className="stack-sm">
              <div className="chip-row">
                {detail.characters.map((c) => {
                  const activeChar = selectedChars.includes(c.id);
                  return (
                    <button
                      key={c.id}
                      type="button"
                      aria-pressed={activeChar}
                      className={`chip ${activeChar ? "chip--active" : ""}`}
                      onClick={() => props.onToggleChar(c.id)}
                    >
                      {c.display_name}
                    </button>
                  );
                })}
              </div>
              {selectedChars.length > 0 && (
                <div className="field-grid">
                  {detail.characters
                    .filter((c) => selectedChars.includes(c.id))
                    .map((c) => {
                      const outfitKeys = Object.keys(c.outfits);
                      return (
                        <label key={c.id} className="field">
                          Outfit · {c.display_name}
                          <select
                            value={outfits[c.id] ?? outfitKeys[0] ?? "default"}
                            onChange={(e) => props.onOutfitChange(c.id, e.target.value)}
                          >
                            {outfitKeys.map((oid) => (
                              <option key={oid} value={oid}>
                                {oid}
                              </option>
                            ))}
                          </select>
                        </label>
                      );
                    })}
                </div>
              )}
            </div>
          ) : (
            <p className="muted">
              Add at least one character in Cast &amp; Models before launching.
            </p>
          )}
        </div>

        <div className="panel">
          <h2>3. Story Brief &amp; Gates</h2>
          <label className="field">
            Episode premise
            <textarea
              value={props.premise}
              onChange={(e) => props.onPremiseChange(e.target.value)}
              rows={3}
              placeholder="Describe the episode premise…"
            />
          </label>
          <label className="field">
            Plot mandate / twist inject (optional)
            <textarea
              value={props.plotPrompt}
              onChange={(e) => props.onPlotPromptChange(e.target.value)}
              rows={2}
              placeholder="e.g. Reveal Marcus is working for the syndicate in Act 3…"
            />
          </label>
          <Switch
            label="Review-only planning pass"
            description="Pauses after screenplay and shot plan before rendering paid video."
            checked={reviewOnly}
            onChange={props.onReviewOnlyChange}
          />
        </div>
      </div>

      <aside className="split-layout__aside stack" aria-label="Cost and launch summary">
        <div className="panel panel--accent">
          <h2>Cost &amp; Spend Cap</h2>
          {visualBackend === "placeholder" && !reviewOnly && (
            <div className="panel panel--inset stack-xs">
              <span className="badge badge--warn">Visual Backend: placeholder</span>
              <p className="hint">
                Switch Cinema visual backend to <code>colab_hub</code> or <code>openrouter</code> in{" "}
                <Link to="/more/config">Settings</Link> to render real frames.
              </p>
            </div>
          )}

          {estimate ? (
            <div className="stack-sm">
              <div className="row-between tabular">
                <span className="hint">Estimated (1× pass)</span>
                <strong>${estimate.estimated_usd_1x.toFixed(2)}</strong>
              </div>
              <div className="row-between tabular">
                <span className="hint">With retakes ({estimate.retake_multiplier}×)</span>
                <strong>${estimate.estimated_usd_with_retakes.toFixed(2)}</strong>
              </div>
              <div className="row-between tabular">
                <span className="hint">Hard Spend Cap</span>
                <strong>${estimate.max_movie_cost_usd.toFixed(2)}</strong>
              </div>
              <progress
                className={`cap-meter ${
                  !estimate.within_cap
                    ? "cap-meter--err"
                    : capPct >= 75
                      ? "cap-meter--warn"
                      : "cap-meter--ok"
                }`}
                max={100}
                value={capPct}
                aria-label={`Projected spend $${estimate.estimated_usd_with_retakes.toFixed(2)} of $${estimate.max_movie_cost_usd.toFixed(2)} cap`}
              />
              <div className="row-actions">
                <span className={`badge ${estimate.within_cap ? "badge--ok" : "badge--err"}`}>
                  {estimate.within_cap ? "Within Cap" : "Exceeds Cap"}
                </span>
                <span className="badge badge--info">
                  {estimate.hub_online_lipsync ? "MuseTalk $0" : estimate.lipsync_failover_model}
                </span>
              </div>
            </div>
          ) : (
            <p className="muted">Cost estimate loads automatically.</p>
          )}

          {overCap && (
            <p className="badge badge--err badge--wrap">
              Projected cost exceeds your hard cap. Shorten duration, switch to Hybrid, or raise
              the Max movie spend cap in Settings.
            </p>
          )}

          <div className="panel panel--inset stack-xs">
            <div className="row-between">
              <span className="hint">Universe</span>
              <strong>{universe || "None"}</strong>
            </div>
            <div className="row-between tabular">
              <span className="hint">Cast Selected</span>
              <strong>{selectedChars.length}</strong>
            </div>
            <div className="row-between">
              <span className="hint">Mode</span>
              <span>{reviewOnly ? "Review Only" : renderMode}</span>
            </div>
          </div>

          <button
            type="button"
            className="btn btn--primary btn--full"
            onClick={() => void props.onStart()}
            disabled={busy || !universe || !props.premise.trim() || selectedChars.length === 0 || overCap}
          >
            <Play size={16} aria-hidden="true" />
            <span>{reviewOnly ? "Start Planning" : "Start Movie Run"}</span>
          </button>
        </div>
      </aside>
    </div>
  );
}
