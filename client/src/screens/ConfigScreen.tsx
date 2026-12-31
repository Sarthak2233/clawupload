import { useCallback, useEffect, useMemo, useState } from "react";
import { RotateCcw, Search } from "lucide-react";
import {
  api,
  formatApiError,
  type ConfigField,
  type EffectiveConfigPayload,
} from "../api/client";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { EffectiveModelMap } from "../components/EffectiveModelMap";
import { PlaylistEditorPanel } from "../components/PlaylistEditorPanel";
import { SegmentedControl } from "../components/SegmentedControl";
import { Switch } from "../components/Switch";
import { useToast } from "../components/Toast";
import { useChannel } from "../state/channel";

function normalizeComparable(v: unknown): string {
  if (v === null || v === undefined) return "__NULL__";
  return `${typeof v}:${String(v)}`;
}

export function ConfigScreen() {
  const { active } = useChannel();
  const { push } = useToast();
  const [fields, setFields] = useState<ConfigField[]>([]);
  const [effective, setEffective] = useState<EffectiveConfigPayload | null>(null);
  const [baseline, setBaseline] = useState<Record<string, unknown>>({});
  const [draft, setDraft] = useState<Record<string, unknown>>({});
  const [niches, setNiches] = useState<string[]>([]);
  const [musicTracks, setMusicTracks] = useState<string[]>([]);
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("All");
  const [busy, setBusy] = useState(false);
  const [confirmReset, setConfirmReset] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [schema, eff, n, mt] = await Promise.all([
        api.configFields(),
        api.getEffectiveConfig(active || undefined),
        api.catalogNiches().catch(() => ({ niches: [] })),
        api.catalogMusic().catch(() => ({ tracks: [] })),
      ]);
      setFields(schema.fields);
      setEffective(eff);
      setBaseline(eff.values);
      setDraft(eff.values);
      setNiches(n.niches ?? []);
      setMusicTracks(mt.tracks ?? []);
    } catch (e) {
      setError(formatApiError(e));
    }
  }, [active]);

  useEffect(() => {
    void load();
  }, [load]);

  const dirtyKeys = useMemo(
    () =>
      Object.keys(draft).filter(
        (k) => normalizeComparable(draft[k]) !== normalizeComparable(baseline[k]),
      ),
    [baseline, draft],
  );

  const allGroups = useMemo(() => {
    const map = new Map<string, ConfigField[]>();
    for (const f of fields) {
      const g = f.group || "General";
      const list = map.get(g) ?? [];
      list.push(f);
      map.set(g, list);
    }
    return Array.from(map.entries());
  }, [fields]);

  const tabOptions = useMemo(() => {
    const names = allGroups.map(([g]) => g);
    return ["All", ...names, "Playlists"].map((name) => ({ value: name, label: name }));
  }, [allGroups]);

  const trimmedQuery = query.trim().toLowerCase();

  const visibleGroups = useMemo(() => {
    return allGroups
      .filter(([group]) => trimmedQuery || category === "All" || category === group)
      .map(([group, groupFields]) => {
        if (!trimmedQuery) return [group, groupFields] as const;
        const matched = groupFields.filter(
          (f) =>
            f.label.toLowerCase().includes(trimmedQuery) ||
            (f.help ?? "").toLowerCase().includes(trimmedQuery) ||
            group.toLowerCase().includes(trimmedQuery),
        );
        return [group, matched] as const;
      })
      .filter(([, groupFields]) => groupFields.length > 0);
  }, [allGroups, category, trimmedQuery]);

  const showPlaylists =
    category === "Playlists" ||
    category === "All" ||
    Boolean(trimmedQuery);

  const saveAll = async () => {
    if (!dirtyKeys.length) return;
    setBusy(true);
    setError(null);
    try {
      const patch: Record<string, unknown> = {};
      for (const k of dirtyKeys) {
        patch[k] = draft[k];
      }
      await api.patchConfig(patch, active || undefined);
      push(`Saved ${dirtyKeys.length} setting(s) for ${active || "global"}`, "ok");
      await load();
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const quickSwitchColab = async () => {
    setBusy(true);
    try {
      await api.patchConfig({ "cinema.visual_backend": "colab_hub" }, active || undefined);
      push("Cinema visual backend switched to colab_hub (with OpenRouter failover)", "ok");
      await load();
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const doReset = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.resetConfig();
      push("Studio config reset to defaults", "ok");
      await load();
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setConfirmReset(false);
      setBusy(false);
    }
  };

  const setVal = (key: string, val: unknown) => {
    setDraft((prev) => ({ ...prev, [key]: val }));
  };

  const sourceBadge = (key: string) => {
    const meta = effective?.sources[key];
    if (!meta) return null;
    if (meta.source === "env") {
      return (
        <span className="badge badge--brand" title="Locked by environment variable in .env">
          ENV: {meta.env_key}
        </span>
      );
    }
    if (meta.source === "channel") return <span className="badge badge--ok">Channel</span>;
    if (meta.source === "global") return <span className="badge badge--info">Global</span>;
    return <span className="badge">Default</span>;
  };

  return (
    <section className="stack" aria-labelledby="config-heading">
      <div className="page-header">
        <div className="page-header__copy">
          <h1 id="config-heading">Settings</h1>
          <p className="muted">
            Effective runtime values for <strong>{active || "global"}</strong>. Badges show whether
            each setting comes from <code>.env</code>, this channel, global state, or defaults.
          </p>
        </div>
        <div className="row-actions">
          <span className="badge badge--info">{active || "Global"}</span>
          <button
            type="button"
            className="btn btn--danger btn--sm"
            disabled={busy}
            onClick={() => setConfirmReset(true)}
          >
            <RotateCcw size={14} aria-hidden="true" />
            <span>Reset Defaults</span>
          </button>
        </div>
      </div>

      {error && (
        <p className="badge badge--err badge--wrap" role="alert">
          {error}
        </p>
      )}

      <EffectiveModelMap data={effective} onQuickFixBackend={() => void quickSwitchColab()} />

      <div className="panel stack-sm">
        <label className="field">
          <span className="visually-hidden">Search settings</span>
          <div className="search-palette__bar">
            <Search size={16} aria-hidden="true" className="search-palette__icon" />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search settings or playlists (e.g. voice, Colab, tags, budget)…"
            />
          </div>
        </label>
        <SegmentedControl
          ariaLabel="Settings category"
          options={tabOptions}
          value={trimmedQuery ? "All" : category}
          onChange={(next) => {
            setQuery("");
            setCategory(next);
          }}
        />
      </div>

      {visibleGroups.length === 0 && !showPlaylists && (
        <div className="empty-state">
          <p className="muted">No settings match “{query}”.</p>
          <button type="button" className="btn btn--sm" onClick={() => setQuery("")}>
            Clear Search
          </button>
        </div>
      )}

      {visibleGroups.map(([group, groupFields]) => (
        <div key={group} className="panel">
          <div className="panel__head">
            <h2>{group}</h2>
            <span className="badge">
              {groupFields[0]?.scope === "global" ? "Global" : `Per channel · ${active || "—"}`}
            </span>
          </div>
          <div className="stack">
            {groupFields.map((field) => {
              const value = draft[field.key];
              const envLocked = effective?.sources[field.key]?.source === "env";
              if (field.kind === "bool") {
                return (
                  <div key={field.key} className="stack-xs">
                    <Switch
                      label={field.label}
                      description={
                        envLocked
                          ? `Overridden by ${effective?.sources[field.key]?.env_key} in .env.`
                          : field.help
                      }
                      checked={Boolean(value)}
                      disabled={envLocked}
                      onChange={(checked) => setVal(field.key, checked)}
                    />
                    <div className="row-actions">{sourceBadge(field.key)}</div>
                  </div>
                );
              }
              if (field.kind === "select") {
                const opts =
                  field.options_source === "niches"
                    ? niches
                    : field.options_source === "music"
                      ? musicTracks
                      : (field.options ?? []);
                return (
                  <label key={field.key} className="field">
                    <span className="field__label">
                      <span>{field.label}</span>
                      {sourceBadge(field.key)}
                    </span>
                    <select
                      disabled={envLocked}
                      value={value == null ? "" : String(value)}
                      onChange={(e) => setVal(field.key, e.target.value || null)}
                    >
                      {field.options_source === "music" && <option value="">Auto by mood</option>}
                      {opts.map((opt) => (
                        <option key={opt} value={opt}>
                          {opt}
                        </option>
                      ))}
                    </select>
                    {field.help && <span className="hint">{field.help}</span>}
                  </label>
                );
              }
              return (
                <label key={field.key} className="field">
                  <span className="field__label">
                    <span>{field.label}</span>
                    {sourceBadge(field.key)}
                  </span>
                  <input
                    disabled={envLocked}
                    type={field.kind === "number" ? "number" : "text"}
                    min={field.min}
                    max={field.max}
                    step={field.step}
                    value={value == null ? "" : String(value)}
                    onChange={(e) => {
                      const raw = e.target.value;
                      if (field.kind === "number") {
                        setVal(field.key, raw === "" ? null : Number(raw));
                      } else {
                        setVal(field.key, raw);
                      }
                    }}
                  />
                  {field.help && <span className="hint">{field.help}</span>}
                </label>
              );
            })}
          </div>
        </div>
      ))}

      {dirtyKeys.length > 0 && (
        <div className="sticky-bar" role="region" aria-label="Unsaved changes">
          <span className="tabular">
            <strong>{dirtyKeys.length}</strong> unsaved change{dirtyKeys.length === 1 ? "" : "s"}
          </span>
          <div className="row-actions">
            <button
              type="button"
              className="btn"
              disabled={busy}
              onClick={() => setDraft(baseline)}
            >
              Revert
            </button>
            <button
              type="button"
              className="btn btn--primary"
              disabled={busy}
              onClick={() => void saveAll()}
            >
              {busy ? "Saving…" : "Save Changes"}
            </button>
          </div>
        </div>
      )}

      <PlaylistEditorPanel searchQuery={query} hidden={!showPlaylists} />

      <ConfirmDialog
        open={confirmReset}
        title="Reset studio config?"
        body="Resets studio_state.json settings to defaults across all channels (credentials and topics are untouched)."
        confirmLabel="Reset defaults"
        destructive
        onCancel={() => setConfirmReset(false)}
        onConfirm={() => void doReset()}
      />
    </section>
  );
}
