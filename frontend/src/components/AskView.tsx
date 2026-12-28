import React, { useState } from "react";
import { Send, ShieldCheck } from "lucide-react";
import { api } from "../api";
import type { AskResponse } from "../types";

interface Props {
  workspaceId: number;
  onOpenDocument: (docId: number) => void;
}

const SAMPLE_QUESTIONS = [
  "How should external AI assistants authenticate?",
  "What is the acquisition budget for Project Kaveri?",
  "What do we do when an API token is compromised?",
  "How does Arivu prevent unauthorized document leakage?",
];

export const AskView: React.FC<Props> = ({ workspaceId, onOpenDocument }) => {
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState<AskResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const runAsk = async (q: string) => {
    if (!q.trim()) return;
    setQuestion(q);
    setLoading(true);
    setError("");
    try {
      const res = await api.ask(workspaceId, q);
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to ask Arivu");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Ask Brain</h1>
          <p className="page-desc">
            Grounded answers with inline document citations — strictly limited to documents you can
            read.
          </p>
        </div>
      </div>

      <div className="card">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            runAsk(question);
          }}
        >
          <div className="row" style={{ flexWrap: "nowrap" }}>
            <input
              className="input"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask anything across your authorized workspace knowledge..."
            />
            <button className="btn" disabled={loading || !question.trim()}>
              <Send size={15} /> {loading ? "Thinking..." : "Ask"}
            </button>
          </div>
        </form>
        <div className="row" style={{ marginTop: 12 }}>
          {SAMPLE_QUESTIONS.map((q) => (
            <button
              key={q}
              type="button"
              className="btn btn-secondary"
              style={{ fontSize: "0.78rem", padding: "6px 10px" }}
              onClick={() => runAsk(q)}
            >
              {q}
            </button>
          ))}
        </div>
      </div>

      {error && <div className="error-banner">{error}</div>}

      {result && (
        <div className="card">
          <div className="row space-between" style={{ marginBottom: 12 }}>
            <div className="row">
              <span className="badge workspace">
                <ShieldCheck size={13} /> Filtered over {result.total_accessible_docs} authorized docs
              </span>
              <span className="badge">Provider: {result.provider}</span>
            </div>
          </div>

          <div className="answer-box">{result.answer}</div>

          {result.citations.length > 0 && (
            <div style={{ marginTop: 20 }}>
              <div className="sidebar-section-label">Citations</div>
              {result.citations.map((c, idx) => (
                <div key={`${c.document_id}-${c.chunk_index}-${idx}`} className="citation-item">
                  <div className="row space-between">
                    <button
                      type="button"
                      className="btn btn-secondary"
                      style={{ padding: "4px 9px", fontSize: "0.82rem" }}
                      onClick={() => onOpenDocument(c.document_id)}
                    >
                      [doc:{c.document_id}] {c.document_title}
                    </button>
                    <div className="row">
                      <span className={`badge ${c.visibility}`}>{c.visibility}</span>
                      <span className="muted" style={{ fontSize: "0.78rem" }}>
                        score {c.score.toFixed(2)}
                      </span>
                    </div>
                  </div>
                  <p className="muted" style={{ margin: "8px 0 0", lineHeight: 1.5 }}>
                    {c.snippet}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
