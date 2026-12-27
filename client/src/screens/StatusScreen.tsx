import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../api/client";

export function StatusScreen() {
  const [health, setHealth] = useState<string | null>(null);
  const [status, setStatus] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const h = await api.health();
      setHealth(h.status);
      const s = await api.status();
      setStatus(s);
    } catch (e) {
      const msg = e instanceof ApiError ? `${e.message}: ${JSON.stringify(e.body)}` : String(e);
      setError(msg);
      setHealth(null);
      setStatus(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  return (
    <section className="panel" aria-labelledby="status-heading">
      <h1 id="status-heading">Status</h1>
      <p className="muted">Connection + studio snapshot (P2).</p>
      <button type="button" className="btn btn--primary" onClick={() => void refresh()} disabled={loading}>
        {loading ? "Loading…" : "Refresh"}
      </button>
      {error && <p className="badge badge--warn">{error}</p>}
      {health && <p className="badge badge--ok">Health: {health}</p>}
      {status && (
        <pre style={{ overflow: "auto", fontSize: "0.8rem", marginTop: "var(--space-3)" }}>
          {JSON.stringify(status, null, 2)}
        </pre>
      )}
    </section>
  );
}