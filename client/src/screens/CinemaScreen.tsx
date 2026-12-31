import { useCallback, useEffect, useState } from "react";
import { api, formatApiError, type MovieCostEstimate } from "../api/client";
import { CastingRoomPanel } from "../components/CastingRoomPanel";
import { SegmentedControl } from "../components/SegmentedControl";
import { Switch } from "../components/Switch";
import { TraceDrawer } from "../components/TraceDrawer";
import { useToast } from "../components/Toast";
import { useChannel } from "../state/channel";

const STAGES = ["Story", "CanonRefs", "Board", "Picture"] as const;

type MovieRun = {
  universe_id: string;
  run_id: string;
  blocked_reason?: string | null;
  has_final?: boolean;
  screenplay?: boolean;
  approvals?: Record<string, { status?: string }>;
  qc_report?: { status?: string; master?: { status?: string } };
  screenplay_md?: string;
  shot_list?: unknown[];
  render_mode?: string | null;
  spend_summary?: { spent_usd?: number; cap_usd?: number } | null;
  voice_timbre_warning?: boolean;
  lipsync_pending_count?: number;
};

type UniverseDetail = Awaited<ReturnType<typeof api.getCinemaUniverse>>;

export function CinemaScreen() {
  const { active } = useChannel();
  const { push } = useToast();
  const [tab, setTab] = useState<"universes" | "casting" | "runs">("universes");
  const [plotPrompt, setPlotPrompt] = useState("");
  const [universes, setUniverses] = useState<string[]>([]);
  const [universe, setUniverse] = useState("");
  const [detail, setDetail] = useState<UniverseDetail | null>(null);
  const [premise, setPremise] = useState("");
  const [selectedChars, setSelectedChars] = useState<string[]>([]);
  const [outfits, setOutfits] = useState<Record<string, string>>({});
  const [profile, setProfile] = useState<"movie_16x9" | "movie_9x16" | "movie_pilot_90s">("movie_16x9");
  const [renderMode, setRenderMode] = useState<"hybrid" | "all_video">("hybrid");
  const [duration, setDuration] = useState(120);
  const [reviewOnly, setReviewOnly] = useState(true);
  const [estimate, setEstimate] = useState<MovieCostEstimate | null>(null);
  const [traceRunId, setTraceRunId] = useState<string | null>(null);
  const [runs, setRuns] = useState<MovieRun[]>([]);
  const [selected, setSelected] = useState<MovieRun | null>(null);
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [newId, setNewId] = useState("");
  const [newName, setNewName] = useState("");
  const [newAspect, setNewAspect] = useState("16:9");
  const [newStyle, setNewStyle] = useState("");
  const [seriesId, setSeriesId] = useState("");
  const [seriesName, setSeriesName] = useState("");
  const [seriesDesc, setSeriesDesc] = useState("");
  const [charId, setCharId] = useState("");
  const [charName, setCharName] = useState("");
  const [charTraits, setCharTraits] = useState("");
  const [charVoiceProfile, setCharVoiceProfile] = useState("");
  const [outfitId, setOutfitId] = useState("default");
  const [outfitDesc, setOutfitDesc] = useState("casual look");
  const [locId, setLocId] = useState("");
  const [locName, setLocName] = useState("");
  const [locTraits, setLocTraits] = useState("");
  const [locLighting, setLocLighting] = useState("");

  const loadDetail = useCallback(async (id: string) => {
    if (!id) {
      setDetail(null);
      return;
    }
    const data = await api.getCinemaUniverse(id);
    setDetail(data);
    setProfile(data.default_aspect_ratio === "9:16" ? "movie_9x16" : "movie_16x9");
    if (data.characters.length > 0) {
      const first = data.characters[0];
      setSelectedChars([first.id]);
      const nextOutfits: Record<string, string> = {};
      for (const c of data.characters) {
        nextOutfits[c.id] = Object.keys(c.outfits)[0] ?? "default";
      }
      setOutfits(nextOutfits);
    } else {
      setSelectedChars([]);
      setOutfits({});
    }
  }, []);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [u, r] = await Promise.all([api.listCinemaUniverses(), api.listMovieRuns()]);
      setUniverses(u.universes);
      setUniverse((current) => {
        const next = current && u.universes.includes(current) ? current : u.universes[0] || "";
        if (next) void loadDetail(next);
        else setDetail(null);
        return next;
      });
      setRuns(r.runs as MovieRun[]);
    } catch (e) {
      setError(formatApiError(e));
    }
  }, [loadDetail]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    const estScenes = Math.max(4, Math.min(Math.round(duration / 12), profile === "movie_pilot_90s" ? 16 : 40));
    let cancelled = false;
    api
      .estimateMovie({
        duration: Math.max(15, Number(duration || 90)),
        scene_count: estScenes,
        render_mode: renderMode,
        resolution: "720p",
      })
      .then((res) => {
        if (!cancelled) setEstimate(res);
      })
      .catch(() => {
        if (!cancelled) setEstimate(null);
      });
    return () => {
      cancelled = true;
    };
  }, [duration, profile, renderMode]);

  const toggleChar = (id: string) => {
    setSelectedChars((prev) =>
      prev.includes(id) ? prev.filter((c) => c !== id) : [...prev, id],
    );
  };

  const openRun = async (row: MovieRun) => {
    try {
      const d = (await api.getMovieRun(row.universe_id, row.run_id)) as MovieRun;
      setSelected(d);
    } catch (e) {
      setError(formatApiError(e));
    }
  };

  const createUniverse = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.createCinemaUniverse({
        id: newId.trim(),
        display_name: newName.trim() || newId.trim(),
        default_aspect_ratio: newAspect,
        style_prefix: newStyle.trim(),
      });
      setUniverse(newId.trim());
      setNewId("");
      setNewName("");
      setNewStyle("");
      push("Universe created", "ok");
      await load();
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const addSeries = async () => {
    if (!universe || !seriesId.trim()) return;
    setBusy(true);
    setError(null);
    try {
      await api.createCinemaSeries(universe, {
        id: seriesId.trim(),
        display_name: seriesName.trim() || seriesId.trim(),
        description: seriesDesc.trim(),
      });
      setSeriesId("");
      setSeriesName("");
      setSeriesDesc("");
      push("Series arc added", "ok");
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const addCharacter = async () => {
    if (!universe) return;
    setBusy(true);
    setError(null);
    try {
      await api.createCinemaCharacter(universe, {
        id: charId.trim(),
        display_name: charName.trim() || charId.trim(),
        traits: charTraits.trim(),
        outfit_id: outfitId.trim() || "default",
        outfit_description: outfitDesc.trim() || "casual look",
        voice_profile: charVoiceProfile.trim(),
      });
      setCharId("");
      setCharName("");
      setCharTraits("");
      setCharVoiceProfile("");
      push("Character added", "ok");
      await loadDetail(universe);
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const addLocation = async () => {
    if (!universe || !locId.trim()) return;
    setBusy(true);
    setError(null);
    try {
      await api.createCinemaLocation(universe, {
        id: locId.trim(),
        display_name: locName.trim() || locId.trim(),
        environment_traits: locTraits.trim(),
        lighting_default: locLighting.trim(),
      });
      setLocId("");
      setLocName("");
      setLocTraits("");
      setLocLighting("");
      push("Location added", "ok");
      await loadDetail(universe);
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const makePortrait = async (cid: string) => {
    if (!universe) return;
    setBusy(true);
    setError(null);
    try {
      await api.generateCharacterPortrait(universe, cid);
      push(`Portrait generated for ${cid}`, "ok");
      await loadDetail(universe);
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const makeCanonPack = async (cid: string) => {
    if (!universe) return;
    setBusy(true);
    setError(null);
    try {
      const res = await api.generateCharacterCanonPack(universe, cid);
      push(`Generated ${res.reference_images.length} canon refs for ${cid}`, "ok");
      await loadDetail(universe);
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const makeVoiceSeed = async (cid: string) => {
    if (!universe) return;
    setBusy(true);
    setError(null);
    try {
      await api.generateCharacterVoiceSeed(universe, cid);
      push(`Voice seed locked for ${cid}`, "ok");
      await loadDetail(universe);
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const makeLocationPlate = async (locId: string) => {
    if (!universe) return;
    setBusy(true);
    setError(null);
    try {
      await api.generateLocationPlate(universe, locId);
      push(`Location plate generated for ${locId}`, "ok");
      await loadDetail(universe);
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const start = async () => {
    if (!universe || !premise.trim() || selectedChars.length === 0) return;
    setBusy(true);
    setError(null);
    try {
      const chosenOutfits: Record<string, string> = {};
      for (const cid of selectedChars) {
        chosenOutfits[cid] = outfits[cid] ?? "default";
      }
      await api.startMovie({
        universe,
        premise: premise.trim(),
        channel: active || "GENERAL",
        characters: selectedChars,
        outfits: chosenOutfits,
        profile,
        render_mode: renderMode,
        duration: Math.max(15, Number(duration || 120)),
        review_only: reviewOnly,
        async_run: true,
        plot_prompt: plotPrompt.trim() || undefined,
      });
      push(reviewOnly ? "Planning run started" : "Movie run started", "ok");
      setTab("runs");
      await load();
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const approve = async (stage: (typeof STAGES)[number], rejected = false) => {
    if (!selected) return;
    setBusy(true);
    try {
      await api.approveMovie(selected.universe_id, selected.run_id, stage, note, rejected);
      push(`${rejected ? "Rejected" : "Approved"} ${stage}`, rejected ? "info" : "ok");
      await openRun(selected);
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const resume = async () => {
    if (!selected || selectedChars.length === 0) return;
    setBusy(true);
    try {
      const chosenOutfits: Record<string, string> = {};
      for (const cid of selectedChars) {
        chosenOutfits[cid] = outfits[cid] ?? "default";
      }
      await api.resumeMovie(selected.universe_id, selected.run_id, {
        channel: active || "GENERAL",
        characters: selectedChars,
        outfits: chosenOutfits,
        profile,
      });
      push("Resume triggered", "ok");
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="stack" aria-labelledby="cinema-heading">
      <div className="panel">
        <div className="panel__head">
          <div>
            <h1 id="cinema-heading">Cinema</h1>
            <p className="muted">Universes, characters, canon portraits, and approval gates.</p>
          </div>
          <SegmentedControl
            ariaLabel="Cinema section"
            options={[
              { value: "universes", label: `Universes (${universes.length})` },
              { value: "casting", label: "Casting Room" },
              { value: "runs", label: `Runs (${runs.length})` },
            ]}
            value={tab}
            onChange={setTab}
          />
        </div>
        {error && <p className="badge badge--warn">{error}</p>}
      </div>

      {tab === "universes" && (
        <>
          {universes.length > 0 && (
            <div className="panel">
              <label className="field">
                Active universe
                <select
                  value={universe}
                  onChange={(e) => {
                    const id = e.target.value;
                    setUniverse(id);
                    void loadDetail(id);
                  }}
                >
                  {universes.map((u) => (
                    <option key={u} value={u}>
                      {u}
                    </option>
                  ))}
                </select>
              </label>
              {detail && (
                <p className="muted">
                  {detail.display_name} · {detail.default_aspect_ratio}
                  {detail.style_prefix ? ` · ${detail.style_prefix}` : ""}
                </p>
              )}

              {detail && detail.characters.length > 0 && (
                <div className="stack">
                  <h2>Cast &amp; outfits</h2>
                  <ul className="topic-list">
                    {detail.characters.map((c) => {
                      const checked = selectedChars.includes(c.id);
                      const outfitKeys = Object.keys(c.outfits);
                      return (
                        <li key={c.id}>
                          <label className="row-actions" style={{ cursor: "pointer" }}>
                            <input
                              type="checkbox"
                              checked={checked}
                              onChange={() => toggleChar(c.id)}
                            />
                            <strong>{c.display_name}</strong>
                            <span className="muted">
                              ({c.reference_images.length} ref{c.reference_images.length === 1 ? "" : "s"})
                            </span>
                          </label>
                          <div className="row-actions">
                            <select
                              aria-label={`Outfit for ${c.display_name}`}
                              value={outfits[c.id] ?? outfitKeys[0] ?? "default"}
                              onChange={(e) =>
                                setOutfits((prev) => ({ ...prev, [c.id]: e.target.value }))
                              }
                            >
                              {outfitKeys.map((oid) => (
                                <option key={oid} value={oid}>
                                  {oid}
                                </option>
                              ))}
                            </select>
                            <button
                              type="button"
                              className="btn btn--sm"
                              disabled={busy}
                              onClick={() => void makePortrait(c.id)}
                            >
                              Portrait
                            </button>
                            <button
                              type="button"
                              className="btn btn--sm"
                              disabled={busy}
                              onClick={() => void makeCanonPack(c.id)}
                            >
                              Canon pack
                            </button>
                            <button
                              type="button"
                              className="btn btn--sm"
                              disabled={busy}
                              onClick={() => void makeVoiceSeed(c.id)}
                            >
                              {c.has_voice_seed ? "Voice ready" : "Voice seed"}
                            </button>
                          </div>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              )}

              {detail && detail.locations && detail.locations.length > 0 && (
                <div className="stack">
                  <h2>Locations</h2>
                  <ul className="topic-list">
                    {detail.locations.map((loc) => (
                      <li key={loc.id}>
                        <span>
                          <strong>{loc.display_name}</strong>{" "}
                          <span className="muted">
                            ({loc.reference_images.length} plate{loc.reference_images.length === 1 ? "" : "s"})
                          </span>
                        </span>
                        <button
                          type="button"
                          className="btn btn--sm"
                          disabled={busy}
                          onClick={() => void makeLocationPlate(loc.id)}
                        >
                          Plate
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="field-grid">
                <label className="field">
                  Frame profile
                  <select
                    value={profile}
                    onChange={(e) => {
                      const next = e.target.value as "movie_16x9" | "movie_9x16" | "movie_pilot_90s";
                      setProfile(next);
                      if (next === "movie_pilot_90s") {
                        setDuration(90);
                        setRenderMode("all_video");
                      }
                    }}
                  >
                    <option value="movie_pilot_90s">90s Pilot Test (16:9 720p)</option>
                    <option value="movie_16x9">16:9 widescreen</option>
                    <option value="movie_9x16">9:16 vertical</option>
                  </select>
                </label>
                <label className="field">
                  Render mode
                  <select
                    value={renderMode}
                    onChange={(e) => setRenderMode(e.target.value as "hybrid" | "all_video")}
                  >
                    <option value="hybrid">Hybrid (shot-list mix)</option>
                    <option value="all_video">All-Video (I2V every shot)</option>
                  </select>
                </label>
                <label className="field">
                  Target duration (seconds)
                  <input
                    type="number"
                    min={15}
                    max={900}
                    value={duration}
                    onChange={(e) => setDuration(Number(e.target.value || 120))}
                  />
                </label>
              </div>
              <div className="row-actions">
                <button
                  type="button"
                  className="btn btn--sm"
                  onClick={() => {
                    setProfile("movie_pilot_90s");
                    setDuration(90);
                    setRenderMode("all_video");
                  }}
                >
                  90s Pilot Test preset
                </button>
                {estimate && (
                  <span className={`badge ${estimate.within_cap ? "badge--ok" : "badge--warn"}`}>
                    Est ${estimate.estimated_usd_1x.toFixed(2)} (1×) · $
                    {estimate.estimated_usd_with_retakes.toFixed(2)} ({estimate.retake_multiplier}×) / $
                    {estimate.max_movie_cost_usd.toFixed(2)} cap ·{" "}
                    {estimate.hub_online_lipsync ? "MuseTalk $0" : estimate.lipsync_failover_model}
                  </span>
                )}
              </div>
              {estimate && !estimate.within_cap && !reviewOnly && (
                <p className="badge badge--warn">
                  Projected cost (${estimate.estimated_usd_with_retakes.toFixed(2)}) exceeds cap ($
                  {estimate.max_movie_cost_usd.toFixed(2)}). Lower duration, switch to Hybrid, or raise
                  max_movie_cost_usd in Config.
                </p>
              )}
              <Switch
                label="Review-only planning pass"
                description="Generates screenplay and shot plan without rendering video."
                checked={reviewOnly}
                onChange={setReviewOnly}
              />
              <label className="field">
                Brief
                <textarea
                  value={premise}
                  onChange={(e) => setPremise(e.target.value)}
                  rows={3}
                  placeholder="Describe the story premise…"
                />
              </label>
              <label className="field">
                Plot mandate / twist inject (optional)
                <textarea
                  value={plotPrompt}
                  onChange={(e) => setPlotPrompt(e.target.value)}
                  rows={2}
                  placeholder="e.g. Reveal Marcus is working for the syndicate in Act 3…"
                />
              </label>
              <div className="row-actions">
                <button
                  type="button"
                  className="btn btn--primary"
                  onClick={() => void start()}
                  disabled={
                    busy ||
                    !universe ||
                    !premise.trim() ||
                    selectedChars.length === 0 ||
                    (!reviewOnly && estimate !== null && !estimate.within_cap)
                  }
                >
                  {reviewOnly ? "Start planning" : "Start movie run"}
                </button>
              </div>
            </div>
          )}

          {universes.length > 0 && (
            <details className="disclosure">
              <summary>Add character to {universe}</summary>
              <div className="disclosure__body">
                <div className="field-grid">
                  <label className="field">
                    Character id
                    <input value={charId} onChange={(e) => setCharId(e.target.value)} />
                  </label>
                  <label className="field">
                    Display name
                    <input value={charName} onChange={(e) => setCharName(e.target.value)} />
                  </label>
                  <label className="field">
                    Outfit id
                    <input value={outfitId} onChange={(e) => setOutfitId(e.target.value)} />
                  </label>
                  <label className="field">
                    Outfit description
                    <input value={outfitDesc} onChange={(e) => setOutfitDesc(e.target.value)} />
                  </label>
                </div>
                <label className="field">
                  Immutable traits
                  <input value={charTraits} onChange={(e) => setCharTraits(e.target.value)} />
                </label>
                <label className="field">
                  Voice profile (optional — auto-designs voice seed WAV with Qwen3-TTS)
                  <input
                    value={charVoiceProfile}
                    onChange={(e) => setCharVoiceProfile(e.target.value)}
                    placeholder="e.g. calm 35yo male detective, warm low baritone"
                  />
                </label>
                <div className="row-actions">
                  <button
                    type="button"
                    className="btn"
                    onClick={() => void addCharacter()}
                    disabled={busy || !charId.trim()}
                  >
                    Add character
                  </button>
                </div>
              </div>
            </details>
          )}

          {universes.length > 0 && (
            <details className="disclosure">
              <summary>Add location to {universe}</summary>
              <div className="disclosure__body">
                <div className="field-grid">
                  <label className="field">
                    Location id
                    <input value={locId} onChange={(e) => setLocId(e.target.value)} />
                  </label>
                  <label className="field">
                    Display name
                    <input value={locName} onChange={(e) => setLocName(e.target.value)} />
                  </label>
                </div>
                <label className="field">
                  Environment traits
                  <input
                    value={locTraits}
                    onChange={(e) => setLocTraits(e.target.value)}
                    placeholder="e.g. wet neon alley, fire escapes, brick walls"
                  />
                </label>
                <label className="field">
                  Default lighting
                  <input
                    value={locLighting}
                    onChange={(e) => setLocLighting(e.target.value)}
                    placeholder="e.g. sodium vapor streetlamps, cool rain reflections"
                  />
                </label>
                <div className="row-actions">
                  <button
                    type="button"
                    className="btn"
                    onClick={() => void addLocation()}
                    disabled={busy || !locId.trim()}
                  >
                    Add location
                  </button>
                </div>
              </div>
            </details>
          )}

          {universes.length > 0 && (
            <details className="disclosure">
              <summary>Add series arc to {universe}</summary>
              <div className="disclosure__body">
                <div className="field-grid">
                  <label className="field">
                    Series id
                    <input value={seriesId} onChange={(e) => setSeriesId(e.target.value)} />
                  </label>
                  <label className="field">
                    Display name
                    <input value={seriesName} onChange={(e) => setSeriesName(e.target.value)} />
                  </label>
                </div>
                <label className="field">
                  Tone shift / description
                  <input value={seriesDesc} onChange={(e) => setSeriesDesc(e.target.value)} />
                </label>
                <div className="row-actions">
                  <button
                    type="button"
                    className="btn"
                    onClick={() => void addSeries()}
                    disabled={busy || !seriesId.trim()}
                  >
                    Add series
                  </button>
                </div>
              </div>
            </details>
          )}

          <details className="disclosure" open={universes.length === 0}>
            <summary>Create universe</summary>
            <div className="disclosure__body">
              <div className="field-grid">
                <label className="field">
                  Universe id
                  <input
                    value={newId}
                    onChange={(e) => setNewId(e.target.value)}
                    placeholder="night_city"
                  />
                </label>
                <label className="field">
                  Display name
                  <input value={newName} onChange={(e) => setNewName(e.target.value)} />
                </label>
                <label className="field">
                  Aspect
                  <select value={newAspect} onChange={(e) => setNewAspect(e.target.value)}>
                    <option value="16:9">16:9</option>
                    <option value="9:16">9:16</option>
                  </select>
                </label>
              </div>
              <label className="field">
                Style prefix
                <input value={newStyle} onChange={(e) => setNewStyle(e.target.value)} />
              </label>
              <div className="row-actions">
                <button
                  type="button"
                  className="btn btn--primary"
                  onClick={() => void createUniverse()}
                  disabled={busy || !newId.trim()}
                >
                  Create universe
                </button>
              </div>
            </div>
          </details>
        </>
      )}

      {tab === "casting" && universe && detail && (
        <CastingRoomPanel
          universe={universe}
          autoCastPolicy={detail.auto_cast_policy ?? "confirm_all"}
          characters={detail.characters}
          onRefreshUniverse={() => loadDetail(universe)}
        />
      )}

      {tab === "casting" && !universe && (
        <div className="panel">
          <p className="muted">Create or pick a universe first in the Universes tab.</p>
        </div>
      )}

      {tab === "runs" && (
        <>
          <div className="panel">
            <h2>Movie runs</h2>
            {runs.length === 0 && <p className="muted">No cinema runs on disk yet.</p>}
            <ul className="topic-list">
              {runs.map((row) => (
                <li key={`${row.universe_id}-${row.run_id}`}>
                  <button type="button" className="btn btn--sm" onClick={() => void openRun(row)}>
                    {row.universe_id} / {row.run_id.slice(0, 8)}
                  </button>
                  <span className="row-actions">
                    {row.spend_summary && typeof row.spend_summary.spent_usd === "number" && (
                      <span className="badge">${row.spend_summary.spent_usd.toFixed(2)}</span>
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
                      <span className="badge badge--warn">{row.blocked_reason}</span>
                    )}
                    {row.has_final && <span className="badge badge--ok">final.mp4</span>}
                    <button
                      type="button"
                      className="btn btn--sm btn--ghost"
                      onClick={() => setTraceRunId(row.run_id)}
                    >
                      Trace
                    </button>
                  </span>
                </li>
              ))}
            </ul>
          </div>

          {selected && (
            <div className="panel">
              <h2>
                {selected.universe_id} / {selected.run_id}
              </h2>
              {selected.blocked_reason && (
                <p className="badge badge--warn">{selected.blocked_reason}</p>
              )}
              {selected.qc_report && (
                <p className="muted">
                  QC {selected.qc_report.status ?? "unknown"}
                  {selected.qc_report.master ? ` · master ${selected.qc_report.master.status}` : ""}
                </p>
              )}
              {selected.screenplay_md && (
                <pre className="screenplay">{selected.screenplay_md}</pre>
              )}
              {Array.isArray(selected.shot_list) && selected.shot_list.length > 0 && (
                <details className="disclosure">
                  <summary>Shot list ({selected.shot_list.length} shots)</summary>
                  <div className="disclosure__body">
                    <ul className="inline-list muted">
                      {selected.shot_list.map((shot, idx) => {
                        const rec = shot as Record<string, unknown>;
                        return (
                          <li key={idx}>
                            #{idx + 1} · {String(rec.shot_type ?? rec.kind ?? "shot")} ·{" "}
                            {String(rec.duration_sec ?? rec.duration ?? "—")}s{" "}
                            {rec.description ? `— ${String(rec.description)}` : ""}
                          </li>
                        );
                      })}
                    </ul>
                  </div>
                </details>
              )}
              <label className="field">
                Approval / rejection note
                <input value={note} onChange={(e) => setNote(e.target.value)} />
              </label>
              <div className="row-actions">
                {STAGES.map((stage) => (
                  <span key={stage} className="row-actions">
                    <button
                      type="button"
                      className="btn btn--sm btn--primary"
                      disabled={busy}
                      onClick={() => void approve(stage, false)}
                    >
                      Approve {stage}
                      {selected.approvals?.[stage]?.status
                        ? ` (${selected.approvals[stage].status})`
                        : ""}
                    </button>
                    <button
                      type="button"
                      className="btn btn--sm btn--danger"
                      disabled={busy}
                      onClick={() => void approve(stage, true)}
                    >
                      Reject
                    </button>
                  </span>
                ))}
              </div>
              <div className="row-actions">
                <button
                  type="button"
                  className="btn btn--primary"
                  onClick={() => void resume()}
                  disabled={busy || selectedChars.length === 0}
                >
                  Resume render
                </button>
                <button
                  type="button"
                  className="btn"
                  onClick={() => setTraceRunId(selected.run_id)}
                >
                  View Trace
                </button>
              </div>
            </div>
          )}

          {traceRunId && (
            <TraceDrawer runId={traceRunId} onClose={() => setTraceRunId(null)} />
          )}
        </>
      )}
    </section>
  );
}
