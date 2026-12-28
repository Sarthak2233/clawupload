import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, formatApiError } from "../api/client";
import { useChannel } from "../state/channel";

type SetupItem = { id: string; label: string; ok: boolean; hint: string };

const ITEM_ACTIONS: Record<string, { to: string; label: string }> = {
  unlock: { to: "/settings", label: "Connection" },
  keys: { to: "/more/secrets", label: "Open Secrets" },
  channel: { to: "/more/secrets", label: "Manage channels" },
  voice: { to: "/more/config", label: "Voice settings" },
  music: { to: "/more/config", label: "Music settings" },
};

export function SetupScreen() {
  const { active, refresh } = useChannel();
  const [items, setItems] = useState<SetupItem[]>([]);
  const [ready, setReady] = useState(false);
  const [checkedChannel, setCheckedChannel] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.setup(active || undefined);
      setItems(data.items);
      setReady(data.ready_to_produce);
      setCheckedChannel(data.active_channel ?? (active || null));
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setLoading(false);
    }
  }, [active]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <section className="stack" aria-labelledby="setup-heading">
      <div className="panel">
        <div className="panel__head">
          <div>
            <h1 id="setup-heading">Setup</h1>
            <p className="muted">
              Read-only readiness checklist for{" "}
              <strong>{checkedChannel ?? (active || "your first channel")}</strong>. Use{" "}
              <Link to="/more/secrets">Secrets</Link> to add channels, upload OAuth files, or save keys.
            </p>
          </div>
          <div className="row-actions">
            {ready && <span className="badge badge--ok">Ready to produce</span>}
            <button
              type="button"
              className="btn btn--sm"
              disabled={loading}
              onClick={() => {
                void refresh();
                void load();
              }}
            >
              {loading ? "Checking…" : "Recheck"}
            </button>
          </div>
        </div>
        {error && <p className="badge badge--warn">{error}</p>}
      </div>

      <div className="panel">
        <h2>Checklist</h2>
        <ul className="checklist">
          {items.map((item) => {
            const action = ITEM_ACTIONS[item.id];
            return (
              <li key={item.id} style={{ justifyContent: "space-between", flexWrap: "wrap" }}>
                <div className="row-actions" style={{ alignItems: "flex-start", flexWrap: "nowrap", flex: "1 1 240px", minWidth: 0 }}>
                  <span className={item.ok ? "badge badge--ok" : "badge badge--warn"}>
                    {item.ok ? "Ready" : "Needed"}
                  </span>
                  <div>
                    <strong>{item.label}</strong>
                    <p className="muted">{item.hint}</p>
                  </div>
                </div>
                {action && (
                  <Link className="btn btn--sm" to={action.to}>
                    {action.label}
                  </Link>
                )}
              </li>
            );
          })}
        </ul>
      </div>

      <div className="panel">
        <h2>Where to configure</h2>
        <p className="muted">
          Setup checks readiness only. Each setting lives in one dedicated screen:
        </p>
        <div className="row-actions">
          <Link className="btn btn--primary" to="/more/secrets">
            Secrets &amp; channels
          </Link>
          <Link className="btn" to="/more/config">
            Config &amp; playlists
          </Link>
          <Link className="btn" to="/more/health">
            Health &amp; farmer
          </Link>
        </div>
      </div>
    </section>
  );
}
