import { useState } from "react";
import { Check, Image as ImageIcon, MapPin, Mic, Pin, UserRound, X } from "lucide-react";
import type { api } from "../../api/client";

export type UniverseDetail = Awaited<ReturnType<typeof api.getCinemaUniverse>>;

type Props = {
  universes: string[];
  universe: string;
  detail: UniverseDetail | null;
  previews: Record<string, string>;
  outfits: Record<string, string>;
  busy: boolean;
  onOutfitChange: (charId: string, outfitId: string) => void;
  onJumpToRoom: () => void;
  onApproveModel: (charId: string, approved: boolean) => Promise<void>;
  onTogglePin: (charId: string, currentPinned: boolean) => Promise<void>;
  onMakePortrait: (charId: string) => Promise<void>;
  onMakeCanonPack: (charId: string) => Promise<void>;
  onMakeVoiceSeed: (charId: string) => Promise<void>;
  onMakeLocationPlate: (locId: string) => Promise<void>;
  onCreateUniverse: (p: {
    id: string;
    display_name: string;
    default_aspect_ratio: string;
    style_prefix: string;
    story_mode: "standalone" | "limited_series" | "episodic";
    planned_episodes: number | null;
  }) => Promise<void>;
  onAddCharacter: (p: {
    id: string;
    display_name: string;
    traits: string;
    outfit_id: string;
    outfit_description: string;
    voice_profile: string;
  }) => Promise<void>;
  onAddLocation: (p: {
    id: string;
    display_name: string;
    environment_traits: string;
    lighting_default: string;
  }) => Promise<void>;
  onAddSeries: (p: { id: string; display_name: string; description: string }) => Promise<void>;
};

export function CastModelsTab(props: Props) {
  const { universes, universe, detail, previews, outfits, busy } = props;
  const [newId, setNewId] = useState("");
  const [newName, setNewName] = useState("");
  const [newAspect, setNewAspect] = useState("16:9");
  const [newStyle, setNewStyle] = useState("");
  const [newStoryMode, setNewStoryMode] = useState<"standalone" | "limited_series" | "episodic">("episodic");
  const [newPlannedEpisodes, setNewPlannedEpisodes] = useState("3");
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

  return (
    <>
      {detail && detail.characters.length > 0 && (
        <div className="panel">
          <div className="panel__head">
            <div>
              <h2>Cast &amp; Model Approvals</h2>
              <p className="muted">
                Approve generated character portraits before running an episode.
              </p>
            </div>
            <button type="button" className="btn btn--sm btn--ghost" onClick={props.onJumpToRoom}>
              Open Casting Room
            </button>
          </div>
          <div className="portrait-grid">
            {detail.characters.map((c) => {
              const outfitKeys = Object.keys(c.outfits);
              const approval = c.canon_approval_status ?? "pending";
              return (
                <article key={c.id} className="portrait-card">
                  <div className="portrait-card__media">
                    {previews[c.id] ? (
                      <img
                        src={previews[c.id]}
                        alt={`${c.display_name} canon portrait`}
                        width={240}
                        height={300}
                      />
                    ) : (
                      <div className="stack-xs">
                        <UserRound size={32} aria-hidden="true" />
                        <span className="hint">No portrait yet</span>
                      </div>
                    )}
                  </div>
                  <div className="portrait-card__body">
                    <div className="row-between">
                      <h3>{c.display_name}</h3>
                      <span
                        className={`badge ${
                          approval === "approved"
                            ? "badge--ok"
                            : approval === "rejected"
                              ? "badge--err"
                              : "badge--info"
                        }`}
                      >
                        {approval}
                      </span>
                    </div>
                    <div className="row-actions">
                      <span className="badge">{c.role ?? "recurring"}</span>
                      <span className="badge">{c.cast_status ?? "active"}</span>
                      <span className="badge">{c.authority ?? "creator"}</span>
                      {c.pinned && <span className="badge badge--brand">Pinned</span>}
                    </div>
                    <p className="hint tabular">
                      {c.reference_images.length} ref{c.reference_images.length === 1 ? "" : "s"} ·{" "}
                      {c.has_voice_seed ? "Voice seed ready" : "No voice seed"}
                    </p>
                    <label className="field">
                      <span className="visually-hidden">Outfit for {c.display_name}</span>
                      <select
                        className="inline-select"
                        value={outfits[c.id] ?? outfitKeys[0] ?? "default"}
                        onChange={(e) => props.onOutfitChange(c.id, e.target.value)}
                      >
                        {outfitKeys.map((oid) => (
                          <option key={oid} value={oid}>
                            Outfit: {oid}
                          </option>
                        ))}
                      </select>
                    </label>
                    <div className="portrait-card__actions">
                      <button
                        type="button"
                        className="btn btn--sm btn--primary"
                        disabled={busy}
                        onClick={() => void props.onApproveModel(c.id, true)}
                      >
                        <Check size={14} aria-hidden="true" />
                        <span>Approve</span>
                      </button>
                      <button
                        type="button"
                        className="btn btn--sm btn--danger"
                        disabled={busy}
                        onClick={() => void props.onApproveModel(c.id, false)}
                      >
                        <X size={14} aria-hidden="true" />
                        <span>Reject</span>
                      </button>
                      <button
                        type="button"
                        className="btn btn--sm btn--ghost"
                        disabled={busy}
                        onClick={() => void props.onTogglePin(c.id, Boolean(c.pinned))}
                      >
                        <Pin size={14} aria-hidden="true" />
                        <span>{c.pinned ? "Unpin" : "Pin"}</span>
                      </button>
                    </div>
                    <div className="row-actions">
                      <button
                        type="button"
                        className="btn btn--sm"
                        disabled={busy}
                        onClick={() => void props.onMakePortrait(c.id)}
                      >
                        <ImageIcon size={13} aria-hidden="true" />
                        <span>Portrait</span>
                      </button>
                      <button
                        type="button"
                        className="btn btn--sm"
                        disabled={busy}
                        onClick={() => void props.onMakeCanonPack(c.id)}
                      >
                        Canon Pack
                      </button>
                      <button
                        type="button"
                        className="btn btn--sm"
                        disabled={busy}
                        onClick={() => void props.onMakeVoiceSeed(c.id)}
                      >
                        <Mic size={13} aria-hidden="true" />
                        <span>{c.has_voice_seed ? "Voice Ready" : "Voice Seed"}</span>
                      </button>
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        </div>
      )}

      {detail && detail.locations && detail.locations.length > 0 && (
        <div className="panel">
          <h2>Locations &amp; Environment Plates</h2>
          <div className="card-grid">
            {detail.locations.map((loc) => (
              <article key={loc.id} className="panel panel--inset stack-sm">
                <div className="location-frame" aria-hidden="true">
                  <MapPin size={22} />
                  <span className="hint tabular">
                    {loc.reference_images.length} plate
                    {loc.reference_images.length === 1 ? "" : "s"}
                  </span>
                </div>
                <div className="stack-xs">
                  <h3>{loc.display_name}</h3>
                  {loc.environment_traits && <p className="hint">{loc.environment_traits}</p>}
                  {loc.lighting_default && <p className="hint">Lighting: {loc.lighting_default}</p>}
                </div>
                <button
                  type="button"
                  className="btn btn--sm"
                  disabled={busy}
                  onClick={() => void props.onMakeLocationPlate(loc.id)}
                >
                  Generate Plate
                </button>
              </article>
            ))}
          </div>
        </div>
      )}

      {detail && detail.series && detail.series.length > 0 && (
        <div className="panel">
          <h2>Series Arcs</h2>
          <div className="card-grid">
            {detail.series.map((arc) => (
              <article key={arc.id} className="panel panel--inset stack-xs">
                <div className="row-between">
                  <h3>{arc.display_name}</h3>
                  <span className="badge badge--info">{arc.id}</span>
                </div>
                {arc.description && <p className="muted">{arc.description}</p>}
                <span className="hint">
                  {arc.inherits_canon ? "Inherits universe canon" : "Standalone canon"}
                </span>
              </article>
            ))}
          </div>
        </div>
      )}

      {universes.length > 0 && (
        <div className="stack">
          <details className="disclosure" open={Boolean(detail && detail.characters.length === 0)}>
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
                  className="btn btn--primary"
                  disabled={busy || !charId.trim()}
                  onClick={async () => {
                    await props.onAddCharacter({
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
                  }}
                >
                  Add character
                </button>
              </div>
            </div>
          </details>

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
                  className="btn btn--primary"
                  disabled={busy || !locId.trim()}
                  onClick={async () => {
                    await props.onAddLocation({
                      id: locId.trim(),
                      display_name: locName.trim() || locId.trim(),
                      environment_traits: locTraits.trim(),
                      lighting_default: locLighting.trim(),
                    });
                    setLocId("");
                    setLocName("");
                    setLocTraits("");
                    setLocLighting("");
                  }}
                >
                  Add location
                </button>
              </div>
            </div>
          </details>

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
                  disabled={busy || !seriesId.trim()}
                  onClick={async () => {
                    await props.onAddSeries({
                      id: seriesId.trim(),
                      display_name: seriesName.trim() || seriesId.trim(),
                      description: seriesDesc.trim(),
                    });
                    setSeriesId("");
                    setSeriesName("");
                    setSeriesDesc("");
                  }}
                >
                  Add series
                </button>
              </div>
            </div>
          </details>
        </div>
      )}

      <details className="disclosure" open={universes.length === 0}>
        <summary>Create new universe</summary>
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
            <label className="field">
              Story format
              <select
                value={newStoryMode}
                onChange={(e) =>
                  setNewStoryMode(
                    e.target.value as "standalone" | "limited_series" | "episodic",
                  )
                }
              >
                <option value="episodic">Ongoing Episodic</option>
                <option value="standalone">Standalone (1-Part Film)</option>
                <option value="limited_series">Limited Series (Fixed Parts)</option>
              </select>
            </label>
            {newStoryMode === "limited_series" && (
              <label className="field">
                Planned parts
                <input
                  type="number"
                  min={2}
                  max={50}
                  value={newPlannedEpisodes}
                  onChange={(e) => setNewPlannedEpisodes(e.target.value)}
                />
              </label>
            )}
          </div>
          <label className="field">
            Style prefix
            <input value={newStyle} onChange={(e) => setNewStyle(e.target.value)} />
          </label>
          <div className="row-actions">
            <button
              type="button"
              className="btn btn--primary"
              disabled={busy || !newId.trim()}
              onClick={async () => {
                const parsedPlanned =
                  newStoryMode === "standalone"
                    ? 1
                    : newStoryMode === "limited_series"
                      ? Math.max(2, Number(newPlannedEpisodes) || 2)
                      : null;
                await props.onCreateUniverse({
                  id: newId.trim(),
                  display_name: newName.trim() || newId.trim(),
                  default_aspect_ratio: newAspect,
                  style_prefix: newStyle.trim(),
                  story_mode: newStoryMode,
                  planned_episodes: parsedPlanned,
                });
                setNewId("");
                setNewName("");
                setNewStyle("");
                setNewStoryMode("episodic");
                setNewPlannedEpisodes("3");
              }}
            >
              Create universe
            </button>
          </div>
        </div>
      </details>
    </>
  );
}
