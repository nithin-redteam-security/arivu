import React, { useState } from "react";
import { Search } from "lucide-react";
import { api } from "../api";
import type { SearchResponse } from "../types";

interface Props {
  workspaceId: number;
  onOpenDocument: (docId: number) => void;
}

export const SearchView: React.FC<Props> = ({ workspaceId, onOpenDocument }) => {
  const [query, setQuery] = useState("");
  const [mode, setMode] = useState<"hybrid" | "keyword" | "semantic">("hybrid");
  const [result, setResult] = useState<SearchResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    setLoading(true);
    setError("");
    try {
      const res = await api.search(workspaceId, query, mode);
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Search failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Search</h1>
          <p className="page-desc">
            Combine keyword matching and vector similarity over your permitted workspace documents.
          </p>
        </div>
      </div>

      <div className="card">
        <form onSubmit={submit} className="row" style={{ flexWrap: "nowrap" }}>
          <input
            className="input"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search by keyword, phrase, or concept..."
          />
          <select
            className="select"
            style={{ width: 140 }}
            value={mode}
            onChange={(e) => setMode(e.target.value as "hybrid" | "keyword" | "semantic")}
          >
            <option value="hybrid">Hybrid</option>
            <option value="keyword">Keyword</option>
            <option value="semantic">Semantic</option>
          </select>
          <button className="btn" disabled={loading || !query.trim()}>
            <Search size={15} /> {loading ? "Searching..." : "Search"}
          </button>
        </form>
      </div>

      {error && <div className="error-banner">{error}</div>}

      {result && (
        <div className="card">
          <div className="muted" style={{ marginBottom: 10 }}>
            {result.hits.length} matching excerpt(s) from {result.total_accessible_docs} accessible
            documents ({result.mode} mode)
          </div>
          {result.hits.length === 0 ? (
            <p className="muted">No authorized documents matched your query.</p>
          ) : (
            result.hits.map((h, idx) => (
              <div key={`${h.document_id}-${h.chunk_index}-${idx}`} className="citation-item">
                <div className="row space-between">
                  <button
                    type="button"
                    className="btn btn-secondary"
                    style={{ padding: "4px 9px", fontSize: "0.84rem" }}
                    onClick={() => onOpenDocument(h.document_id)}
                  >
                    [doc:{h.document_id}] {h.document_title}
                  </button>
                  <div className="row">
                    <span className={`badge ${h.visibility}`}>{h.visibility}</span>
                    <span className="muted" style={{ fontSize: "0.78rem" }}>
                      score {h.score.toFixed(2)} (kw {h.keyword_score.toFixed(2)} / sem{" "}
                      {h.semantic_score.toFixed(2)})
                    </span>
                  </div>
                </div>
                <p className="muted" style={{ margin: "8px 0 0", lineHeight: 1.5 }}>
                  {h.snippet}
                </p>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
};
