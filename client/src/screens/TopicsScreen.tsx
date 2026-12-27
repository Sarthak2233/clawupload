import { useState } from "react";
import { api, ApiError } from "../api/client";

export function TopicsScreen() {
  const [channel, setChannel] = useState("GENERAL");
  const [pending, setPending] = useState<string[]>([]);
  const [exhausted, setExhausted] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setError(null);
    try {
      const data = await api.topics(channel);
      setPending(data.pending);
      setExhausted(data.exhausted);
    } catch (e) {
      setError(e instanceof ApiError ? JSON.stringify(e.body) : String(e));
    }
  };

  return (
    <section className="panel" aria-labelledby="topics-heading">
      <h1 id="topics-heading">Topic audit</h1>
      <label className="field">
        Channel
        <input value={channel} onChange={(e) => setChannel(e.target.value)} />
      </label>
      <button type="button" className="btn btn--primary" onClick={() => void load()}>
        Load queue
      </button>
      {error && <p className="badge badge--warn">{error}</p>}
      {exhausted && <p className="badge badge--warn">Exhausted</p>}
      <ul>
        {pending.map((t) => (
          <li key={t}>{t}</li>
        ))}
      </ul>
    </section>
  );
}