import { useCallback, useEffect, useState } from "react";
import { api, formatApiError, type PlaylistProfile } from "../api/client";
import { SegmentedControl } from "./SegmentedControl";
import { useToast } from "./Toast";

type EditableRowProps = {
  kind: "shorts" | "long";
  rowKey: string;
  item: PlaylistProfile;
  onSaved: () => Promise<void>;
};

function PlaylistRow({ kind, rowKey, item, onSaved }: EditableRowProps) {
  const { push } = useToast();
  const [title, setTitle] = useState(String(item.youtube_playlist ?? ""));
  const [mood, setMood] = useState(String(item.music_mood ?? ""));
  const [tags, setTags] = useState(
    Array.isArray(item.default_tags) ? item.default_tags.join(", ") : "",
  );
  const [hashtags, setHashtags] = useState(
    Array.isArray(item.hashtags) ? item.hashtags.join(" ") : "",
  );
  const [busy, setBusy] = useState(false);

  const dirty =
    title !== String(item.youtube_playlist ?? "") ||
    mood !== String(item.music_mood ?? "") ||
    tags !== (Array.isArray(item.default_tags) ? item.default_tags.join(", ") : "") ||
    hashtags !== (Array.isArray(item.hashtags) ? item.hashtags.join(" ") : "");

  const save = async () => {
    setBusy(true);
    try {
      await api.updatePlaylist(kind, rowKey, {
        youtube_playlist: title.trim(),
        music_mood: mood.trim(),
        default_tags: tags
          .split(",")
          .map((t) => t.trim())
          .filter(Boolean),
        hashtags: hashtags
          .split(/\s+/)
          .map((h) => h.trim())
          .filter(Boolean),
      });
      push(`Updated ${rowKey} playlist profile`, "ok");
      await onSaved();
    } catch (e) {
      push(formatApiError(e), "err");
    } finally {
      setBusy(false);
    }
  };

  return (
    <details className="disclosure">
      <summary>
        <span>{rowKey}</span>
        <span className="muted">{String(item.youtube_playlist ?? "Untitled")}</span>
      </summary>
      <div className="disclosure__body">
        <div className="field-grid">
          <label className="field">
            YouTube playlist title
            <input value={title} onChange={(e) => setTitle(e.target.value)} />
          </label>
          <label className="field">
            Music mood
            <input value={mood} onChange={(e) => setMood(e.target.value)} placeholder="inspirational" />
          </label>
        </div>
        <label className="field">
          Default tags (comma separated)
          <input value={tags} onChange={(e) => setTags(e.target.value)} />
        </label>
        <label className="field">
          Hashtags (space separated)
          <input value={hashtags} onChange={(e) => setHashtags(e.target.value)} />
        </label>
        <div className="row-actions">
          <button
            type="button"
            className="btn btn--primary"
            disabled={busy || !dirty}
            onClick={() => void save()}
          >
            {busy ? "Saving…" : "Save playlist"}
          </button>
        </div>
      </div>
    </details>
  );
}

export function PlaylistEditorPanel() {
  const { push } = useToast();
  const [kind, setKind] = useState<"shorts" | "long">("shorts");
  const [shorts, setShorts] = useState<PlaylistProfile[]>([]);
  const [longList, setLongList] = useState<PlaylistProfile[]>([]);

  const load = useCallback(async () => {
    try {
      const data = await api.catalogPlaylists();
      setShorts(data.shorts ?? []);
      setLongList(data.long ?? []);
    } catch (e) {
      push(formatApiError(e), "err");
    }
  }, [push]);

  useEffect(() => {
    void load();
  }, [load]);

  const rows = kind === "shorts" ? shorts : longList;

  return (
    <div className="panel">
      <div className="panel__head">
        <div>
          <h2>Playlist profiles</h2>
          <p className="muted">
            Edits <code>playlists.yaml</code> directly. Shorts match by channel name; Long-form matches by niche.
          </p>
        </div>
        <SegmentedControl
          ariaLabel="Playlist kind"
          options={[
            { value: "shorts", label: `Shorts (${shorts.length})` },
            { value: "long", label: `Long (${longList.length})` },
          ]}
          value={kind}
          onChange={setKind}
        />
      </div>
      <div className="stack">
        {rows.length === 0 && <p className="muted">No playlist entries yet.</p>}
        {rows.map((item) => {
          const rowKey = String((kind === "shorts" ? item.channel : item.niche) ?? "default");
          return (
            <PlaylistRow
              key={`${kind}-${rowKey}`}
              kind={kind}
              rowKey={rowKey}
              item={item}
              onSaved={load}
            />
          );
        })}
      </div>
    </div>
  );
}
