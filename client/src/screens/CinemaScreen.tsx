import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api, formatApiError, type MovieCostEstimate } from "../api/client";
import { CastingRoomPanel } from "../components/CastingRoomPanel";
import { CastModelsTab, type UniverseDetail } from "../components/cinema/CastModelsTab";
import { LaunchEpisodeTab, type MovieProfile } from "../components/cinema/LaunchEpisodeTab";
import { MovieRunsTab, STAGES, type MovieRun } from "../components/cinema/MovieRunsTab";
import { SegmentedControl } from "../components/SegmentedControl";
import { useCharacterPreviews } from "../components/statusHelpers";
import { useToast } from "../components/Toast";
import { useChannel } from "../state/channel";

type CinemaTab = "cast" | "room" | "launch" | "runs";
const EMPTY_CHARACTERS: UniverseDetail["characters"] = [];

function parseTab(raw: string | null): CinemaTab {
  if (raw === "room" || raw === "casting") return "room";
  if (raw === "launch") return "launch";
  if (raw === "runs") return "runs";
  return "cast";
}

export function CinemaScreen() {
  const { active } = useChannel();
  const { push } = useToast();
  const [params, setParams] = useSearchParams();
  const tab = parseTab(params.get("tab"));

  const setTab = (next: CinemaTab) => {
    const copy = new URLSearchParams(params);
    copy.set("tab", next);
    setParams(copy, { replace: true });
  };

  const [universes, setUniverses] = useState<string[]>([]);
  const [universe, setUniverse] = useState("");
  const [detail, setDetail] = useState<UniverseDetail | null>(null);
  const [premise, setPremise] = useState("");
  const [plotPrompt, setPlotPrompt] = useState("");
  const [selectedChars, setSelectedChars] = useState<string[]>([]);
  const [outfits, setOutfits] = useState<Record<string, string>>({});
  const [profile, setProfile] = useState<MovieProfile>("movie_16x9");
  const [renderMode, setRenderMode] = useState<"hybrid" | "all_video">("hybrid");
  const [visualBackend, setVisualBackend] = useState("placeholder");
  const [duration, setDuration] = useState(180);
  const [reviewOnly, setReviewOnly] = useState(true);
  const [estimate, setEstimate] = useState<MovieCostEstimate | null>(null);
  const [traceRunId, setTraceRunId] = useState<string | null>(null);
  const [runs, setRuns] = useState<MovieRun[]>([]);
  const [selected, setSelected] = useState<MovieRun | null>(null);
  const [episodes, setEpisodes] = useState<
    Awaited<ReturnType<typeof api.getUniverseEpisodes>>["episodes"]
  >([]);
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const previews = useCharacterPreviews(universe, detail?.characters ?? EMPTY_CHARACTERS);

  const loadDetail = useCallback(
    async (id: string, signal?: AbortSignal) => {
      if (!id || !active) {
        setDetail(null);
        setEpisodes([]);
        return;
      }
      const [data, epRes] = await Promise.all([
        api.getCinemaUniverse(id, active, signal),
        api.getUniverseEpisodes(id, active, signal).catch(() => ({ episodes: [] })),
      ]);
      if (signal?.aborted) return;
      setDetail(data);
      setEpisodes(epRes.episodes ?? []);
      setProfile(data.default_aspect_ratio === "9:16" ? "movie_9x16" : "movie_16x9");
      setDuration(data.default_aspect_ratio === "9:16" ? 120 : 180);
      if (data.characters.length > 0) {
        setSelectedChars((prev) => {
          const valid = prev.filter((cid) => data.characters.some((c) => c.id === cid));
          return valid.length > 0 ? valid : [data.characters[0].id];
        });
        const nextOutfits: Record<string, string> = {};
        for (const c of data.characters) {
          nextOutfits[c.id] = Object.keys(c.outfits)[0] ?? "default";
        }
        setOutfits(nextOutfits);
      } else {
        setSelectedChars([]);
        setOutfits({});
      }
    },
    [active],
  );

  const load = useCallback(
    async (signal?: AbortSignal) => {
      if (!active) {
        setUniverses([]);
        setUniverse("");
        setDetail(null);
        setEpisodes([]);
        setRuns([]);
        setSelected(null);
        return;
      }
      setError(null);
      try {
        const [u, r, eff] = await Promise.all([
          api.listCinemaUniverses(active, signal),
          api.listMovieRuns(active, signal),
          api.getEffectiveConfig(active).catch(() => null),
        ]);
        if (signal?.aborted) return;
        if (eff?.values["cinema.render_mode"] === "all_video" || eff?.values["cinema.render_mode"] === "hybrid") {
          setRenderMode(eff.values["cinema.render_mode"]);
        }
        if (eff?.values["cinema.visual_backend"]) {
          setVisualBackend(String(eff.values["cinema.visual_backend"]));
        }
        if (typeof eff?.values["cinema.require_script_approval"] === "boolean") {
          setReviewOnly(eff.values["cinema.require_script_approval"]);
        }
        setUniverses(u.universes);
        setUniverse((current) => {
          const next = current && u.universes.includes(current) ? current : u.universes[0] || "";
          if (next) void loadDetail(next, signal);
          else {
            setDetail(null);
            setEpisodes([]);
          }
          return next;
        });
        setRuns(r.runs as MovieRun[]);
      } catch (e) {
        if (!signal?.aborted) setError(formatApiError(e));
      }
    },
    [active, loadDetail],
  );

  useEffect(() => {
    setUniverses([]);
    setUniverse("");
    setDetail(null);
    setEpisodes([]);
    setRuns([]);
    setSelected(null);
    const ctrl = new AbortController();
    void load(ctrl.signal);
    return () => ctrl.abort();
  }, [load]);

  useEffect(() => {
    const estScenes = Math.max(
      4,
      Math.min(Math.round(duration / 12), profile === "movie_pilot_90s" ? 16 : 40),
    );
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

  const handleProfileChange = (next: MovieProfile) => {
    setProfile(next);
    if (next === "movie_pilot_90s") setDuration(90);
    else if (next === "movie_9x16") setDuration(120);
    else setDuration(180);
  };

  const withBusy = async (fn: () => Promise<void>) => {
    setBusy(true);
    setError(null);
    try {
      await fn();
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const approveModel = (cid: string, approved: boolean) =>
    withBusy(async () => {
      await api.approveCharacterModel(
        universe,
        cid,
        approved,
        approved ? "Approved in Cinema Studio" : "Rejected; regenerate portrait",
      );
      push(`${cid} model ${approved ? "approved" : "rejected"}`, approved ? "ok" : "info");
      await loadDetail(universe);
    });

  const togglePin = (cid: string, currentPinned: boolean) =>
    withBusy(async () => {
      await api.updateCharacterLifecycle(universe, cid, { pinned: !currentPinned });
      await loadDetail(universe);
    });

  const openRun = async (row: MovieRun) => {
    try {
      setSelected((await api.getMovieRun(row.universe_id, row.run_id, active || undefined)) as MovieRun);
    } catch (e) {
      setError(formatApiError(e));
    }
  };

  const resume = async () => {
    if (!selected) return;
    const chars = selected.characters?.length ? selected.characters : selectedChars;
    if (!chars.length) return;
    const chosenOutfits: Record<string, string> = {};
    for (const cid of chars) {
      chosenOutfits[cid] = selected.outfits?.[cid] ?? outfits[cid] ?? "default";
    }
    await withBusy(async () => {
      await api.resumeMovie(selected.universe_id, selected.run_id, {
        channel: active || "GENERAL",
        characters: chars,
        outfits: chosenOutfits,
        profile: selected.profile || profile,
      });
      push("Resume triggered", "ok");
    });
  };

  const canResume = Boolean(selected?.characters?.length || selectedChars.length);

  return (
    <section className="stack" aria-labelledby="cinema-heading">
      <div className="page-header">
        <div className="page-header__copy">
          <h1 id="cinema-heading">Cinema Studio</h1>
          <p className="muted">
            Episodic universes, canon model approvals, Casting Room chat, and spend-capped episodes.
          </p>
        </div>
        <SegmentedControl
          ariaLabel="Cinema Studio section"
          options={[
            { value: "cast", label: "Cast & Models" },
            { value: "room", label: "Casting Room" },
            { value: "launch", label: "Launch Episode" },
            { value: "runs", label: `Runs (${runs.length})` },
          ]}
          value={tab}
          onChange={setTab}
        />
      </div>

      {universes.length > 0 && (
        <div className="panel">
          <div className="row-between">
            <label className="field min-w-select">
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
              <div className="row-actions">
                <span className="badge">{detail.default_aspect_ratio}</span>
                <span className="badge badge--info">
                  {detail.story_mode === "standalone"
                    ? "Standalone Film"
                    : detail.story_mode === "limited_series"
                      ? `Part ${Math.min(
                          (detail.episode_count ?? 0) + (detail.universe_status === "completed" ? 0 : 1),
                          detail.planned_episodes ?? 2,
                        )} of ${detail.planned_episodes ?? 2}`
                      : "Episodic"}
                </span>
                {detail.universe_status === "completed" && (
                  <>
                    <span className="badge badge--ok">Completed</span>
                    <button
                      type="button"
                      className="btn btn--sm"
                      disabled={busy}
                      onClick={() =>
                        withBusy(async () => {
                          await api.extendUniverse(universe, 1, active || undefined);
                          push("Extended universe by +1 episode", "ok");
                          await loadDetail(universe);
                        })
                      }
                    >
                      Extend +1 Episode
                    </button>
                  </>
                )}
                <span className="badge badge--info tabular">{detail.characters.length} cast</span>
                <span className="badge tabular">
                  {detail.locations?.length ?? 0} location(s)
                </span>
                {detail.style_prefix && <span className="hint">{detail.style_prefix}</span>}
              </div>
            )}
          </div>
          {episodes.length > 0 && (
            <details className="disclosure">
              <summary>Episode sequel timeline ({episodes.length})</summary>
              <div className="disclosure__body">
                <ol className="stack-xs">
                  {episodes.map((ep) => (
                    <li key={ep.run_id} className="muted">
                      <strong>
                        Ep {ep.episode_number}: {ep.title}
                      </strong>
                      {ep.summary ? ` — ${ep.summary}` : ""}
                      {ep.cliffhanger ? ` (Cliffhanger: ${ep.cliffhanger})` : ""}
                    </li>
                  ))}
                </ol>
              </div>
            </details>
          )}
          {error && (
            <p className="badge badge--err badge--wrap" role="alert">
              {error}
            </p>
          )}
        </div>
      )}

      {universes.length === 0 && error && (
        <p className="badge badge--err badge--wrap" role="alert">
          {error}
        </p>
      )}

      {tab === "cast" && (
        <CastModelsTab
          universes={universes}
          universe={universe}
          detail={detail}
          previews={previews}
          outfits={outfits}
          busy={busy}
          onOutfitChange={(cid, oid) => setOutfits((prev) => ({ ...prev, [cid]: oid }))}
          onJumpToRoom={() => setTab("room")}
          onApproveModel={approveModel}
          onTogglePin={togglePin}
          onMakePortrait={(cid) =>
            withBusy(async () => {
              await api.generateCharacterPortrait(universe, cid);
              push(`Portrait generated for ${cid}`, "ok");
              await loadDetail(universe);
            })
          }
          onMakeCanonPack={(cid) =>
            withBusy(async () => {
              const res = await api.generateCharacterCanonPack(universe, cid);
              push(`Generated ${res.reference_images.length} canon refs for ${cid}`, "ok");
              await loadDetail(universe);
            })
          }
          onMakeVoiceSeed={(cid) =>
            withBusy(async () => {
              await api.generateCharacterVoiceSeed(universe, cid);
              push(`Voice seed locked for ${cid}`, "ok");
              await loadDetail(universe);
            })
          }
          onMakeLocationPlate={(locId) =>
            withBusy(async () => {
              await api.generateLocationPlate(universe, locId);
              push(`Location plate generated for ${locId}`, "ok");
              await loadDetail(universe);
            })
          }
          onCreateUniverse={(payload) =>
            withBusy(async () => {
              await api.createCinemaUniverse({
                ...payload,
                owner_channel: active || undefined,
              });
              setUniverse(payload.id);
              push("Universe created", "ok");
              await load();
            })
          }
          onAddCharacter={(payload) =>
            withBusy(async () => {
              await api.createCinemaCharacter(universe, {
                ...payload,
                channel: active || undefined,
              });
              push("Character added", "ok");
              await loadDetail(universe);
            })
          }
          onAddLocation={(payload) =>
            withBusy(async () => {
              await api.createCinemaLocation(universe, payload);
              push("Location added", "ok");
              await loadDetail(universe);
            })
          }
          onAddSeries={(payload) =>
            withBusy(async () => {
              await api.createCinemaSeries(universe, payload);
              push("Series arc added", "ok");
              await loadDetail(universe);
            })
          }
        />
      )}

      {tab === "room" && universe && detail && (
        <CastingRoomPanel
          universe={universe}
          autoCastPolicy={detail.auto_cast_policy ?? "confirm_all"}
          characters={detail.characters}
          previews={previews}
          onRefreshUniverse={() => loadDetail(universe)}
          onApproveModel={approveModel}
          onTogglePin={togglePin}
          onJumpToCast={() => setTab("cast")}
        />
      )}

      {tab === "room" && !universe && (
        <div className="empty-state">
          <p className="muted">Create or select a universe first in Cast &amp; Models.</p>
          <button type="button" className="btn btn--primary btn--sm" onClick={() => setTab("cast")}>
            Go to Cast &amp; Models
          </button>
        </div>
      )}

      {tab === "launch" && (
        <LaunchEpisodeTab
          universe={universe}
          detail={detail}
          profile={profile}
          renderMode={renderMode}
          duration={duration}
          selectedChars={selectedChars}
          outfits={outfits}
          premise={premise}
          plotPrompt={plotPrompt}
          reviewOnly={reviewOnly}
          estimate={estimate}
          visualBackend={visualBackend}
          busy={busy}
          onProfileChange={handleProfileChange}
          onRenderModeChange={setRenderMode}
          onDurationChange={setDuration}
          onToggleChar={(id) =>
            setSelectedChars((prev) =>
              prev.includes(id) ? prev.filter((c) => c !== id) : [...prev, id],
            )
          }
          onOutfitChange={(cid, oid) => setOutfits((prev) => ({ ...prev, [cid]: oid }))}
          onPremiseChange={setPremise}
          onPlotPromptChange={setPlotPrompt}
          onReviewOnlyChange={setReviewOnly}
          onJumpToCast={() => setTab("cast")}
          onStart={() =>
            withBusy(async () => {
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
                duration,
                review_only: reviewOnly,
                async_run: true,
                plot_prompt: plotPrompt.trim() || undefined,
              });
              push(reviewOnly ? "Planning run started" : "Movie run started", "ok");
              setTab("runs");
              await load();
            })
          }
        />
      )}

      {tab === "runs" && (
        <MovieRunsTab
          runs={runs}
          selected={selected}
          note={note}
          busy={busy}
          traceRunId={traceRunId}
          canResume={canResume}
          onNoteChange={setNote}
          onOpenRun={openRun}
          onApprove={(stage: (typeof STAGES)[number], rejected: boolean) =>
            withBusy(async () => {
              if (!selected) return;
              await api.approveMovie(selected.universe_id, selected.run_id, stage, note, rejected);
              push(`${rejected ? "Rejected" : "Approved"} ${stage}`, rejected ? "info" : "ok");
              await openRun(selected);
            })
          }
          onResume={resume}
          onReleased={async () => {
            if (selected) await openRun(selected);
            await load();
          }}
          onScriptSaved={async () => {
            if (selected) await openRun(selected);
            await load();
          }}
          onOpenTrace={setTraceRunId}
          onJumpToLaunch={() => setTab("launch")}
        />
      )}
    </section>
  );
}
