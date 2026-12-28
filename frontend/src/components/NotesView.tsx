import React, { useEffect, useState } from "react";
import { BookmarkPlus, Trash2 } from "lucide-react";
import { api } from "../api";
import type { SavedNote } from "../types";

interface Props {
  workspaceId: number;
}

export const NotesView: React.FC<Props> = ({ workspaceId }) => {
  const [notes, setNotes] = useState<SavedNote[]>([]);
  const [topic, setTopic] = useState("");
  const [fact, setFact] = useState("");
  const [error, setError] = useState("");

  const load = async () => {
    try {
      setNotes(await api.listNotes(workspaceId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load notes");
    }
  };

  useEffect(() => {
    load();
  }, [workspaceId]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await api.saveNote(workspaceId, { topic, fact });
      setTopic("");
      setFact("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save note");
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await api.deleteNote(workspaceId, id);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete note");
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Saved Notes</h1>
          <p className="page-desc">
            Private durable facts saved by you or by MCP clients with `read_write` scope.
          </p>
        </div>
      </div>

      {error && <div className="error-banner">{error}</div>}

      <div className="card">
        <form onSubmit={handleSave}>
          <div className="field">
            <label>Topic</label>
            <input
              className="input"
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              placeholder="e.g., Auth Policy, Deployment Checklist"
              required
            />
          </div>
          <div className="field">
            <label>Durable fact</label>
            <textarea
              className="textarea"
              style={{ minHeight: 80 }}
              value={fact}
              onChange={(e) => setFact(e.target.value)}
              placeholder="Capture a fact you want Arivu and connected AI assistants to remember..."
              required
            />
          </div>
          <button className="btn">
            <BookmarkPlus size={15} /> Save fact
          </button>
        </form>
      </div>

      {notes.map((n) => (
        <div key={n.id} className="card">
          <div className="row space-between">
            <span className="badge workspace">{n.topic}</span>
            <button
              type="button"
              className="btn btn-danger"
              style={{ padding: "4px 8px", fontSize: "0.75rem" }}
              onClick={() => handleDelete(n.id)}
            >
              <Trash2 size={13} />
            </button>
          </div>
          <p style={{ margin: "10px 0 0", lineHeight: 1.5 }}>{n.fact}</p>
        </div>
      ))}
    </div>
  );
};
