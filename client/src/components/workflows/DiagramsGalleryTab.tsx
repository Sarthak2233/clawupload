import { useEffect, useState } from "react";
import { Minus, Plus, RotateCcw } from "lucide-react";
import { api, formatApiError } from "../../api/client";

type DiagramRow = { name: string; size_kb: number; path: string };

function prettyName(filename: string): string {
  return filename
    .replace(/\.svg$/i, "")
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

export function DiagramsGalleryTab() {
  const [diagrams, setDiagrams] = useState<DiagramRow[]>([]);
  const [selected, setSelected] = useState<string>("");
  const [blobUrl, setBlobUrl] = useState<string | null>(null);
  const [zoom, setZoom] = useState(100);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    api
      .listDiagrams()
      .then((res) => {
        if (!alive) return;
        setDiagrams(res.diagrams);
        setSelected((cur) => cur || res.diagrams[0]?.name || "");
      })
      .catch((e) => {
        if (alive) setError(formatApiError(e));
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, []);

  useEffect(() => {
    if (!selected) return;
    const ctrl = new AbortController();
    let createdUrl: string | null = null;
    setError(null);
    api
      .fetchDiagramSvg(selected, ctrl.signal)
      .then((url) => {
        if (ctrl.signal.aborted) {
          URL.revokeObjectURL(url);
          return;
        }
        createdUrl = url;
        setBlobUrl(url);
      })
      .catch((e) => {
        if (!ctrl.signal.aborted) setError(formatApiError(e));
      });
    return () => {
      ctrl.abort();
      if (createdUrl) URL.revokeObjectURL(createdUrl);
    };
  }, [selected]);

  if (loading && diagrams.length === 0) {
    return <p className="muted">Loading architecture diagrams…</p>;
  }

  return (
    <div className="wf-diagrams-layout">
      <div className="wf-run-rail" role="listbox" aria-label="Architecture diagrams">
        {diagrams.map((item) => (
          <button
            key={item.name}
            type="button"
            className="wf-run-btn"
            aria-current={item.name === selected ? "true" : undefined}
            onClick={() => {
              setSelected(item.name);
              setZoom(100);
            }}
          >
            <strong>{prettyName(item.name)}</strong>
            <span className="hint mono tabular">{item.size_kb.toFixed(1)} KB</span>
          </button>
        ))}
        {diagrams.length === 0 && (
          <p className="muted">No SVGs found under assets/svg_files/.</p>
        )}
      </div>

      <div className="stack-sm">
        <div className="row-between">
          <div>
            <h2>{selected ? prettyName(selected) : "Architecture Diagrams"}</h2>
            <p className="hint">
              Served directly through the authenticated Control API so diagrams render cleanly on desktop and phone.
            </p>
          </div>
          <div className="row-actions">
            <button
              type="button"
              className="btn btn--sm"
              aria-label="Zoom out diagram"
              onClick={() => setZoom((z) => Math.max(50, z - 15))}
            >
              <Minus size={14} aria-hidden="true" />
            </button>
            <span className="hint mono tabular">{zoom}%</span>
            <button
              type="button"
              className="btn btn--sm"
              aria-label="Zoom in diagram"
              onClick={() => setZoom((z) => Math.min(200, z + 15))}
            >
              <Plus size={14} aria-hidden="true" />
            </button>
            <button
              type="button"
              className="btn btn--sm"
              aria-label="Reset diagram zoom"
              onClick={() => setZoom(100)}
            >
              <RotateCcw size={14} aria-hidden="true" />
            </button>
          </div>
        </div>

        {error && (
          <p className="badge badge--err" role="alert">
            {error}
          </p>
        )}

        <div className="wf-diagram-stage">
          {blobUrl ? (
            <div className="wf-diagram-zoom" style={{ transform: `scale(${zoom / 100})` }}>
              <img src={blobUrl} alt={prettyName(selected)} />
            </div>
          ) : (
            <p className="muted">Select a diagram to view.</p>
          )}
        </div>
      </div>
    </div>
  );
}
