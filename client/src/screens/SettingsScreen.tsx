import { useState } from "react";
import { api } from "../api/client";
import {
  getApiBase,
  getBearerToken,
  isSameOriginApi,
  setApiBase,
  setBearerToken,
} from "../api/settings";

export function SettingsScreen() {
  const sameOrigin = isSameOriginApi();
  const [base, setBase] = useState(sameOrigin ? window.location.origin : getApiBase());
  const [token, setToken] = useState(getBearerToken());
  const [probe, setProbe] = useState<string | null>(null);

  const save = () => {
    setApiBase(sameOrigin ? window.location.origin : base);
    setBearerToken(token);
    setProbe("Saved locally (not committed).");
  };

  const test = async () => {
    setApiBase(sameOrigin ? window.location.origin : base);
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
      <p className="muted">
        {sameOrigin
          ? "This page is served by the studio. Only the bearer password is needed."
          : "Use this screen when the phone is talking to a remote Tailscale URL."}
      </p>
      {!sameOrigin && (
        <label className="field">
          API base URL
          <input
            value={base}
            onChange={(e) => setBase(e.target.value)}
            placeholder="https://vps.tailnet-name.ts.net:8080"
            autoComplete="off"
          />
        </label>
      )}
      <label className="field">
        Bearer password
        <input
          type="password"
          value={token}
          onChange={(e) => setToken(e.target.value)}
          autoComplete="off"
        />
      </label>
      <div className="row-actions">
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
