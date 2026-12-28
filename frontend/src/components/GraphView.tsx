import React, { useEffect, useState } from "react";
import { Network, Search } from "lucide-react";
import { api } from "../api";
import type { GraphSearchResponse } from "../types";

interface Props {
  workspaceId: number;
  onOpenDocument: (docId: number) => void;
}

export const GraphView: React.FC<Props> = ({ workspaceId, onOpenDocument }) => {
  const [query, setQuery] = useState("");
  const [data, setData] = useState<GraphSearchResponse | null>(null);
  const [error, setError] = useState("");

  const runSearch = async (q: string) => {
    setError("");
    try {
      const res = await api.graph(workspaceId, q);
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Graph query failed");
    }
  };

  useEffect(() => {
    runSearch("");
  }, [workspaceId]);

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Knowledge Graph</h1>
          <p className="page-desc">
            People, projects, systems, and decisions extracted strictly from documents you can read.
          </p>
        </div>
      </div>

      <div className="card">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            runSearch(query);
          }}
          className="row"
          style={{ flexWrap: "nowrap" }}
        >
          <input
            className="input"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter entities or relations (e.g., Priya, Kaveri, SHA-256)..."
          />
          <button className="btn">
            <Search size={15} /> Filter
          </button>
        </form>
      </div>

      {error && <div className="error-banner">{error}</div>}

      {data && (
        <div className="grid-2">
          <div className="card">
            <div className="row" style={{ marginBottom: 10 }}>
              <Network size={16} />
              <strong>Relationships ({data.relations.length})</strong>
            </div>
            {data.relations.length === 0 ? (
              <p className="muted">No matching relations in authorized documents.</p>
            ) : (
              data.relations.map((r) => (
                <div key={r.id} className="citation-item">
                  <div style={{ fontWeight: 600, fontSize: "0.9rem" }}>
                    {r.source_name}{" "}
                    <span className="badge" style={{ margin: "0 4px" }}>
                      {r.relation_type}
                    </span>{" "}
                    {r.target_name}
                  </div>
                  <div className="muted" style={{ marginTop: 6 }}>
                    {r.excerpt}
                  </div>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    style={{ marginTop: 8, padding: "3px 8px", fontSize: "0.75rem" }}
                    onClick={() => onOpenDocument(r.document_id)}
                  >
                    Source [doc:{r.document_id}] {r.document_title}
                  </button>
                </div>
              ))
            )}
          </div>

          <div className="card">
            <div className="row" style={{ marginBottom: 10 }}>
              <strong>Entities ({data.entities.length})</strong>
            </div>
            {data.entities.length === 0 ? (
              <p className="muted">No matching entities in authorized documents.</p>
            ) : (
              data.entities.map((e) => (
                <div key={e.id} className="citation-item">
                  <div className="row space-between">
                    <strong>{e.name}</strong>
                    <span className="badge">{e.entity_type}</span>
                  </div>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    style={{ marginTop: 8, padding: "3px 8px", fontSize: "0.75rem" }}
                    onClick={() => onOpenDocument(e.document_id)}
                  >
                    [doc:{e.document_id}] {e.document_title}
                  </button>
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
};
