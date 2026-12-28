import { useCallback, useEffect, useMemo, useState } from "react";
import { api, formatApiError, type ConfigField } from "../api/client";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { PlaylistEditorPanel } from "../components/PlaylistEditorPanel";
import { Switch } from "../components/Switch";
import { useToast } from "../components/Toast";
import { useChannel } from "../state/channel";

export function ConfigScreen() {
  const { active } = useChannel();
  const { push } = useToast();
  const [fields, setFields] = useState<ConfigField[]>([]);
  const [baseline, setBaseline] = useState<Record<string, unknown>>({});
  const [draft, setDraft] = useState<Record<string, unknown>>({});
  const [niches, setNiches] = useState<string[]>([]);
  const [musicTracks, setMusicTracks] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [confirmReset, setConfirmReset] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [schema, cfg, n, mt] = await Promise.all([
        api.configFields(),
        api.getConfig(active || undefined),
        api.catalogNiches().catch(() => ({ niches: [] })),
        api.catalogMusic().catch(() => ({ tracks: [] })),
      ]);
      setFields(schema.fields);
      setBaseline(cfg);
      setDraft(cfg);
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
        (k) => String(draft[k] ?? "") !== String(baseline[k] ?? ""),
      ),
    [baseline, draft],
  );

  const grouped = useMemo(() => {
    const map = new Map<string, ConfigField[]>();
    for (const f of fields) {
      const g = f.group || "General";
      const list = map.get(g) ?? [];
      list.push(f);
      map.set(g, list);
    }
    return Array.from(map.entries());
  }, [fields]);

  const saveAll = async () => {
    if (!dirtyKeys.length) return;
    setBusy(true);
    setError(null);
    try {
      const patch: Record<string, unknown> = {};
      for (const k of dirtyKeys) {
        patch[k] = draft[k];
      }
      const next = await api.patchConfig(patch, active || undefined);
      setBaseline(next);
      setDraft(next);
      push(`Saved ${dirtyKeys.length} setting(s) for ${active || "global"}`, "ok");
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

  return (
    <section className="stack" aria-labelledby="config-heading">
      <div className="panel">
        <div className="panel__head">
          <div>
            <h1 id="config-heading">Config</h1>
            <p className="muted">
              Channel-scoped profile for <strong>{active || "global"}</strong>. Changing the header
              channel switches its overrides independently.
            </p>
          </div>
          <button
            type="button"
            className="btn btn--danger btn--sm"
            disabled={busy}
            onClick={() => setConfirmReset(true)}
          >
            Reset defaults
          </button>
        </div>
        {error && <p className="badge badge--warn">{error}</p>}
      </div>

      {grouped.map(([group, groupFields], idx) => (
        <details key={group} className="disclosure" open={idx < 3}>
          <summary>
            <span>{group}</span>
            <span className="muted">
              {groupFields[0]?.scope === "global" ? "Global" : `Per channel · ${active || "—"}`}
            </span>
          </summary>
          <div className="disclosure__body">
            {groupFields.map((field) => {
              const value = draft[field.key];
              if (field.kind === "bool") {
                return (
                  <Switch
                    key={field.key}
                    label={field.label}
                    description={field.help}
                    checked={Boolean(value)}
                    onChange={(checked) => setVal(field.key, checked)}
                  />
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
                    {field.label}
                    <select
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
                  {field.label}
                  <input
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
        </details>
      ))}

      {dirtyKeys.length > 0 && (
        <div className="sticky-bar" role="region" aria-label="Unsaved changes">
          <span>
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
              {busy ? "Saving…" : "Save changes"}
            </button>
          </div>
        </div>
      )}

      <PlaylistEditorPanel />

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
