import { useState } from "react";
import { Lock } from "lucide-react";
import { api, ApiError, formatApiError } from "../api/client";
import { getApiBase, getBearerToken, isSameOriginApi, setApiBase, setBearerToken } from "../api/settings";

export function SignInScreen({ onSignedIn }: { onSignedIn: () => void }) {
  const sameOrigin = isSameOriginApi();
  const [base, setBase] = useState(sameOrigin ? window.location.origin : getApiBase());
  const [token, setToken] = useState(getBearerToken());
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const signIn = async () => {
    setBusy(true);
    setError(null);
    setApiBase(sameOrigin ? window.location.origin : base);
    setBearerToken(token);
    try {
      await api.channels();
      onSignedIn();
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) {
        const detail =
          e.body && typeof e.body === "object" && "detail" in (e.body as object)
            ? String((e.body as { detail: unknown }).detail)
            : "";
        if (detail && detail !== "invalid or missing bearer token") {
          setError(detail);
        } else {
          setError("That bearer password was not accepted. Check CONTROL_API_BEARER_TOKEN in your .env file.");
        }
      } else {
        setError(formatApiError(e));
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="signin">
      <section className="signin__shell" aria-labelledby="signin-heading">
        <div className="signin__brand">
          <img
            src="/app/brand/clawupload-mark-full.svg"
            alt="ClawUpload arcade claw holding a vermilion play tile"
            width={180}
            height={216}
            className="signin__stamp"
          />
          <p className="muted">
            Self-hosted Shorts, educational Long-form, and AI cinema studio over Tailscale.
          </p>
        </div>

        <form
          className="signin__card"
          onSubmit={(e) => {
            e.preventDefault();
            if (token && !busy) void signIn();
          }}
        >
          <div className="stack-xs">
            <h1 id="signin-heading">Unlock Studio</h1>
            <p className="muted">Enter your Control API bearer password to continue.</p>
          </div>

          {!sameOrigin && (
            <label className="field">
              Studio URL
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
            Bearer password
            <input
              type="password"
              name="bearerToken"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              placeholder="Paste CONTROL_API_BEARER_TOKEN…"
              autoComplete="current-password"
              spellCheck={false}
            />
          </label>

          {error && (
            <p className="badge badge--err badge--wrap" role="alert">
              {error}
            </p>
          )}

          <button
            type="submit"
            className="btn btn--primary btn--full"
            disabled={busy || !token}
          >
            <Lock size={16} aria-hidden="true" />
            <span>{busy ? "Unlocking…" : "Unlock Studio"}</span>
          </button>
          <p className="hint">
            Stored only in this browser session header; never placed in URLs or logs.
          </p>
        </form>
      </section>
    </main>
  );
}
