import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { RefreshCw } from "lucide-react";
import { api, formatApiError } from "../api/client";
import { useChannel } from "../state/channel";

type SetupItem = { id: string; label: string; ok: boolean; hint: string };

const ITEM_ACTIONS: Record<string, { to: string; label: string }> = {
  unlock: { to: "/settings", label: "Connection" },
  keys: { to: "/more/secrets", label: "Open Secrets" },
  channel: { to: "/more/secrets", label: "Manage Channels" },
  voice: { to: "/more/config", label: "Voice Settings" },
  music: { to: "/more/config", label: "Music Settings" },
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
      <div className="page-header">
        <div className="page-header__copy">
          <h1 id="setup-heading">Setup Checklist</h1>
          <p className="muted">
            Read-only readiness check for{" "}
            <strong>{checkedChannel ?? (active || "your first channel")}</strong>. Edit credentials
            inside <Link to="/more/secrets">Secrets</Link>.
          </p>
        </div>
        <div className="row-actions">
          {ready && <span className="badge badge--ok">Ready to Produce</span>}
          <button
            type="button"
            className="btn"
            disabled={loading}
            onClick={() => {
              void refresh();
              void load();
            }}
          >
            <RefreshCw size={15} aria-hidden="true" />
            <span>{loading ? "Checking…" : "Recheck"}</span>
          </button>
        </div>
      </div>

      {error && (
        <p className="badge badge--err" role="alert">
          {error}
        </p>
      )}

      <div className="panel">
        <h2>Requirements</h2>
        <ul className="checklist">
          {items.map((item) => {
            const action = ITEM_ACTIONS[item.id];
            return (
              <li key={item.id}>
                <div className="checklist__lead">
                  <span className={item.ok ? "badge badge--ok" : "badge badge--warn"}>
                    <span className={`status-dot ${item.ok ? "status-dot--ok" : "status-dot--warn"}`} />
                    {item.ok ? "Ready" : "Needed"}
                  </span>
                  <div className="stack-xs">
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
        <h2>Quick Links</h2>
        <p className="muted">Each area lives in one dedicated screen with no duplicate forms.</p>
        <div className="row-actions">
          <Link className="btn btn--primary" to="/more/secrets">
            Secrets &amp; Channels
          </Link>
          <Link className="btn" to="/more/config">
            Settings &amp; Playlists
          </Link>
          <Link className="btn" to="/more/health">
            Health &amp; Farmer
          </Link>
          <Link className="btn btn--ghost" to="/guide">
            Open Guide
          </Link>
        </div>
      </div>
    </section>
  );
}
