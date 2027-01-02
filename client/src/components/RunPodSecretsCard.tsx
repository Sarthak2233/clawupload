import { useCallback, useEffect, useState } from "react";
import { api, formatApiError, type ChannelCredentials } from "../api/client";
import { useToast } from "./Toast";

export function RunPodSecretsCard({ channel }: { channel: string }) {
  const { push } = useToast();
  const [creds, setCreds] = useState<ChannelCredentials | null>(null);
  const [rpKey, setRpKey] = useState("");
  const [endpoint, setEndpoint] = useState("");
  const [bucket, setBucket] = useState("");
  const [accessKey, setAccessKey] = useState("");
  const [secretKey, setSecretKey] = useState("");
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

  if (!channel) return null;

  const sourceBadge = (src?: string, label = "Unset") => {
    if (src === "channel") return <span className="badge badge--ok">Channel</span>;
    if (src === "env") return <span className="badge badge--info">.env Fallback</span>;
    return <span className="badge badge--warn">{label}</span>;
  };

  const saveRunPod = async () => {
    if (!rpKey.trim()) return;
    setBusy(true);
    try {
      setCreds(await api.saveChannelRunPod(channel, rpKey.trim()));
      setRpKey("");
      push(`RunPod API key saved for ${channel}`, "ok");
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const clearRunPod = async () => {
    setBusy(true);
    try {
      setCreds(await api.clearChannelRunPod(channel));
      push(`${channel} reverted to global .env RUNPOD_API_KEY`, "ok");
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const saveR2 = async () => {
    setBusy(true);
    try {
      setCreds(
        await api.saveChannelR2(channel, {
          endpoint: endpoint.trim(),
          bucket: bucket.trim(),
          access_key_id: accessKey.trim(),
          secret_access_key: secretKey.trim(),
        }),
      );
      setEndpoint("");
      setBucket("");
      setAccessKey("");
      setSecretKey("");
      push(`Cloudflare R2 credentials saved for ${channel}`, "ok");
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const clearR2 = async () => {
    setBusy(true);
    try {
      setCreds(await api.clearChannelR2(channel));
      push(`${channel} reverted to global .env R2 credentials`, "ok");
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="panel stack">
      <div className="panel__head">
        <div>
          <h2>RunPod &amp; Cloudflare R2 ({channel})</h2>
          <p className="muted">
            Optional per-channel override stored in{" "}
            <code>output/channels/{channel}/runpod_r2.json</code> (<code>0600</code>). Falls back to
            global <code>.env</code> when unset.
          </p>
        </div>
        <div className="row-actions">
          <span>RunPod: {sourceBadge(creds?.runpod_source)}</span>
          <span>
            R2: {sourceBadge(creds?.r2_source)}
            {creds?.r2_bucket ? <code className="mono"> {creds.r2_bucket}</code> : null}
          </span>
        </div>
      </div>

      {error && (
        <p className="badge badge--err badge--wrap" role="alert">
          {error}
        </p>
      )}

      <div className="field-grid">
        <label className="field">
          RunPod API Key (write-only)
          <input
            type="password"
            value={rpKey}
            onChange={(e) => setRpKey(e.target.value)}
            placeholder="rpa_…"
            autoComplete="off"
          />
        </label>
      </div>
      <div className="row-actions">
        <button
          type="button"
          className="btn btn--primary btn--sm"
          disabled={busy || !rpKey.trim()}
          onClick={() => void saveRunPod()}
        >
          Save RunPod Key
        </button>
        {creds?.runpod_source === "channel" && (
          <button
            type="button"
            className="btn btn--sm btn--ghost"
            disabled={busy}
            onClick={() => void clearRunPod()}
          >
            Use .env Default
          </button>
        )}
      </div>

      <hr className="divider" />

      <div className="field-grid">
        <label className="field">
          R2 Endpoint URL
          <input
            type="url"
            value={endpoint}
            onChange={(e) => setEndpoint(e.target.value)}
            placeholder="https://<account>.r2.cloudflarestorage.com"
            autoComplete="off"
          />
        </label>
        <label className="field">
          R2 Bucket Name
          <input
            type="text"
            value={bucket}
            onChange={(e) => setBucket(e.target.value)}
            placeholder={creds?.r2_bucket || "clawupload-transit"}
            autoComplete="off"
          />
        </label>
        <label className="field">
          R2 Access Key ID
          <input
            type="password"
            value={accessKey}
            onChange={(e) => setAccessKey(e.target.value)}
            autoComplete="off"
          />
        </label>
        <label className="field">
          R2 Secret Access Key
          <input
            type="password"
            value={secretKey}
            onChange={(e) => setSecretKey(e.target.value)}
            autoComplete="off"
          />
        </label>
      </div>
      <div className="row-actions">
        <button
          type="button"
          className="btn btn--primary btn--sm"
          disabled={busy || !endpoint.trim() || !bucket.trim() || !accessKey.trim() || !secretKey.trim()}
          onClick={() => void saveR2()}
        >
          Save R2 Credentials
        </button>
        {creds?.r2_source === "channel" && (
          <button
            type="button"
            className="btn btn--sm btn--ghost"
            disabled={busy}
            onClick={() => void clearR2()}
          >
            Use .env Default
          </button>
        )}
      </div>
    </div>
  );
}
