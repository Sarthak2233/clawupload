import { useCallback, useEffect, useState } from "react";
import { Check, Lock, Pin, Send, UserRound, X } from "lucide-react";
import {
  api,
  formatApiError,
  type CastingLedgerEvent,
  type CastingMessage,
  type CastingProposal,
  type PlotMandate,
} from "../api/client";
import type { AutoCastPolicy } from "./statusHelpers";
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
  autoCastPolicy: AutoCastPolicy;
  characters: CharacterItem[];
  previews: Record<string, string>;
  onRefreshUniverse: () => Promise<void>;
  onApproveModel: (charId: string, approved: boolean) => Promise<void>;
  onTogglePin: (charId: string, currentPinned: boolean) => Promise<void>;
  onJumpToCast: () => void;
};

export function CastingRoomPanel({
  universe,
  autoCastPolicy,
  characters,
  previews,
  onRefreshUniverse,
  onApproveModel,
  onTogglePin,
  onJumpToCast,
}: Props) {
  const { push } = useToast();
  const [policy, setPolicy] = useState<AutoCastPolicy>(autoCastPolicy);
  const [messages, setMessages] = useState<CastingMessage[]>([]);
  const [input, setInput] = useState("");
  const [genAssets, setGenAssets] = useState(false);
  const [mandates, setMandates] = useState<PlotMandate[]>([]);
  const [plotText, setPlotText] = useState("");
  const [plotScope, setPlotScope] = useState("next_episode");
  const [ledger, setLedger] = useState<CastingLedgerEvent[]>([]);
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

  const savePolicy = async (next: AutoCastPolicy) => {
    setPolicy(next);
    try {
      await api.setAutoCastPolicy(universe, next);
      push(`Auto-cast policy set to ${next}`, "ok");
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
      push(`Locked ${res.action} → ${res.target_id}`, "ok");
      await Promise.all([loadRoom(), onRefreshUniverse()]);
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
      {error && (
        <p className="badge badge--err badge--wrap" role="alert">
          {error}
        </p>
      )}

      <div className="panel">
        <div className="panel__head">
          <div>
            <h2>Casting Room · {universe}</h2>
            <p className="muted">
              Read-only chat until you press <strong>Lock &amp; Inject</strong>. Safe over phone
              and Tailscale with turn-based REST requests.
            </p>
          </div>
          <label className="field min-w-select">
            Auto-cast policy
            <select
              value={policy}
              onChange={(e) => void savePolicy(e.target.value as AutoCastPolicy)}
            >
              <option value="confirm_all">Confirm all (safest)</option>
              <option value="auto_minor_only">Auto minor roles only</option>
              <option value="auto_all">Auto all ai_auto cast</option>
            </select>
          </label>
        </div>

        <div className="chat-thread" role="log" aria-live="polite" aria-label="Casting Director chat">
          {messages.length === 0 ? (
            <div className="empty-state">
              <p className="muted">
                Propose a new character, change an outfit, soft-retire a cast member, or inject a
                plot twist. Nothing changes on disk until you lock a proposal.
              </p>
            </div>
          ) : (
            messages.map((m, idx) => {
              const isUser = m.role === "user";
              return (
                <div
                  key={idx}
                  className={`chat-bubble ${isUser ? "chat-bubble--user" : "chat-bubble--assistant"}`}
                >
                  <span className="chat-bubble__meta">
                    {isUser ? "You" : "Casting Director"}
                  </span>
                  <p>{m.content}</p>
                  {Array.isArray(m.proposals) && m.proposals.length > 0 && (
                    <div className="stack-sm mt-2">
                      {m.proposals.map((p, pidx) => (
                        <div key={pidx} className="panel panel--inset stack-xs">
                          <div className="row-actions">
                            <span className="badge badge--brand">{p.action}</span>
                            <strong>{p.display_name || p.target_id || p.summary?.slice(0, 48)}</strong>
                            {p.role && <span className="badge">{p.role}</span>}
                            {p.cast_status && <span className="badge">{p.cast_status}</span>}
                          </div>
                          {p.immutable_traits && <p className="hint">{p.immutable_traits}</p>}
                          {p.summary && <p className="hint">{p.summary}</p>}
                          {p.voice_profile && <p className="hint">Voice: {p.voice_profile}</p>}
                          <div className="row-actions mt-2">
                            <button
                              type="button"
                              className="btn btn--sm btn--primary"
                              disabled={busy}
                              onClick={() => void lock(p)}
                            >
                              <Lock size={14} aria-hidden="true" />
                              <span>Lock &amp; Inject</span>
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>

        <label className="checkbox-row">
          <input
            type="checkbox"
            checked={genAssets}
            onChange={(e) => setGenAssets(e.target.checked)}
          />
          <span>Also generate Canon Pack &amp; Voice Seed on Lock (uses Colab or OpenRouter)</span>
        </label>

        <form
          className="row-actions"
          onSubmit={(e) => {
            e.preventDefault();
            void send();
          }}
        >
          <label className="field field--grow">
            <span className="visually-hidden">Message to Casting Director</span>
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="e.g. Introduce a rival detective in Episode 2 who turns ally…"
            />
          </label>
          <button
            type="submit"
            className="btn btn--primary"
            disabled={busy || !input.trim()}
          >
            <Send size={15} aria-hidden="true" />
            <span>{busy ? "Sending…" : "Send"}</span>
          </button>
        </form>
      </div>

      <div className="panel">
        <div className="panel__head">
          <h2>Character Model Approvals &amp; Lifecycle</h2>
          <button type="button" className="btn btn--sm btn--ghost" onClick={onJumpToCast}>
            Full Portrait Grid
          </button>
        </div>
        {characters.length === 0 ? (
          <p className="muted">No characters in this universe yet.</p>
        ) : (
          <ul className="topic-list">
            {characters.map((c) => (
              <li key={c.id}>
                <div className="row-actions">
                  {previews[c.id] ? (
                    <img
                      src={previews[c.id]}
                      alt={`${c.display_name} canon portrait`}
                      width={48}
                      height={60}
                      className="chat-avatar"
                    />
                  ) : (
                    <div className="chat-avatar chat-avatar--empty" aria-hidden="true">
                      <UserRound size={18} />
                    </div>
                  )}
                  <div className="stack-xs">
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
                              ? "badge--err"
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
                    onClick={async () => {
                      await onApproveModel(c.id, true);
                      await loadRoom();
                    }}
                  >
                    <Check size={14} aria-hidden="true" />
                    <span>Approve</span>
                  </button>
                  <button
                    type="button"
                    className="btn btn--sm btn--danger"
                    disabled={busy}
                    onClick={async () => {
                      await onApproveModel(c.id, false);
                      await loadRoom();
                    }}
                  >
                    <X size={14} aria-hidden="true" />
                    <span>Reject</span>
                  </button>
                  <button
                    type="button"
                    className="btn btn--sm btn--ghost"
                    disabled={busy}
                    onClick={() => void onTogglePin(c.id, Boolean(c.pinned))}
                  >
                    <Pin size={14} aria-hidden="true" />
                    <span>{c.pinned ? "Unpin" : "Pin"}</span>
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="panel">
        <h2>Plot Mandates (User Story Injects)</h2>
        <p className="muted">
          Locked plot twists the Screenwriter must weave into upcoming episodes.
        </p>
        <form
          className="row-actions"
          onSubmit={(e) => {
            e.preventDefault();
            void addMandate();
          }}
        >
          <label className="field field--grow">
            <span className="visually-hidden">Plot mandate summary</span>
            <input
              value={plotText}
              onChange={(e) => setPlotText(e.target.value)}
              placeholder="e.g. Blackout hits the city at the end of Act 1…"
            />
          </label>
          <label className="field">
            <span className="visually-hidden">Mandate scope</span>
            <select
              className="inline-select"
              value={plotScope}
              onChange={(e) => setPlotScope(e.target.value)}
            >
              <option value="next_episode">Next episode</option>
              <option value="series_arc">Series arc</option>
              <option value="universe">Universe rule</option>
            </select>
          </label>
          <button
            type="submit"
            className="btn btn--primary"
            disabled={busy || !plotText.trim()}
          >
            Inject Plot
          </button>
        </form>
        {mandates.length === 0 ? (
          <p className="muted">No plot mandates yet.</p>
        ) : (
          <ul className="topic-list">
            {mandates.map((m) => (
              <li key={m.id}>
                <span className="topic-list__text">
                  <span className="badge badge--info">{m.scope}</span> {m.summary}
                </span>
                <div className="row-actions">
                  <span className="badge">{m.status}</span>
                  {m.status === "active" && (
                    <>
                      <button
                        type="button"
                        className="btn btn--sm"
                        disabled={busy}
                        onClick={() => void setMandateStatus(m.id, "fulfilled")}
                      >
                        Mark Done
                      </button>
                      <button
                        type="button"
                        className="btn btn--sm btn--ghost"
                        disabled={busy}
                        onClick={() => void setMandateStatus(m.id, "archived")}
                      >
                        Archive
                      </button>
                    </>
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
              {ledger
                .slice(-15)
                .reverse()
                .map((ev) => (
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
