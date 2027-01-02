import { useState } from "react";
import { api, ApiError, formatApiError } from "../api/client";
import {
  getApiBase,
  getBearerToken,
  isSameOriginApi,
  setApiBase,
  setBearerToken,
} from "../api/settings";
import { useToast } from "../components/Toast";

export function SettingsScreen() {
  const { push } = useToast();
  const sameOrigin = isSameOriginApi();
  const [base, setBase] = useState(sameOrigin ? window.location.origin : getApiBase());
  const [token, setToken] = useState(getBearerToken());
  const [probe, setProbe] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const save = () => {
    setApiBase(sameOrigin ? window.location.origin : base);
    setBearerToken(token);
    setProbe({ ok: true, text: "Saved in this browser session (never committed)." });
    push("Connection saved", "ok");
  };

  const test = async () => {
    setBusy(true);
    setApiBase(sameOrigin ? window.location.origin : base);
    setBearerToken(token);
    try {
      const ch = await api.channels();
      setProbe({
        ok: true,
        text: `Authenticated (${ch.channels.length} channel${ch.channels.length === 1 ? "" : "s"} found).`,
      });
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) {
        const detail =
          e.body && typeof e.body === "object" && "detail" in (e.body as object)
            ? String((e.body as { detail: unknown }).detail)
            : "Bearer password rejected.";
        setProbe({ ok: false, text: `401 Unauthorized: ${detail}` });
      } else {
        setProbe({ ok: false, text: formatApiError(e) });
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="stack" aria-labelledby="settings-heading">
      <div className="page-header">
        <div className="page-header__copy">
          <h1 id="settings-heading">Connection</h1>
          <p className="muted">
            {sameOrigin
              ? "Served directly from the Control API. Only the bearer password is needed."
              : "Configure the remote Tailscale URL and bearer password for this device."}
          </p>
        </div>
      </div>

      <div className="panel">
        {!sameOrigin && (
          <label className="field">
            API Base URL
            <input
              type="url"
              name="apiBase"
              value={base}
              onChange={(e) => setBase(e.target.value)}
              placeholder="https://vps.tailnet-name.ts.net:8080…"
              autoComplete="off"
              spellCheck={false}
            />
          </label>
        )}

        <label className="field">
          Bearer Password
          <input
            type="password"
            name="bearerToken"
            value={token}
            onChange={(e) => setToken(e.target.value)}
            placeholder="Paste CONTROL_API_BEARER_TOKEN…"
            autoComplete="off"
            spellCheck={false}
          />
        </label>

        <div className="row-actions">
          <button type="button" className="btn btn--primary" onClick={save}>
            Save Connection
          </button>
          <button type="button" className="btn" disabled={busy} onClick={() => void test()}>
            {busy ? "Testing…" : "Test Connection"}
          </button>
        </div>

        {probe && (
          <p className={`badge ${probe.ok ? "badge--ok" : "badge--err"}`} role="status">
            {probe.text}
          </p>
        )}
      </div>
    </section>
  );
}
