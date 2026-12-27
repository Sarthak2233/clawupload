import { useState } from "react";
import { api } from "../api/client";
import { getApiBase, getBearerToken, setApiBase, setBearerToken } from "../api/settings";

export function SettingsScreen() {
  const [base, setBase] = useState(getApiBase());
  const [token, setToken] = useState(getBearerToken());
  const [probe, setProbe] = useState<string | null>(null);

  const save = () => {
    setApiBase(base);
    setBearerToken(token);
    setProbe("Saved locally (not committed).");
  };

  const test = async () => {
    setApiBase(base);
    setBearerToken(token);
    try {
      const h = await api.health();
      setProbe(`Health OK: ${h.status}`);
    } catch (e) {
      setProbe(String(e));
    }
  };

  return (
    <section className="panel" aria-labelledby="settings-heading">
      <h1 id="settings-heading">Connection</h1>
      <p className="muted">Tailscale MagicDNS base URL and Control API bearer token.</p>
      <label className="field">
        API base URL
        <input
          value={base}
          onChange={(e) => setBase(e.target.value)}
          placeholder="https://vps.tailnet-name.ts.net:8080"
          autoComplete="off"
        />
      </label>
      <label className="field">
        Bearer token
        <input
          type="password"
          value={token}
          onChange={(e) => setToken(e.target.value)}
          autoComplete="off"
        />
      </label>
      <div style={{ display: "flex", gap: "var(--space-2)" }}>
        <button type="button" className="btn btn--primary" onClick={save}>
          Save
        </button>
        <button type="button" className="btn" onClick={() => void test()}>
          Test health
        </button>
      </div>
      {probe && <p className="muted">{probe}</p>}
    </section>
  );
}