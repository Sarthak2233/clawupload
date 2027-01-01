import { useCallback, useEffect, useMemo, useState } from "react";
import { api, formatApiError, type PlaylistProfile } from "../api/client";
import { useChannel } from "../state/channel";
import { SegmentedControl } from "./SegmentedControl";
import { useToast } from "./Toast";

type EditableRowProps = {
  kind: "shorts" | "long";
  rowKey: string;
  item: PlaylistProfile;
  channel: string;
  onSaved: () => Promise<void>;
};

function readTags(item: PlaylistProfile): string {
  const arr = Array.isArray(item.tags)
    ? item.tags
    : Array.isArray(item.default_tags)
      ? item.default_tags
      : [];
  return arr.join(", ");
}

function PlaylistRow({ kind, rowKey, item, channel, onSaved }: EditableRowProps) {
  const { push } = useToast();
  const [title, setTitle] = useState(String(item.youtube_playlist ?? ""));
  const [mood, setMood] = useState(String(item.music_mood ?? ""));
  const [tags, setTags] = useState(readTags(item));
  const [hashtags, setHashtags] = useState(
    Array.isArray(item.hashtags) ? item.hashtags.join(" ") : "",
  );
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setTitle(String(item.youtube_playlist ?? ""));
    setMood(String(item.music_mood ?? ""));
    setTags(readTags(item));
    setHashtags(Array.isArray(item.hashtags) ? item.hashtags.join(" ") : "");
  }, [item]);

  const dirty =
    title !== String(item.youtube_playlist ?? "") ||
    mood !== String(item.music_mood ?? "") ||
    tags !== readTags(item) ||
    hashtags !== (Array.isArray(item.hashtags) ? item.hashtags.join(" ") : "");

  const save = async () => {
    setBusy(true);
    try {
      await api.updatePlaylist(
        kind,
        rowKey,
        {
          youtube_playlist: title.trim(),
          music_mood: mood.trim(),
          tags: tags
            .split(",")
            .map((t) => t.trim())
            .filter(Boolean),
          hashtags: hashtags
            .split(/\s+/)
            .map((h) => h.trim())
            .filter(Boolean),
        },
        channel || undefined,
      );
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
            <input
              value={mood}
              onChange={(e) => setMood(e.target.value)}
              placeholder="inspirational"
            />
          </label>
        </div>
        <label className="field">
          Tags (comma separated)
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
            {busy ? "Saving…" : "Save Playlist"}
          </button>
        </div>
      </div>
    </details>
  );
}

export function PlaylistEditorPanel({
  searchQuery = "",
  hidden = false,
}: {
  searchQuery?: string;
  hidden?: boolean;
}) {
  const { active } = useChannel();
  const { push } = useToast();
  const [kind, setKind] = useState<"shorts" | "long">("shorts");
  const [shorts, setShorts] = useState<PlaylistProfile[]>([]);
  const [longList, setLongList] = useState<PlaylistProfile[]>([]);

  const load = useCallback(async () => {
    setShorts([]);
    setLongList([]);
    try {
      const data = await api.catalogPlaylists(active || undefined);
      setShorts(data.shorts ?? []);
      setLongList(data.long ?? []);
    } catch (e) {
      push(formatApiError(e), "err");
    }
  }, [active, push]);

  useEffect(() => {
    void load();
  }, [load]);

  const rows = useMemo(() => {
    const src = kind === "shorts" ? shorts : longList;
    const q = searchQuery.trim().toLowerCase();
    if (!q) return src;
    return src.filter((item) => {
      const key = String((kind === "shorts" ? item.channel : item.niche) ?? "");
      return (
        key.toLowerCase().includes(q) ||
        String(item.youtube_playlist ?? "").toLowerCase().includes(q) ||
        String(item.music_mood ?? "").toLowerCase().includes(q) ||
        readTags(item).toLowerCase().includes(q) ||
        (Array.isArray(item.hashtags) ? item.hashtags.join(" ") : "").toLowerCase().includes(q)
      );
    });
  }, [kind, longList, searchQuery, shorts]);

  return (
    <div className="panel" hidden={hidden}>
      <div className="panel__head">
        <div>
          <h2>Playlist Profiles</h2>
          <p className="muted">
            Edits per-channel overrides at{" "}
            <code>output/channels/{active || "<CH>"}/playlists.yaml</code>. Shorts match by channel
            name; Long-form matches by niche.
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
        {rows.length === 0 && (
          <p className="muted">
            {searchQuery.trim() ? "No playlists match your search." : "No playlist entries yet."}
          </p>
        )}
        {rows.map((item) => {
          const rowKey = String((kind === "shorts" ? item.channel : item.niche) ?? "default");
          return (
            <PlaylistRow
              key={`${active}-${kind}-${rowKey}`}
              kind={kind}
              rowKey={rowKey}
              item={item}
              channel={active}
              onSaved={load}
            />
          );
        })}
      </div>
    </div>
  );
}
