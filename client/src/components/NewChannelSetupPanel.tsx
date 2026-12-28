import { useState } from "react";
import { api, formatApiError } from "../api/client";
import { useChannel } from "../state/channel";
import { useToast } from "./Toast";

export function NewChannelSetupPanel() {
  const { refresh, setActive } = useChannel();
  const { push } = useToast();
  const [name, setName] = useState("");
  const [channel, setChannel] = useState("");
  const [clientSaved, setClientSaved] = useState(false);
  const [tokenSaved, setTokenSaved] = useState(false);
  const [openrouter, setOpenrouter] = useState("");
  const [orSaved, setOrSaved] = useState(false);
  const [authUrl, setAuthUrl] = useState<string | null>(null);
  const [oauthState, setOauthState] = useState<string | undefined>();
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const create = async () => {
    setBusy(true);
    try {
      const created = await api.createChannel(name.trim());
      setChannel(created.channel);
      setClientSaved(created.oauth_client_present);
      setTokenSaved(created.youtube_token_present);
      setOrSaved(created.openrouter_present);
      setError(null);
      push(`Channel ${created.channel} created`, "ok");
      await refresh();
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const uploadClient = async (file: File | undefined) => {
    if (!file || !channel) return;
    setBusy(true);
    try {
      const parsed = JSON.parse(await file.text()) as Record<string, unknown>;
      await api.uploadOauthClient(channel, parsed);
      setClientSaved(true);
      setError(null);
      push(`OAuth client saved for ${channel}`, "ok");
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const saveOr = async () => {
    if (!channel || !openrouter.trim()) return;
    setBusy(true);
    try {
      await api.saveChannelOpenRouter(channel, openrouter.trim());
      setOpenrouter("");
      setOrSaved(true);
      setError(null);
      push(`OpenRouter key saved for ${channel}`, "ok");
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const connect = async () => {
    if (!channel) return;
    setBusy(true);
    try {
      const started = await api.connectYoutube(channel);
      setAuthUrl(started.auth_url);
      setOauthState(started.state);
      setError(null);
      push("Open Google login link and paste redirect URL or code", "info");
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const complete = async () => {
    if (!channel) return;
    setBusy(true);
    try {
      await api.completeYoutube(channel, code, oauthState);
      setCode("");
      setAuthUrl(null);
      setTokenSaved(true);
      setError(null);
      push(`YouTube connected for ${channel}`, "ok");
      await refresh();
      await setActive(channel);
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="panel">
      <h2>Add channel</h2>
      <p className="muted">
        Creates an isolated folder under <code>output/channels/&lt;CHANNEL&gt;/</code> with its own OAuth client,
        YouTube token, OpenRouter key, and optional env overrides. Existing channels stay untouched.
      </p>
      {error && <p className="badge badge--warn">{error}</p>}
      <div className="field-grid">
        <label className="field">
          Channel id
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            autoComplete="off"
            placeholder="KIDS"
          />
        </label>
      </div>
      <div className="row-actions">
        <button
          type="button"
          className="btn btn--primary"
          onClick={() => void create()}
          disabled={busy || !name.trim()}
        >
          Create channel
        </button>
      </div>
      {channel && (
        <div className="stack">
          <div className="row-actions">
            <strong>{channel}</strong>
            <span className={`badge ${clientSaved ? "badge--ok" : "badge--warn"}`}>
              Client {clientSaved ? "saved" : "needed"}
            </span>
            <span className={`badge ${tokenSaved ? "badge--ok" : "badge--warn"}`}>
              Token {tokenSaved ? "saved" : "needed"}
            </span>
            <span className={`badge ${orSaved ? "badge--ok" : ""}`}>
              OpenRouter {orSaved ? "saved" : "optional fallback"}
            </span>
          </div>
          <label className="field">
            Google OAuth client file (client_secrets.json)
            <input
              type="file"
              accept="application/json,.json"
              onChange={(e) => void uploadClient(e.target.files?.[0])}
            />
          </label>
          <div className="row-actions">
            <button
              type="button"
              className="btn btn--primary"
              onClick={() => void connect()}
              disabled={busy || !clientSaved}
            >
              Connect YouTube
            </button>
            {authUrl && (
              <a className="btn" href={authUrl} target="_blank" rel="noreferrer">
                Open Google login
              </a>
            )}
          </div>
          <label className="field">
            Redirected URL or code
            <input value={code} onChange={(e) => setCode(e.target.value)} autoComplete="off" />
          </label>
          <button
            type="button"
            className="btn"
            onClick={() => void complete()}
            disabled={busy || !code.trim()}
          >
            Finish YouTube login
          </button>
          <label className="field">
            Channel OpenRouter key (optional; overrides .env)
            <input
              type="password"
              value={openrouter}
              onChange={(e) => setOpenrouter(e.target.value)}
              autoComplete="off"
            />
          </label>
          <button
            type="button"
            className="btn"
            onClick={() => void saveOr()}
            disabled={busy || !openrouter.trim()}
          >
            Save OpenRouter key
          </button>
        </div>
      )}
    </div>
  );
}
