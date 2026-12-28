import { useCallback, useEffect, useState } from "react";
import { api, formatApiError, type ChannelCredentials } from "../api/client";
import { ConfirmDialog } from "./ConfirmDialog";
import { useToast } from "./Toast";

export function YoutubeConnectPanel({ channel }: { channel: string }) {
  const { push } = useToast();
  const [creds, setCreds] = useState<ChannelCredentials | null>(null);
  const [openrouter, setOpenrouter] = useState("");
  const [authUrl, setAuthUrl] = useState<string | null>(null);
  const [oauthState, setOauthState] = useState<string | undefined>();
  const [code, setCode] = useState("");
  const [envKey, setEnvKey] = useState("");
  const [envVal, setEnvVal] = useState("");
  const [deleteKey, setDeleteKey] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!channel) return;
    try {
      setCreds(await api.channelCredentials(channel));
      setError(null);
    } catch (e) {
      setError(formatApiError(e));
    }
  }, [channel]);

  useEffect(() => {
    void load();
  }, [load]);

  const uploadClient = async (file: File | undefined) => {
    if (!file || !channel) return;
    setBusy(true);
    try {
      const parsed = JSON.parse(await file.text()) as Record<string, unknown>;
      setCreds(await api.uploadOauthClient(channel, parsed));
      push(`Google client file saved for ${channel}`, "ok");
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const saveOpenRouter = async () => {
    if (!channel || !openrouter.trim()) return;
    setBusy(true);
    try {
      setCreds(await api.saveChannelOpenRouter(channel, openrouter.trim()));
      setOpenrouter("");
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
      push("Open Google login link, then paste the redirected URL or code", "info");
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const complete = async () => {
    if (!channel || !code.trim()) return;
    setBusy(true);
    try {
      setCreds(await api.completeYoutube(channel, code, oauthState));
      setCode("");
      setAuthUrl(null);
      push(`YouTube token saved for ${channel}`, "ok");
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const saveEnv = async () => {
    if (!channel || !envKey.trim() || !envVal.trim()) return;
    setBusy(true);
    try {
      setCreds(await api.putChannelEnv(channel, { [envKey.trim().toUpperCase()]: envVal.trim() }));
      setEnvKey("");
      setEnvVal("");
      push("Channel env override saved", "ok");
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const confirmDeleteEnv = async () => {
    if (!channel || !deleteKey) return;
    setBusy(true);
    try {
      setCreds(await api.deleteChannelEnv(channel, deleteKey));
      push(`Removed ${deleteKey} from ${channel}`, "ok");
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setDeleteKey(null);
      setBusy(false);
    }
  };

  if (!channel) {
    return (
      <div className="panel">
        <p className="muted">Select or create a channel first to manage its credentials.</p>
      </div>
    );
  }

  return (
    <div className="panel">
      <div className="panel__head">
        <div>
          <h2>Folder credentials · {channel}</h2>
          <p className="muted">
            Stored in <code>output/channels/{channel}/</code>. Raw secrets are never returned by the API.
          </p>
        </div>
      </div>
      {error && <p className="badge badge--warn">{error}</p>}
      <div className="row-actions">
        <span className={`badge ${creds?.oauth_client_present ? "badge--ok" : "badge--warn"}`}>
          Client {creds?.oauth_client_present ? "saved" : "needed"}
        </span>
        <span className={`badge ${creds?.youtube_token_present ? "badge--ok" : "badge--warn"}`}>
          Token {creds?.youtube_token_present ? "saved" : "needed"}
        </span>
        <span className={`badge ${creds?.youtube_refreshable ? "badge--ok" : "badge--warn"}`}>
          Refresh {creds?.youtube_refreshable ? "yes" : "no"}
        </span>
        <span className={`badge ${creds?.openrouter_present ? "badge--ok" : "badge--warn"}`}>
          OpenRouter {creds?.openrouter_present ? "saved" : "needed"}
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
          disabled={busy || !creds?.oauth_client_present}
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
      <div className="row-actions">
        <button
          type="button"
          className="btn"
          onClick={() => void complete()}
          disabled={busy || !code.trim()}
        >
          Finish YouTube login
        </button>
      </div>

      <label className="field">
        OpenRouter API key
        <input
          type="password"
          value={openrouter}
          onChange={(e) => setOpenrouter(e.target.value)}
          autoComplete="off"
        />
      </label>
      <div className="row-actions">
        <button
          type="button"
          className="btn"
          onClick={() => void saveOpenRouter()}
          disabled={busy || !openrouter.trim()}
        >
          Save OpenRouter key
        </button>
      </div>

      <details className="disclosure">
        <summary>
          Channel env overrides (env.json · {creds?.env_keys?.length ?? 0})
        </summary>
        <div className="disclosure__body">
          <p className="hint">
            Optional per-channel environment variables injected into isolated worker runs (values are write-only).
          </p>
          {(creds?.env_keys?.length ?? 0) > 0 ? (
            <ul className="topic-list">
              {creds?.env_keys?.map((k) => (
                <li key={k}>
                  <code>{k}</code>
                  <button
                    type="button"
                    className="btn btn--sm btn--danger"
                    disabled={busy}
                    onClick={() => setDeleteKey(k)}
                  >
                    Remove
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted">No custom env overrides for {channel}.</p>
          )}
          <div className="field-grid">
            <label className="field">
              Key (UPPER_SNAKE_CASE)
              <input
                value={envKey}
                onChange={(e) => setEnvKey(e.target.value)}
                placeholder="CUSTOM_MODEL_KEY"
                spellCheck={false}
              />
            </label>
            <label className="field">
              Value
              <input
                type="password"
                value={envVal}
                onChange={(e) => setEnvVal(e.target.value)}
                autoComplete="off"
              />
            </label>
          </div>
          <div className="row-actions">
            <button
              type="button"
              className="btn"
              disabled={busy || !envKey.trim() || !envVal.trim()}
              onClick={() => void saveEnv()}
            >
              Add / update override
            </button>
          </div>
        </div>
      </details>

      <ConfirmDialog
        open={Boolean(deleteKey)}
        title={`Remove ${deleteKey}?`}
        body={`Deletes ${deleteKey} from ${channel}'s env.json.`}
        confirmLabel="Remove key"
        destructive
        onCancel={() => setDeleteKey(null)}
        onConfirm={() => void confirmDeleteEnv()}
      />
    </div>
  );
}
