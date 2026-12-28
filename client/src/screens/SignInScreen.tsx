import { useState } from "react";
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
          setError("That bearer password was not accepted.");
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
      <section className="panel signin__card" aria-labelledby="signin-heading">
        <h1 id="signin-heading">Sign in</h1>
        <p className="muted">Enter the studio bearer password to open the dashboard.</p>
        {!sameOrigin && (
          <label className="field">
            Studio URL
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
            autoComplete="current-password"
          />
        </label>
        {error && <p className="badge badge--warn">{error}</p>}
        <button
          type="button"
          className="btn btn--primary"
          onClick={() => void signIn()}
          disabled={busy || !token}
        >
          {busy ? "Signing in…" : "Sign in"}
        </button>
      </section>
    </main>
  );
}
