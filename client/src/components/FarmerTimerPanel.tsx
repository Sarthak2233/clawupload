import { useCallback, useEffect, useState } from "react";
import {
  api,
  formatApiError,
  type ActiveWindow,
  type ChannelScheduleProfile,
  type KeepAlive,
  type SchedulerPayload,
} from "../api/client";
import { useChannel } from "../state/channel";
import { ConfirmDialog } from "./ConfirmDialog";
import { SegmentedControl } from "./SegmentedControl";
import { Switch } from "./Switch";
import { useToast } from "./Toast";

const INTERVAL_PRESETS = [
  { minutes: 60, label: "1h" },
  { minutes: 120, label: "2h" },
  { minutes: 240, label: "4h" },
  { minutes: 360, label: "6h" },
  { minutes: 720, label: "12h" },
  { minutes: 1440, label: "24h" },
];

const DAYS = [
  { id: "mon", label: "Mon" },
  { id: "tue", label: "Tue" },
  { id: "wed", label: "Wed" },
  { id: "thu", label: "Thu" },
  { id: "fri", label: "Fri" },
  { id: "sat", label: "Sat" },
  { id: "sun", label: "Sun" },
];

function emptyProfile(): ChannelScheduleProfile {
  const tz = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
  return {
    enabled: false,
    mode: "interval",
    interval_minutes: 360,
    cron: "",
    active_window: {
      enabled: false,
      start: "09:00",
      end: "21:00",
      days: DAYS.map((d) => d.id),
      timezone: tz,
    },
    keep_alive: {
      mode: "manual",
      duration_hours: null,
      expires_at: null,
    },
    max_runs_per_day: 0,
    skip_if_paused: true,
  };
}

function toLocalDateTimeInput(iso?: string | null): string {
  if (!iso) return "";
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}T${pad(dt.getHours())}:${pad(dt.getMinutes())}`;
}

export function FarmerTimerPanel() {
  const { active, setActive } = useChannel();
  const { push } = useToast();
  const [data, setData] = useState<SchedulerPayload | null>(null);
  const [draft, setDraft] = useState<ChannelScheduleProfile>(emptyProfile);
  const [untilLocal, setUntilLocal] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirmGlobalOff, setConfirmGlobalOff] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async (ch: string) => {
    setError(null);
    try {
      const res = await api.scheduler(ch || undefined);
      setData(res);
      const prof = res.profile ?? emptyProfile();
      setDraft(prof);
      setUntilLocal(toLocalDateTimeInput(prof.keep_alive?.expires_at));
    } catch (e) {
      setError(formatApiError(e));
    }
  }, []);

  useEffect(() => {
    void load(active);
  }, [active, load]);

  const setGlobal = async (enabled: boolean) => {
    setBusy(true);
    setError(null);
    try {
      const res = await api.setScheduler(enabled);
      setData(res);
      push(enabled ? "Global farmer master switch enabled" : "Global farmer stopped", "ok");
      await load(active);
    } catch (e) {
      const msg = formatApiError(e);
      setError(msg);
      push(msg, "err");
    } finally {
      setBusy(false);
    }
  };

  const saveChannel = async () => {
    if (!active) return;
    setBusy(true);
    setError(null);
    try {
      const ka: KeepAlive = { mode: draft.keep_alive.mode };
      if (ka.mode === "duration") {
        ka.duration_hours = Number(draft.keep_alive.duration_hours || 2);
      } else if (ka.mode === "until") {
        ka.expires_at = untilLocal ? new Date(untilLocal).toISOString() : null;
      }
      const aw: ActiveWindow = {
        ...draft.active_window,
        days: draft.active_window.days.length ? draft.active_window.days : DAYS.map((d) => d.id),
      };
      const res = await api.updateScheduler({
        channel: active,
        enabled: draft.enabled,
        mode: draft.mode,
        interval_minutes: Math.max(15, Number(draft.interval_minutes || 360)),
        cron: draft.mode === "cron" ? draft.cron || "" : null,
        active_window: aw,
        keep_alive: ka,
        max_runs_per_day: Math.max(0, Number(draft.max_runs_per_day || 0)),
        skip_if_paused: draft.skip_if_paused,
      });
      setData(res);
      if (res.profile) {
        setDraft(res.profile);
        setUntilLocal(toLocalDateTimeInput(res.profile.keep_alive?.expires_at));
      }
      push(`Saved farmer schedule for ${active}`, "ok");
    } catch (e) {
      const msg = formatApiError(e);
      setError(msg);
      push(msg, "err");
    } finally {
      setBusy(false);
    }
  };

  const toggleDay = (dayId: string) => {
    setDraft((prev) => {
      const exists = prev.active_window.days.includes(dayId);
      const nextDays = exists
        ? prev.active_window.days.filter((d) => d !== dayId)
        : [...prev.active_window.days, dayId];
      return {
        ...prev,
        active_window: { ...prev.active_window, days: nextDays },
      };
    });
  };

  const statusTone =
    data?.status_label === "Running"
      ? "badge--ok"
      : data?.status_label?.includes("expired") || data?.status_label === "Topics empty"
        ? "badge--warn"
        : "";

  return (
    <div className="panel">
      <div className="panel__head">
        <div>
          <h2>Shorts Farmer Timer</h2>
          <p className="muted">
            Strictly user-controlled schedule for <strong>{active || "select a channel"}</strong>.
            Switching the header channel loads that channel’s own timer and keep-alive.
          </p>
        </div>
        <div className="row-actions">
          {data && <span className={`badge ${statusTone}`}>{data.status_label}</span>}
          {data && (
            <span className={`badge ${data.heartbeat_live ? "badge--ok" : "badge--warn"}`}>
              Worker {data.heartbeat_live ? "live" : "offline"}
            </span>
          )}
        </div>
      </div>

      {error && <p className="badge badge--warn">{error}</p>}

      {data && (
        <Switch
          label="Global farmer master switch"
          description="Must be on for any channel timer to run. Turning this off pauses every channel immediately."
          checked={data.enabled}
          disabled={busy}
          onChange={(checked) => {
            if (!checked && data.enabled) {
              setConfirmGlobalOff(true);
            } else {
              void setGlobal(checked);
            }
          }}
        />
      )}

      {active && (
        <>
          <hr style={{ border: "none", borderTop: "1px solid var(--border-subtle)", width: "100%" }} />

          <Switch
            label={`Enable farmer for ${active}`}
            description="No auto-enable: this channel only produces on schedule when both this switch and the global switch are on."
            checked={draft.enabled}
            disabled={busy}
            onChange={(checked) => setDraft((p) => ({ ...p, enabled: checked }))}
          />

          <div className="field">
            <span className="field__label">Schedule mode</span>
            <SegmentedControl
              ariaLabel="Schedule mode"
              options={[
                { value: "interval", label: "Interval" },
                { value: "cron", label: "Cron" },
              ]}
              value={draft.mode}
              onChange={(mode) => setDraft((p) => ({ ...p, mode }))}
            />
          </div>

          {draft.mode === "interval" ? (
            <div className="field">
              <span className="field__label">Produce a Short every</span>
              <div className="chip-row">
                {INTERVAL_PRESETS.map((preset) => (
                  <button
                    key={preset.minutes}
                    type="button"
                    className={`chip ${draft.interval_minutes === preset.minutes ? "chip--active" : ""}`}
                    onClick={() => setDraft((p) => ({ ...p, interval_minutes: preset.minutes }))}
                  >
                    {preset.label}
                  </button>
                ))}
              </div>
              <label className="field" style={{ marginTop: "var(--space-2)" }}>
                Custom interval (minutes, min 15)
                <input
                  type="number"
                  min={15}
                  step={5}
                  value={draft.interval_minutes}
                  onChange={(e) =>
                    setDraft((p) => ({ ...p, interval_minutes: Number(e.target.value || 15) }))
                  }
                />
              </label>
            </div>
          ) : (
            <label className="field">
              Cron expression (5 fields, e.g. 0 9,18 * * *)
              <input
                value={draft.cron ?? ""}
                onChange={(e) => setDraft((p) => ({ ...p, cron: e.target.value }))}
                placeholder="0 9 * * *"
                autoComplete="off"
                spellCheck={false}
              />
            </label>
          )}

          <div className="field">
            <span className="field__label">Keep-alive</span>
            <SegmentedControl
              ariaLabel="Keep-alive mode"
              options={[
                { value: "manual", label: "Manual (no auto-stop)" },
                { value: "duration", label: "For duration" },
                { value: "until", label: "Stop at time" },
              ]}
              value={draft.keep_alive.mode}
              onChange={(mode) =>
                setDraft((p) => ({
                  ...p,
                  keep_alive: { ...p.keep_alive, mode },
                }))
              }
            />
          </div>

          {draft.keep_alive.mode === "duration" && (
            <label className="field">
              Stop automatically after (hours)
              <input
                type="number"
                min={0.5}
                step={0.5}
                value={draft.keep_alive.duration_hours ?? 4}
                onChange={(e) =>
                  setDraft((p) => ({
                    ...p,
                    keep_alive: {
                      ...p.keep_alive,
                      duration_hours: Number(e.target.value || 1),
                      expires_at: null,
                    },
                  }))
                }
              />
            </label>
          )}

          {draft.keep_alive.mode === "until" && (
            <label className="field">
              Stop at date &amp; time (local)
              <input
                type="datetime-local"
                value={untilLocal}
                onChange={(e) => setUntilLocal(e.target.value)}
              />
            </label>
          )}

          <details className="disclosure">
            <summary>Active time window &amp; daily cap</summary>
            <div className="disclosure__body">
              <Switch
                label="Restrict to active time window"
                description="Handles midnight wrap (e.g. 22:00 to 02:00)."
                checked={draft.active_window.enabled}
                onChange={(checked) =>
                  setDraft((p) => ({
                    ...p,
                    active_window: { ...p.active_window, enabled: checked },
                  }))
                }
              />
              <div className="field-grid">
                <label className="field">
                  Start time (HH:MM)
                  <input
                    type="time"
                    value={draft.active_window.start}
                    onChange={(e) =>
                      setDraft((p) => ({
                        ...p,
                        active_window: { ...p.active_window, start: e.target.value },
                      }))
                    }
                  />
                </label>
                <label className="field">
                  End time (HH:MM)
                  <input
                    type="time"
                    value={draft.active_window.end}
                    onChange={(e) =>
                      setDraft((p) => ({
                        ...p,
                        active_window: { ...p.active_window, end: e.target.value },
                      }))
                    }
                  />
                </label>
                <label className="field">
                  Timezone (IANA)
                  <input
                    value={draft.active_window.timezone}
                    onChange={(e) =>
                      setDraft((p) => ({
                        ...p,
                        active_window: { ...p.active_window, timezone: e.target.value },
                      }))
                    }
                    placeholder="UTC"
                    spellCheck={false}
                  />
                </label>
              </div>
              <div className="field">
                <span className="field__label">Days</span>
                <div className="chip-row">
                  {DAYS.map((day) => {
                    const on = draft.active_window.days.includes(day.id);
                    return (
                      <button
                        key={day.id}
                        type="button"
                        aria-pressed={on}
                        className={`chip ${on ? "chip--active" : ""}`}
                        onClick={() => toggleDay(day.id)}
                      >
                        {day.label}
                      </button>
                    );
                  })}
                </div>
              </div>
              <div className="field-grid">
                <label className="field">
                  Max runs per day (0 = unlimited)
                  <input
                    type="number"
                    min={0}
                    max={96}
                    value={draft.max_runs_per_day}
                    onChange={(e) =>
                      setDraft((p) => ({ ...p, max_runs_per_day: Number(e.target.value || 0) }))
                    }
                  />
                </label>
              </div>
              <Switch
                label="Skip when uploads are paused"
                description="Avoids rendering scheduled Shorts while Pause uploads is on."
                checked={draft.skip_if_paused}
                onChange={(checked) => setDraft((p) => ({ ...p, skip_if_paused: checked }))}
              />
            </div>
          </details>

          <div className="row-actions">
            <button
              type="button"
              className="btn btn--primary"
              disabled={busy}
              onClick={() => void saveChannel()}
            >
              {busy ? "Saving…" : `Save ${active} schedule`}
            </button>
            <button
              type="button"
              className="btn"
              disabled={busy}
              onClick={() => void load(active)}
            >
              Reload
            </button>
            <span className="muted">Runs today: {data?.runs_today ?? 0}</span>
          </div>

          {data && data.next_runs.length > 0 && (
            <div className="field">
              <span className="field__label">Next scheduled runs</span>
              <ul className="inline-list muted">
                {data.next_runs.map((iso) => (
                  <li key={iso}>{new Date(iso).toLocaleString()}</li>
                ))}
              </ul>
            </div>
          )}
        </>
      )}

      {data && data.all_channels.length > 0 && (
        <details className="disclosure" open={data.all_channels.length <= 4}>
          <summary>All channel schedules ({data.all_channels.length})</summary>
          <div className="disclosure__body">
            <div className="table-wrapper" role="region" aria-label="All channel schedules" tabIndex={0}>
              <table className="pair-table responsive-table">
                <thead>
                  <tr>
                    <th>Channel</th>
                    <th>Status</th>
                    <th>Cadence</th>
                    <th>Keep-alive</th>
                    <th>Today</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {data.all_channels.map((row) => (
                    <tr key={row.channel}>
                      <th>{row.channel}</th>
                      <td data-label="Status">
                        <span
                          className={`badge ${row.status_label === "Running" ? "badge--ok" : row.status_label.includes("expired") ? "badge--warn" : ""}`}
                        >
                          {row.status_label}
                        </span>
                      </td>
                      <td data-label="Cadence">
                        {row.mode === "cron" ? "Cron" : `Every ${row.interval_minutes}m`}
                      </td>
                      <td data-label="Keep-alive">
                        {row.keep_alive?.mode === "manual"
                          ? "Manual"
                          : row.keep_alive?.expires_at
                            ? `Until ${new Date(row.keep_alive.expires_at).toLocaleString()}`
                            : row.keep_alive?.mode}
                      </td>
                      <td data-label="Today">
                        {row.runs_today}
                        {row.max_runs_per_day > 0 ? ` / ${row.max_runs_per_day}` : ""}
                      </td>
                      <td data-label="Action">
                        <button
                          type="button"
                          className="btn btn--sm"
                          onClick={() => void setActive(row.channel)}
                        >
                          {row.channel === active ? "Selected" : "Edit"}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </details>
      )}

      <ConfirmDialog
        open={confirmGlobalOff}
        title="Disable global farmer?"
        body="This immediately pauses scheduled Shorts across every channel. Your individual channel timers stay saved."
        confirmLabel="Disable global farmer"
        destructive
        onCancel={() => setConfirmGlobalOff(false)}
        onConfirm={() => {
          setConfirmGlobalOff(false);
          void setGlobal(false);
        }}
      />
    </div>
  );
}
