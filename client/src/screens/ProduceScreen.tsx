import { useState } from "react";
import { api, ApiError } from "../api/client";

export function ProduceScreen() {
  const [channel, setChannel] = useState("GENERAL");
  const [topic, setTopic] = useState("");
  const [runId, setRunId] = useState<string | null>(null);
  const [runState, setRunState] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);

  const start = async () => {
    setError(null);
    try {
      const res = await api.startShortsRun(channel, topic || undefined);
      const id = String(res.run_id ?? "");
      setRunId(id);
      setRunState(res);
    } catch (e) {
      setError(e instanceof ApiError ? JSON.stringify(e.body) : String(e));
    }
  };

  const poll = async () => {
    if (!runId) return;
    setError(null);
    try {
      setRunState(await api.getRun(runId));
    } catch (e) {
      setError(e instanceof ApiError ? JSON.stringify(e.body) : String(e));
    }
  };

  return (
    <section className="panel" aria-labelledby="produce-heading">
      <h1 id="produce-heading">Produce Shorts</h1>
      <label className="field">
        Channel
        <input value={channel} onChange={(e) => setChannel(e.target.value)} />
      </label>
      <label className="field">
        Topic override (optional)
        <input value={topic} onChange={(e) => setTopic(e.target.value)} />
      </label>
      <button type="button" className="btn btn--primary" onClick={() => void start()}>
        Start run
      </button>
      {runId && (
        <button type="button" className="btn" onClick={() => void poll()}>
          Poll {runId}
        </button>
      )}
      {error && <p className="badge badge--warn">{error}</p>}
      {runState && (
        <pre style={{ fontSize: "0.8rem" }}>{JSON.stringify(runState, null, 2)}</pre>
      )}
    </section>
  );
}