import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Plus, Sparkles, Trash2 } from "lucide-react";
import { api, formatApiError, type LongTopicAudit, type TopicAudit, type TopicRow } from "../api/client";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { SegmentedControl } from "../components/SegmentedControl";
import { useToast } from "../components/Toast";
import { useChannel } from "../state/channel";

type ViewTab = "shorts" | "long" | "curator";

export function TopicsScreen() {
  const { active } = useChannel();
  const { push } = useToast();
  const [params, setParams] = useSearchParams();
  const rawTab = params.get("tab");
  const viewTab: ViewTab = rawTab === "long" || rawTab === "curator" ? rawTab : "shorts";

  const setViewTab = (next: ViewTab) => {
    const copy = new URLSearchParams(params);
    copy.set("tab", next);
    setParams(copy, { replace: true });
  };

  // Shorts state
  const [data, setData] = useState<TopicAudit | null>(null);
  const [shortsStatus, setShortsStatus] = useState<"pending" | "processed">("pending");
  const [search, setSearch] = useState("");
  const [draft, setDraft] = useState("");
  const [bulk, setBulk] = useState("");
  const [editingHash, setEditingHash] = useState<string | null>(null);
  const [editText, setEditText] = useState("");
  const [deleteTarget, setDeleteTarget] = useState<TopicRow | null>(null);

  // P10 Long & Curator state
  const [niches, setNiches] = useState<string[]>([]);
  const [niche, setNiche] = useState("");
  const [longData, setLongData] = useState<LongTopicAudit | null>(null);
  const [longStatus, setLongStatus] = useState<"pending" | "processed">("pending");
  const [longDraft, setLongDraft] = useState("");
  const [curateCount, setCurateCount] = useState("5");
  const [curateMins, setCurateMins] = useState("10");
  const [lastAdded, setLastAdded] = useState<string[]>([]);

  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const loadShorts = useCallback(async () => {
    if (!active) return;
    setError(null);
    try {
      setData(await api.topics(active));
    } catch (e) {
      setError(formatApiError(e));
    }
  }, [active]);

  const loadNiches = useCallback(async () => {
    try {
      const [res, eff] = await Promise.all([
        api.catalogNiches(),
        api.getEffectiveConfig(active || undefined).catch(() => null),
      ]);
      const defaultNiche = String(eff?.values["active_configurations.long.default_niche"] ?? "");
      setNiches(res.niches);
      setNiche((cur) =>
        cur && res.niches.includes(cur)
          ? cur
          : defaultNiche && res.niches.includes(defaultNiche)
            ? defaultNiche
            : res.niches[0] || "",
      );
    } catch (e) {
      setError(formatApiError(e));
    }
  }, [active]);

  const loadLong = useCallback(
    async (targetNiche: string, signal?: AbortSignal) => {
      if (!targetNiche || !active) {
        setLongData(null);
        return;
      }
      setError(null);
      try {
        const res = await api.listLongTopics(targetNiche, active, signal);
        if (!signal?.aborted) setLongData(res);
      } catch (e) {
        if (!signal?.aborted) setError(formatApiError(e));
      }
    },
    [active],
  );

  useEffect(() => {
    setData(null);
    setLongData(null);
    setLastAdded([]);
    void loadShorts();
    void loadNiches();
  }, [loadShorts, loadNiches]);

  useEffect(() => {
    if (niche && (viewTab === "long" || viewTab === "curator")) {
      const ctrl = new AbortController();
      void loadLong(niche, ctrl.signal);
      return () => ctrl.abort();
    }
  }, [niche, viewTab, loadLong]);

  const addOne = async () => {
    if (!draft.trim() || !active) return;
    setBusy(true);
    try {
      setData(await api.addTopic(active, draft.trim()));
      setDraft("");
      push("Shorts topic added", "ok");
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const addBulk = async () => {
    const lines = bulk
      .split("\n")
      .map((l) => l.trim())
      .filter(Boolean);
    if (!lines.length || !active) return;
    setBusy(true);
    try {
      let latest: TopicAudit | null = null;
      for (const line of lines) {
        latest = await api.addTopic(active, line);
      }
      if (latest) setData(latest);
      setBulk("");
      push(`Added ${lines.length} topic(s)`, "ok");
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const saveEdit = async (row: TopicRow) => {
    if (!editText.trim() || !active) return;
    setBusy(true);
    try {
      setData(await api.editTopic(row.topic_hash, active, editText.trim()));
      setEditingHash(null);
      setEditText("");
      push("Topic updated", "ok");
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget || !active) return;
    setBusy(true);
    try {
      setData(await api.deleteTopic(deleteTarget.topic_hash, active));
      push("Topic deleted", "ok");
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setDeleteTarget(null);
      setBusy(false);
    }
  };

  const unmark = async (row: TopicRow) => {
    if (!active) return;
    setBusy(true);
    try {
      setData(await api.unmarkTopic(row.topic_hash, active));
      push("Moved back to pending", "info");
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const addLong = async () => {
    if (!niche || !longDraft.trim() || !active) return;
    setBusy(true);
    try {
      setLongData(await api.addLongTopic(niche, longDraft.trim(), active));
      setLongDraft("");
      push("Long-form topic added", "ok");
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const curate = async () => {
    if (!niche || !active) return;
    const countVal = Math.min(20, Math.max(1, Number(curateCount) || 5));
    const minsVal = Math.min(30, Math.max(3, Number(curateMins) || 10));
    setBusy(true);
    setError(null);
    try {
      const res = await api.curateLongTopics(niche, countVal, minsVal, active);
      setLongData(res);
      setLastAdded(res.added ?? []);
      push(`Drafted ${(res.added ?? []).length} ideas into ${niche}`, "ok");
    } catch (e) {
      setError(formatApiError(e));
    } finally {
      setBusy(false);
    }
  };

  const filteredShorts = useMemo(() => {
    const source = shortsStatus === "pending" ? (data?.pending ?? []) : (data?.processed ?? []);
    const q = search.trim().toLowerCase();
    if (!q) return source;
    return source.filter((r) => r.topic_text.toLowerCase().includes(q));
  }, [data, shortsStatus, search]);

  const longRows = useMemo(
    () => (longStatus === "pending" ? (longData?.pending ?? []) : (longData?.processed ?? [])),
    [longData, longStatus],
  );

  return (
    <section className="stack" aria-labelledby="topics-heading">
      <div className="page-header">
        <div className="page-header__copy">
          <h1 id="topics-heading">Content &amp; Queues</h1>
          <p className="muted">
            Manage Shorts topics for <strong>{active || "your channel"}</strong>, isolated
            educational Long-form queues, and the upstream AI Topic Curator.
          </p>
        </div>
        <SegmentedControl
          ariaLabel="Content queue section"
          options={[
            { value: "shorts", label: `Shorts (${data?.pending_count ?? 0})` },
            { value: "long", label: "Long Queue" },
            { value: "curator", label: "AI Curator" },
          ]}
          value={viewTab}
          onChange={setViewTab}
        />
      </div>

      {error && (
        <p className="badge badge--err" role="alert">
          {error}
        </p>
      )}

      {viewTab === "shorts" && (
        <>
          <div className="panel">
            <div className="panel__head">
              <div>
                <h2>Add Shorts Topics</h2>
                <p className="muted tabular">
                  Pending {data?.pending_count ?? 0} / Processed {data?.processed_count ?? 0}
                </p>
              </div>
              {data?.exhausted && <span className="badge badge--warn">Queue Exhausted</span>}
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                void addOne();
              }}
              className="row-actions"
            >
              <label className="field field--grow">
                <span className="visually-hidden">Add Shorts topic</span>
                <input
                  value={draft}
                  onChange={(e) => setDraft(e.target.value)}
                  placeholder="Add a Shorts topic (optional | images=4)…"
                />
              </label>
              <button
                type="submit"
                className="btn btn--primary"
                disabled={busy || !draft.trim() || !active}
              >
                <Plus size={16} aria-hidden="true" />
                <span>Add Topic</span>
              </button>
            </form>

            <details className="disclosure">
              <summary>Bulk import topics</summary>
              <div className="disclosure__body">
                <label className="field">
                  One topic per line
                  <textarea
                    rows={4}
                    value={bulk}
                    onChange={(e) => setBulk(e.target.value)}
                    placeholder={"First topic\nSecond topic | images=3"}
                  />
                </label>
                <div className="row-actions">
                  <button
                    type="button"
                    className="btn btn--primary"
                    disabled={busy || !bulk.trim() || !active}
                    onClick={() => void addBulk()}
                  >
                    Import Lines
                  </button>
                </div>
              </div>
            </details>
          </div>

          <div className="panel">
            <div className="panel__head">
              <SegmentedControl
                ariaLabel="Shorts queue status"
                options={[
                  { value: "pending", label: `Pending (${data?.pending_count ?? 0})` },
                  { value: "processed", label: `Processed (${data?.processed_count ?? 0})` },
                ]}
                value={shortsStatus}
                onChange={setShortsStatus}
              />
              <label className="field">
                <span className="visually-hidden">Search Shorts queue</span>
                <input
                  type="search"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Filter queue…"
                />
              </label>
            </div>

            {filteredShorts.length === 0 ? (
              <div className="empty-state">
                <p className="muted">No matching topics in this list.</p>
              </div>
            ) : (
              <ul className="topic-list">
                {filteredShorts.map((row) => (
                  <li key={row.topic_hash}>
                    {editingHash === row.topic_hash ? (
                      <div className="row-actions field--grow">
                        <input
                          className="input-inline"
                          value={editText}
                          onChange={(e) => setEditText(e.target.value)}
                          aria-label="Edit topic text"
                        />
                        <button
                          type="button"
                          className="btn btn--sm btn--primary"
                          disabled={busy || !editText.trim()}
                          onClick={() => void saveEdit(row)}
                        >
                          Save
                        </button>
                        <button
                          type="button"
                          className="btn btn--sm btn--ghost"
                          onClick={() => setEditingHash(null)}
                        >
                          Cancel
                        </button>
                      </div>
                    ) : (
                      <>
                        <span className="topic-list__text">{row.topic_text}</span>
                        <span className="row-actions">
                          {shortsStatus === "pending" ? (
                            <>
                              <button
                                type="button"
                                className="btn btn--sm"
                                disabled={busy}
                                onClick={() => {
                                  setEditingHash(row.topic_hash);
                                  setEditText(row.topic_text);
                                }}
                              >
                                Edit
                              </button>
                              <button
                                type="button"
                                className="btn btn--sm btn--danger"
                                disabled={busy}
                                aria-label={`Delete topic ${row.topic_text}`}
                                onClick={() => setDeleteTarget(row)}
                              >
                                <Trash2 size={14} aria-hidden="true" />
                                <span>Delete</span>
                              </button>
                            </>
                          ) : (
                            <button
                              type="button"
                              className="btn btn--sm"
                              disabled={busy}
                              onClick={() => void unmark(row)}
                            >
                              Move to Pending
                            </button>
                          )}
                        </span>
                      </>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </>
      )}

      {viewTab === "long" && (
        <div className="panel">
          <div className="panel__head">
            <div>
              <h2>Long-Form Topic Queue</h2>
              <p className="muted">
                Stored separately from Shorts in <code>topics/long_&lt;NICHE&gt;.txt</code>.
              </p>
            </div>
            <label className="field">
              <span className="visually-hidden">Long-form niche</span>
              <select
                className="inline-select"
                value={niche}
                onChange={(e) => setNiche(e.target.value)}
                disabled={niches.length === 0}
              >
                {niches.length === 0 && <option value="">No niches</option>}
                {niches.map((n) => (
                  <option key={n} value={n}>
                    {n}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <form
            className="row-actions"
            onSubmit={(e) => {
              e.preventDefault();
              void addLong();
            }}
          >
            <label className="field field--grow">
              <span className="visually-hidden">Add educational Long-form topic</span>
              <input
                value={longDraft}
                onChange={(e) => setLongDraft(e.target.value)}
                placeholder="Add an educational long-form topic…"
              />
            </label>
            <button
              type="submit"
              className="btn btn--primary"
              disabled={busy || !longDraft.trim() || !niche}
            >
              <Plus size={16} aria-hidden="true" />
              <span>Add to Queue</span>
            </button>
          </form>

          <div className="row-between">
            <SegmentedControl
              ariaLabel="Long queue status"
              options={[
                { value: "pending", label: `Pending (${longData?.pending_count ?? 0})` },
                { value: "processed", label: `Processed (${longData?.processed_count ?? 0})` },
              ]}
              value={longStatus}
              onChange={setLongStatus}
            />
            <Link className="btn btn--sm btn--ghost" to="/produce?pipeline=long">
              Open Long Creator
            </Link>
          </div>

          {longRows.length === 0 ? (
            <div className="empty-state">
              <p className="muted">No long-form topics queued for {niche || "this niche"} yet.</p>
              <button
                type="button"
                className="btn btn--primary btn--sm"
                onClick={() => setViewTab("curator")}
              >
                <Sparkles size={14} aria-hidden="true" />
                <span>Draft Ideas with Curator</span>
              </button>
            </div>
          ) : (
            <ul className="topic-list">
              {longRows.map((row, idx) => {
                const rec = row as Record<string, unknown>;
                const hash = String(rec.topic_hash ?? idx);
                const text = String(rec.topic_text ?? "");
                return (
                  <li key={hash}>
                    <span className="topic-list__text">{text}</span>
                    <span className="badge">{longStatus}</span>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      )}

      {viewTab === "curator" && (
        <div className="panel">
          <div className="panel__head">
            <div>
              <h2>AI Topic Curator</h2>
              <p className="muted">
                Brainstorms educational video ideas directly into your Long-form queue without
                rendering or uploading anything.
              </p>
            </div>
          </div>

          <div className="field-grid">
            <label className="field">
              Niche
              <select value={niche} onChange={(e) => setNiche(e.target.value)}>
                {niches.map((n) => (
                  <option key={n} value={n}>
                    {n}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              Ideas to Draft (1–20)
              <input
                type="number"
                min={1}
                max={20}
                value={curateCount}
                onChange={(e) => setCurateCount(e.target.value)}
              />
            </label>
            <label className="field">
              Target Video Length (3–30 min)
              <input
                type="number"
                min={3}
                max={30}
                value={curateMins}
                onChange={(e) => setCurateMins(e.target.value)}
              />
            </label>
          </div>

          <div className="row-actions">
            <button
              type="button"
              className="btn btn--primary"
              disabled={busy || !niche}
              onClick={() => void curate()}
            >
              <Sparkles size={16} aria-hidden="true" />
              <span>{busy ? "Drafting Ideas…" : "Draft Ideas"}</span>
            </button>
            <button
              type="button"
              className="btn btn--ghost"
              onClick={() => setViewTab("long")}
            >
              Review Long Queue
            </button>
          </div>

          {lastAdded.length > 0 && (
            <div className="panel panel--inset">
              <div className="row-between">
                <h3>Added to {niche}</h3>
                <Link className="btn btn--sm btn--primary" to="/produce?pipeline=long">
                  Create Long Video
                </Link>
              </div>
              <ol className="inline-list">
                {lastAdded.map((idea) => (
                  <li key={idea}>{idea}</li>
                ))}
              </ol>
            </div>
          )}
        </div>
      )}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete topic?"
        body={`Remove “${deleteTarget?.topic_text ?? ""}” from ${active}'s pending queue?`}
        confirmLabel="Delete"
        destructive
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => void confirmDelete()}
      />
    </section>
  );
}
