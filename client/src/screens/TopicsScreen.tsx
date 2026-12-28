import { useCallback, useEffect, useMemo, useState } from "react";
import { api, formatApiError, type TopicAudit, type TopicRow } from "../api/client";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { SegmentedControl } from "../components/SegmentedControl";
import { useToast } from "../components/Toast";
import { useChannel } from "../state/channel";

export function TopicsScreen() {
  const { active } = useChannel();
  const { push } = useToast();
  const [data, setData] = useState<TopicAudit | null>(null);
  const [tab, setTab] = useState<"pending" | "processed">("pending");
  const [search, setSearch] = useState("");
  const [draft, setDraft] = useState("");
  const [bulk, setBulk] = useState("");
  const [editingHash, setEditingHash] = useState<string | null>(null);
  const [editText, setEditText] = useState("");
  const [deleteTarget, setDeleteTarget] = useState<TopicRow | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    if (!active) return;
    setError(null);
    try {
      setData(await api.topics(active));
    } catch (e) {
      setError(formatApiError(e));
    }
  }, [active]);

  useEffect(() => {
    void load();
  }, [load]);

  const addOne = async () => {
    if (!draft.trim() || !active) return;
    setBusy(true);
    try {
      setData(await api.addTopic(active, draft.trim()));
      setDraft("");
      push("Topic added", "ok");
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

  const filtered = useMemo(() => {
    const source = tab === "pending" ? (data?.pending ?? []) : (data?.processed ?? []);
    const q = search.trim().toLowerCase();
    if (!q) return source;
    return source.filter((r) => r.topic_text.toLowerCase().includes(q));
  }, [data, tab, search]);

  return (
    <section className="stack" aria-labelledby="topics-heading">
      <div className="panel">
        <div className="panel__head">
          <div>
            <h1 id="topics-heading">Topics</h1>
            <p className="muted">
              Channel {active || "—"} · Pending {data?.pending_count ?? 0} · Processed{" "}
              {data?.processed_count ?? 0}
            </p>
          </div>
          {data?.exhausted && <span className="badge badge--warn">Queue exhausted</span>}
        </div>
        {error && <p className="badge badge--warn">{error}</p>}

        <form
          onSubmit={(e) => {
            e.preventDefault();
            void addOne();
          }}
          className="row-actions"
        >
          <label className="field" style={{ flex: "1 1 220px", marginBottom: 0 }}>
            <span className="visually-hidden">Add topic</span>
            <input
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              placeholder="Add a Shorts topic (optional | images=4)"
            />
          </label>
          <button
            type="submit"
            className="btn btn--primary"
            disabled={busy || !draft.trim() || !active}
          >
            Add
          </button>
        </form>

        <details className="disclosure">
          <summary>Bulk paste topics</summary>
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
                Import lines
              </button>
            </div>
          </div>
        </details>
      </div>

      <div className="panel">
        <div className="panel__head">
          <SegmentedControl
            ariaLabel="Topic queue view"
            options={[
              { value: "pending", label: `Pending (${data?.pending_count ?? 0})` },
              { value: "processed", label: `Processed (${data?.processed_count ?? 0})` },
            ]}
            value={tab}
            onChange={setTab}
          />
          <search>
            <label className="field" style={{ minWidth: "200px", marginBottom: 0 }}>
              <span className="visually-hidden">Filter topics</span>
              <input
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search queue…"
              />
            </label>
          </search>
        </div>

        {filtered.length === 0 && <p className="muted">No matching topics.</p>}

        <ul className="topic-list">
          {filtered.map((row) => (
            <li key={row.topic_hash}>
              {editingHash === row.topic_hash ? (
                <div className="row-actions" style={{ width: "100%" }}>
                  <input
                    value={editText}
                    onChange={(e) => setEditText(e.target.value)}
                    aria-label="Edit topic text"
                    style={{ flex: "1 1 200px", minHeight: "var(--target-size)" }}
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
                    className="btn btn--sm"
                    onClick={() => setEditingHash(null)}
                  >
                    Cancel
                  </button>
                </div>
              ) : (
                <>
                  <span className="topic-list__text">{row.topic_text}</span>
                  <span className="row-actions">
                    {tab === "pending" ? (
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
                          onClick={() => setDeleteTarget(row)}
                        >
                          Delete
                        </button>
                      </>
                    ) : (
                      <button
                        type="button"
                        className="btn btn--sm"
                        disabled={busy}
                        onClick={() => void unmark(row)}
                      >
                        Unmark
                      </button>
                    )}
                  </span>
                </>
              )}
            </li>
          ))}
        </ul>
      </div>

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
