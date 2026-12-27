import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../api/client";

export function InfraScreen() {
  const [caps, setCaps] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      setCaps(await api.capabilities());
    } catch (e) {
      setError(e instanceof ApiError ? JSON.stringify(e.body) : String(e));
      setCaps(null);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const warnings = (caps?.warnings as string[] | undefined) ?? [];
  const pairings = (caps?.pairings as Record<string, string>[] | undefined) ?? [];

  return (
    <section className="panel" aria-labelledby="infra-heading">
      <h1 id="infra-heading">Infra &amp; continuity</h1>
      <p className="muted">GET /v1/studio/capabilities — pairing warnings (M7).</p>
      <button type="button" className="btn" onClick={() => void load()}>
        Refresh
      </button>
      {error && <p className="badge badge--warn">{error}</p>}
      {warnings.length > 0 && (
        <ul>
          {warnings.map((w) => (
            <li key={w} className="badge badge--warn">
              {w}
            </li>
          ))}
        </ul>
      )}
      {pairings.length > 0 && (
        <table style={{ width: "100%", fontSize: "0.85rem", marginTop: "var(--space-3)" }}>
          <thead>
            <tr>
              <th align="left">Component</th>
              <th align="left">Status</th>
            </tr>
          </thead>
          <tbody>
            {pairings.map((p) => (
              <tr key={`${p.component}-${p.status}`}>
                <td>{p.component}</td>
                <td>{p.status}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {caps && (
        <pre style={{ overflow: "auto", fontSize: "0.75rem", marginTop: "var(--space-3)" }}>
          {JSON.stringify(caps, null, 2)}
        </pre>
      )}
    </section>
  );
}