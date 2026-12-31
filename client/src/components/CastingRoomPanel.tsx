import { useCallback, useEffect, useState } from "react";
import {
  api,
  formatApiError,
  type CastingLedgerEvent,
  type CastingMessage,
  type CastingProposal,
  type PlotMandate,
} from "../api/client";
import { useToast } from "./Toast";

type CharacterItem = {
  id: string;
  display_name: string;
  role?: string;
  cast_status?: string;
  authority?: string;
  pinned?: boolean;
  canon_approval_status?: "pending" | "approved" | "rejected";
  reference_images: string[];
};

type Props = {
  universe: string;
  autoCastPolicy: "confirm_all" | "auto_minor_only" | "auto_all";
  characters: CharacterItem[];
  onRefreshUniverse: () => Promise<void>;
};

export function CastingRoomPanel({
  universe,
  autoCastPolicy,
  characters,
  onRefreshUniverse,
}: Props) {
  const { push } = useToast();
  const [policy, setPolicy] = useState<"confirm_all" | "auto_minor_only" | "auto_all">(autoCastPolicy);
  const [messages, setMessages] = useState<CastingMessage[]>([]);
  const [input, setInput] = useState("");
  const [genAssets, setGenAssets] = useState(false);
  const [mandates, setMandates] = useState<PlotMandate[]>([]);
  const [plotText, setPlotText] = useState("");
  const [plotScope, setPlotScope] = useState("next_episode");
  const [ledger, setLedger] = useState<CastingLedgerEvent[]>([]);
  const [previews, setPreviews] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setPolicy(autoCastPolicy);
  }, [autoCastPolicy]);

  const loadRoom = useCallback(async () => {
    if (!universe) return;
    try {
      const [sess, led, pm] = await Promise.all([
        api.getCastingSession(universe, "default"),
        api.getCastingLedger(universe),
        api.listPlotMandates(universe),
      ]);
      setMessages(sess.messages || []);
      setLedger(led.events || []);
      setMandates(pm.mandates || []);
    } catch (e) {
      setError(formatApiError(e));
    }
  }, [universe]);

  useEffect(() => {
    void loadRoom();
  }, [loadRoom]);

  useEffect(() => {
    let active = true;
    const urls: string[] = [];
    const loadImgs = async () => {
      const next: Record<string, string> = {};
      for (const c of characters) {
        const first = c.reference_images[0];
        if (!first) continue;
        const fname = first.split("/").pop() || "";
        if (!fname) continue;
        try {
          const url = await api.fetchCharacterAssetBlob(universe, c.id, fname);
          if (!active) {
            URL.revokeObjectURL(url);
            return;
          }
          urls.push(url);
          next[c.id] = url;
        } catch {
          // Preview optional
        }
      }
      if (active) setPreviews(next);
    };
    void loadImgs();
    return () => {
      active = false;
      for (const u of urls) URL.revokeObjectURL(u);
    };
  }, [universe, characters]);

  const savePolicy = async (next: "confirm_all" | "auto_minor_only" | "auto_all") => {
    setPolicy(next);
    try {
      await api.setAutoCastPolicy(universe, next);
      push(`Auto-cast policy: ${next}`, "ok");
      await onRefreshUniverse();
    } catch (e) {
      setError(formatApiError(e));
    }
  };

  const send = async () => {
    if (!input.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const res = await api.sendCastingMessage(universe, "default", input.trim());
      setMessages(res.messages);
      setInput("");
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const lock = async (proposal: CastingProposal) => {
    setBusy(true);
    setError(null);
    try {
      const res = await api.lockCastingProposal(universe, proposal, genAssets);
      push(`Locked ${res.action} -> ${res.target_id}`, "ok");
      await Promise.all([loadRoom(), onRefreshUniverse()]);
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const approveModel = async (charId: string, approved: boolean) => {
    setBusy(true);
    try {
      await api.approveCharacterModel(universe, charId, approved, approved ? "Approved in Casting Room" : "Rejected; regenerate");
      push(`${charId} model ${approved ? "approved" : "rejected"}`, approved ? "ok" : "info");
      await Promise.all([loadRoom(), onRefreshUniverse()]);
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const togglePin = async (c: CharacterItem) => {
    setBusy(true);
    try {
      await api.updateCharacterLifecycle(universe, c.id, { pinned: !c.pinned });
      await onRefreshUniverse();
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const addMandate = async () => {
    if (!plotText.trim()) return;
    setBusy(true);
    try {
      const res = await api.addPlotMandate(universe, plotText.trim(), plotScope);
      setMandates(res.mandates);
      setPlotText("");
      push("Plot mandate injected", "ok");
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const setMandateStatus = async (id: string, status: "active" | "fulfilled" | "archived") => {
    setBusy(true);
    try {
      const res = await api.updatePlotMandate(universe, id, status);
      setMandates(res.mandates);
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="stack">
      {error && <p className="badge badge--warn">{error}</p>}

      <div className="panel">
        <div className="panel__head">
          <div>
            <h2>Casting &amp; Story Room ({universe})</h2>
            <p className="muted">
              Turn-based REST chat (safe on phone &amp; Tailscale). Chat never writes files until you lock a proposal.
            </p>
          </div>
          <label className="field" style={{ minWidth: "190px" }}>
            Auto-cast policy
            <select
              value={policy}
              onChange={(e) =>
                void savePolicy(e.target.value as "confirm_all" | "auto_minor_only" | "auto_all")
              }
            >
              <option value="confirm_all">Confirm all (safest)</option>
              <option value="auto_minor_only">Auto minor roles only</option>
              <option value="auto_all">Auto all ai_auto cast</option>
            </select>
          </label>
        </div>

        <div className="stack" style={{ maxHeight: "280px", overflowY: "auto" }}>
          {messages.length === 0 && (
            <p className="muted">
              Ask to introduce a new character, change an outfit, retire an arc, or add a plot twist.
            </p>
          )}
          {messages.map((m, idx) => (
            <div key={idx} className="metric">
              <span className="hint">{m.role === "user" ? "You" : "Casting Director"}</span>
              <p>{m.content}</p>
              {Array.isArray(m.proposals) && m.proposals.length > 0 && (
                <div className="stack" style={{ marginTop: "var(--space-2)" }}>
                  {m.proposals.map((p, pidx) => (
                    <div key={pidx} className="panel" style={{ padding: "var(--space-3)" }}>
                      <div className="row-actions">
                        <span className="badge badge--info">{p.action}</span>
                        <strong>{p.display_name || p.target_id || p.summary?.slice(0, 40)}</strong>
                        {p.role && <span className="badge">{p.role}</span>}
                        {p.cast_status && <span className="badge">{p.cast_status}</span>}
                      </div>
                      {p.immutable_traits && <p className="hint">{p.immutable_traits}</p>}
                      {p.summary && <p className="hint">{p.summary}</p>}
                      {p.voice_profile && <p className="hint">Voice: {p.voice_profile}</p>}
                      <div className="row-actions">
                        <button
                          type="button"
                          className="btn btn--sm btn--primary"
                          disabled={busy}
                          onClick={() => void lock(p)}
                        >
                          Lock &amp; Inject
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>

        <label className="row-actions" style={{ cursor: "pointer" }}>
          <input
            type="checkbox"
            checked={genAssets}
            onChange={(e) => setGenAssets(e.target.checked)}
          />
          <span className="hint">Also generate Canon Pack &amp; Voice Seed on Lock (uses Colab / API)</span>
        </label>
        <div className="row-actions">
          <input
            style={{ flex: 1 }}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="e.g. Introduce a rival detective in Episode 2 who turns ally..."
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                void send();
              }
            }}
          />
          <button
            type="button"
            className="btn btn--primary"
            disabled={busy || !input.trim()}
            onClick={() => void send()}
          >
            Send
          </button>
        </div>
      </div>

      <div className="panel">
        <h2>Character Model Approvals &amp; Lifecycle</h2>
        {characters.length === 0 && <p className="muted">No characters in universe yet.</p>}
        <ul className="topic-list">
          {characters.map((c) => (
            <li key={c.id}>
              <div className="row-actions">
                {previews[c.id] && (
                  <img
                    src={previews[c.id]}
                    alt={`${c.display_name} canon portrait`}
                    style={{
                      width: "48px",
                      height: "48px",
                      objectFit: "cover",
                      borderRadius: "var(--radius-sm)",
                      border: "1px solid var(--border-color)",
                    }}
                  />
                )}
                <div>
                  <strong>{c.display_name}</strong>
                  <div className="row-actions">
                    <span className="badge">{c.role ?? "recurring"}</span>
                    <span className="badge">{c.cast_status ?? "active"}</span>
                    <span className="badge">{c.authority ?? "creator"}</span>
                    <span
                      className={`badge ${
                        c.canon_approval_status === "approved"
                          ? "badge--ok"
                          : c.canon_approval_status === "rejected"
                            ? "badge--warn"
                            : "badge--info"
                      }`}
                    >
                      model: {c.canon_approval_status ?? "pending"}
                    </span>
                  </div>
                </div>
              </div>
              <div className="row-actions">
                <button
                  type="button"
                  className="btn btn--sm btn--primary"
                  disabled={busy}
                  onClick={() => void approveModel(c.id, true)}
                >
                  Approve model
                </button>
                <button
                  type="button"
                  className="btn btn--sm btn--danger"
                  disabled={busy}
                  onClick={() => void approveModel(c.id, false)}
                >
                  Reject
                </button>
                <button
                  type="button"
                  className="btn btn--sm btn--ghost"
                  disabled={busy}
                  onClick={() => void togglePin(c)}
                >
                  {c.pinned ? "Unpin" : "Pin"}
                </button>
              </div>
            </li>
          ))}
        </ul>
      </div>

      <div className="panel">
        <h2>Plot Mandates (User Story Injects)</h2>
        <div className="row-actions">
          <input
            style={{ flex: 1 }}
            value={plotText}
            onChange={(e) => setPlotText(e.target.value)}
            placeholder="e.g. Blackout hits the city at the end of Act 1..."
          />
          <select value={plotScope} onChange={(e) => setPlotScope(e.target.value)}>
            <option value="next_episode">Next episode</option>
            <option value="series_arc">Series arc</option>
            <option value="universe">Universe rule</option>
          </select>
          <button
            type="button"
            className="btn btn--primary"
            disabled={busy || !plotText.trim()}
            onClick={() => void addMandate()}
          >
            Inject plot
          </button>
        </div>
        {mandates.length === 0 ? (
          <p className="muted">No plot mandates yet.</p>
        ) : (
          <ul className="topic-list">
            {mandates.map((m) => (
              <li key={m.id}>
                <span>
                  <span className="badge badge--info">{m.scope}</span> {m.summary}
                </span>
                <div className="row-actions">
                  <span className="badge">{m.status}</span>
                  {m.status === "active" && (
                    <button
                      type="button"
                      className="btn btn--sm btn--ghost"
                      disabled={busy}
                      onClick={() => void setMandateStatus(m.id, "fulfilled")}
                    >
                      Mark done
                    </button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>

      {ledger.length > 0 && (
        <details className="disclosure">
          <summary>Casting &amp; Story Ledger ({ledger.length})</summary>
          <div className="disclosure__body">
            <ul className="inline-list muted">
              {ledger.slice(-15).reverse().map((ev) => (
                <li key={ev.event_id}>
                  <strong>{ev.action}</strong> · {ev.target_id} · by {ev.locked_by}
                  {ev.cast_status ? ` → ${ev.cast_status}` : ""}
                  {ev.note ? ` (${ev.note})` : ""}
                </li>
              ))}
            </ul>
          </div>
        </details>
      )}
    </div>
  );
}
