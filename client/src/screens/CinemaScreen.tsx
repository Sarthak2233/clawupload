import { useState } from "react";
import { api, ApiError } from "../api/client";

const STAGES = ["Story", "CanonRefs", "Board", "Picture"] as const;

export function CinemaScreen() {
  const [universe, setUniverse] = useState("");
  const [runId, setRunId] = useState("");
  const [stage, setStage] = useState<(typeof STAGES)[number]>("Story");
  const [note, setNote] = useState("");
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);

  const approve = async () => {
    setError(null);
    try {
      const res = await api.approveMovie(universe, runId, stage, note);
      setResult(res.approvals);
    } catch (e) {
      setError(e instanceof ApiError ? JSON.stringify(e.body) : String(e));
    }
  };

  return (
    <section className="panel" aria-labelledby="cinema-heading">
      <h1 id="cinema-heading">Cinema approvals</h1>
      <p className="muted">Approve Story before render when script approval is required (M6).</p>
      <label className="field">
        Universe id
        <input value={universe} onChange={(e) => setUniverse(e.target.value)} />
      </label>
      <label className="field">
        Run id
        <input value={runId} onChange={(e) => setRunId(e.target.value)} />
      </label>
      <label className="field">
        Stage
        <select value={stage} onChange={(e) => setStage(e.target.value as (typeof STAGES)[number])}>
          {STAGES.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
      </label>
      <label className="field">
        Note
        <textarea value={note} onChange={(e) => setNote(e.target.value)} rows={2} />
      </label>
      <button type="button" className="btn btn--primary" onClick={() => void approve()}>
        Approve stage
      </button>
      {error && <p className="badge badge--warn">{error}</p>}
      {result && (
        <pre style={{ fontSize: "0.8rem" }}>{JSON.stringify(result, null, 2)}</pre>
      )}
    </section>
  );
}