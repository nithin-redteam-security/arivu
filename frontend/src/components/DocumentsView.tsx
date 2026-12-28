import React, { useEffect, useState } from "react";
import { FilePlus2, Lock, Trash2, Upload } from "lucide-react";
import { api } from "../api";
import type { DocumentDetail, DocumentSummary, WorkspaceMember } from "../types";

interface Props {
  workspaceId: number;
  selectedDocId: number | null;
  onClearSelectedDoc: () => void;
  onDocsChanged: () => void;
}

export const DocumentsView: React.FC<Props> = ({
  workspaceId,
  selectedDocId,
  onClearSelectedDoc,
  onDocsChanged,
}) => {
  const [docs, setDocs] = useState<DocumentSummary[]>([]);
  const [members, setMembers] = useState<WorkspaceMember[]>([]);
  const [detail, setDetail] = useState<DocumentDetail | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [docType, setDocType] = useState("note");
  const [visibility, setVisibility] = useState<"workspace" | "restricted" | "private">("workspace");
  const [tags, setTags] = useState("");
  const [allowedIds, setAllowedIds] = useState<number[]>([]);
  const [error, setError] = useState("");

  const load = async () => {
    try {
      const [d, m] = await Promise.all([
        api.listDocuments(workspaceId),
        api.listMembers(workspaceId),
      ]);
      setDocs(d);
      setMembers(m);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load documents");
    }
  };

  useEffect(() => {
    load();
  }, [workspaceId]);

  useEffect(() => {
    if (selectedDocId != null) {
      api
        .getDocument(workspaceId, selectedDocId)
        .then(setDetail)
        .catch((err) => setError(err instanceof Error ? err.message : "Cannot open document"));
    }
  }, [selectedDocId, workspaceId]);

  const openDoc = async (docId: number) => {
    setError("");
    try {
      const d = await api.getDocument(workspaceId, docId);
      setDetail(d);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Cannot open document");
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await api.createDocument(workspaceId, {
        title,
        content,
        doc_type: docType,
        visibility,
        tags: tags
          .split(",")
          .map((t) => t.trim())
          .filter(Boolean),
        allowed_user_ids: allowedIds,
      });
      setTitle("");
      setContent("");
      setTags("");
      setAllowedIds([]);
      setShowCreate(false);
      await load();
      onDocsChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create document");
    }
  };

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError("");
    const fd = new FormData();
    fd.append("file", file);
    fd.append("visibility", "workspace");
    try {
      await api.uploadDocument(workspaceId, fd);
      await load();
      onDocsChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    }
  };

  const handleDelete = async (docId: number) => {
    setError("");
    try {
      await api.deleteDocument(workspaceId, docId);
      if (detail?.id === docId) {
        setDetail(null);
        onClearSelectedDoc();
      }
      await load();
      onDocsChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  };

  const updateVisibility = async (
    doc: DocumentDetail,
    newVis: "workspace" | "restricted" | "private",
    ids: number[]
  ) => {
    setError("");
    try {
      const updated = await api.updateDocumentAcl(workspaceId, doc.id, {
        visibility: newVis,
        allowed_user_ids: ids,
      });
      setDetail({ ...doc, visibility: updated.visibility, allowed_user_ids: updated.allowed_user_ids });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "ACL update failed");
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Documents & ACL</h1>
          <p className="page-desc">
            Manage team knowledge and enforce visibility (`workspace`, `restricted`, `private`).
          </p>
        </div>
        <div className="row">
          <label className="btn btn-secondary" style={{ cursor: "pointer" }}>
            <Upload size={15} /> Upload .md/.txt
            <input type="file" accept=".md,.txt" hidden onChange={handleUpload} />
          </label>
          <button type="button" className="btn" onClick={() => setShowCreate(!showCreate)}>
            <FilePlus2 size={15} /> New document
          </button>
        </div>
      </div>

      {error && <div className="error-banner">{error}</div>}

      {showCreate && (
        <div className="card">
          <form onSubmit={handleCreate}>
            <div className="grid-2">
              <div className="field">
                <label>Title</label>
                <input
                  className="input"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  required
                />
              </div>
              <div className="field">
                <label>Type</label>
                <select
                  className="select"
                  value={docType}
                  onChange={(e) => setDocType(e.target.value)}
                >
                  <option value="note">Note</option>
                  <option value="decision">Decision</option>
                  <option value="runbook">Runbook</option>
                  <option value="spec">Spec</option>
                </select>
              </div>
            </div>
            <div className="grid-2">
              <div className="field">
                <label>Visibility</label>
                <select
                  className="select"
                  value={visibility}
                  onChange={(e) =>
                    setVisibility(e.target.value as "workspace" | "restricted" | "private")
                  }
                >
                  <option value="workspace">Workspace (all members)</option>
                  <option value="restricted">Restricted (owners + explicit ACL)</option>
                  <option value="private">Private (owner only)</option>
                </select>
              </div>
              <div className="field">
                <label>Tags (comma-separated)</label>
                <input
                  className="input"
                  value={tags}
                  onChange={(e) => setTags(e.target.value)}
                  placeholder="security, architecture"
                />
              </div>
            </div>
            {visibility === "restricted" && (
              <div className="field">
                <label>Grant read access to members</label>
                <div className="row">
                  {members.map((m) => (
                    <label key={m.user_id} className="badge" style={{ cursor: "pointer" }}>
                      <input
                        type="checkbox"
                        checked={allowedIds.includes(m.user_id)}
                        onChange={(e) =>
                          setAllowedIds((prev) =>
                            e.target.checked
                              ? [...prev, m.user_id]
                              : prev.filter((id) => id !== m.user_id)
                          )
                        }
                      />
                      {m.full_name}
                    </label>
                  ))}
                </div>
              </div>
            )}
            <div className="field">
              <label>Content (Markdown supported)</label>
              <textarea
                className="textarea"
                value={content}
                onChange={(e) => setContent(e.target.value)}
                placeholder={"Owner: Priya\nDecision: Use SHA-256 hashed bearer tokens."}
                required
              />
            </div>
            <div className="row">
              <button className="btn">Save & Index</button>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setShowCreate(false)}
              >
                Cancel
              </button>
            </div>
          </form>
        </div>
      )}

      <div className="grid-2" style={{ gridTemplateColumns: detail ? "1fr 1.2fr" : "1fr" }}>
        <div>
          {docs.map((doc) => (
            <div
              key={doc.id}
              className="card"
              style={{
                cursor: "pointer",
                borderColor: detail?.id === doc.id ? "var(--accent)" : undefined,
              }}
              onClick={() => openDoc(doc.id)}
            >
              <div className="row space-between">
                <strong>
                  [doc:{doc.id}] {doc.title}
                </strong>
                <span className={`badge ${doc.visibility}`}>{doc.visibility}</span>
              </div>
              <p className="muted" style={{ margin: "8px 0" }}>
                {doc.excerpt}
              </p>
              <div className="row space-between">
                <div className="row">
                  <span className="badge">{doc.doc_type}</span>
                  <span className="muted" style={{ fontSize: "0.78rem" }}>
                    {doc.owner_name} · {doc.chunk_count} chunk(s)
                  </span>
                </div>
                <button
                  type="button"
                  className="btn btn-danger"
                  style={{ padding: "4px 8px", fontSize: "0.76rem" }}
                  onClick={(e) => {
                    e.stopPropagation();
                    handleDelete(doc.id);
                  }}
                >
                  <Trash2 size={13} />
                </button>
              </div>
            </div>
          ))}
        </div>

        {detail && (
          <div className="card" style={{ alignSelf: "start" }}>
            <div className="row space-between" style={{ marginBottom: 10 }}>
              <h2 style={{ margin: 0, fontSize: "1.18rem" }}>
                [doc:{detail.id}] {detail.title}
              </h2>
              <button
                type="button"
                className="btn btn-secondary"
                style={{ padding: "4px 9px" }}
                onClick={() => {
                  setDetail(null);
                  onClearSelectedDoc();
                }}
              >
                Close
              </button>
            </div>
            <div className="row" style={{ marginBottom: 14 }}>
              <span className={`badge ${detail.visibility}`}>
                <Lock size={12} /> {detail.visibility}
              </span>
              <span className="badge">{detail.doc_type}</span>
              {detail.tags.map((t) => (
                <span key={t} className="badge">
                  #{t}
                </span>
              ))}
            </div>
            <div className="answer-box" style={{ whiteSpace: "pre-wrap", marginBottom: 18 }}>
              {detail.content}
            </div>
            <div style={{ borderTop: "1px solid var(--border)", paddingTop: 14 }}>
              <div className="sidebar-section-label">Access Control</div>
              <div className="row">
                {(["workspace", "restricted", "private"] as const).map((v) => (
                  <button
                    key={v}
                    type="button"
                    className={`btn ${detail.visibility === v ? "" : "btn-secondary"}`}
                    style={{ fontSize: "0.78rem", padding: "6px 10px" }}
                    onClick={() => updateVisibility(detail, v, detail.allowed_user_ids)}
                  >
                    {v}
                  </button>
                ))}
              </div>
              {detail.visibility === "restricted" && (
                <div className="row" style={{ marginTop: 10 }}>
                  {members.map((m) => {
                    const checked = detail.allowed_user_ids.includes(m.user_id);
                    return (
                      <label key={m.user_id} className="badge" style={{ cursor: "pointer" }}>
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={(e) => {
                            const next = e.target.checked
                              ? [...detail.allowed_user_ids, m.user_id]
                              : detail.allowed_user_ids.filter((id) => id !== m.user_id);
                            updateVisibility(detail, "restricted", next);
                          }}
                        />
                        {m.full_name}
                      </label>
                    );
                  })}
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
