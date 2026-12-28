import React, { useEffect, useState } from "react";
import { KeyRound, ShieldAlert } from "lucide-react";
import { api } from "../api";
import type { ConnectionToken } from "../types";

interface Props {
  workspaceId: number;
}

export const ConnectionsView: React.FC<Props> = ({ workspaceId }) => {
  const [tokens, setTokens] = useState<ConnectionToken[]>([]);
  const [name, setName] = useState("Claude Desktop");
  const [scope, setScope] = useState<"read_only" | "read_write">("read_only");
  const [newlyCreated, setNewlyCreated] = useState<string | null>(null);
  const [error, setError] = useState("");

  const load = async () => {
    try {
      setTokens(await api.listTokens(workspaceId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load tokens");
    }
  };

  useEffect(() => {
    load();
  }, [workspaceId]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      const created = await api.createToken(workspaceId, { name, scope });
      setNewlyCreated(created.plain_token);
      setName("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create token");
    }
  };

  const handleRevoke = async (id: number) => {
    try {
      await api.revokeToken(id);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to revoke token");
    }
  };

  const mcpSnippet = JSON.stringify(
    {
      mcpServers: {
        arivu: {
          command: "python",
          args: ["-m", "mcp_server.server"],
          cwd: "/path/to/arivu/backend",
          env: {
            ARIVU_API_URL: "http://localhost:8000",
            ARIVU_TOKEN: newlyCreated ?? "arv_your_token_here",
          },
        },
      },
    },
    null,
    2
  );

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Connected Apps & Keys</h1>
          <p className="page-desc">
            Issue workspace-scoped tokens for the Arivu MCP server. Revoking a key ends access
            immediately.
          </p>
        </div>
      </div>

      {error && <div className="error-banner">{error}</div>}

      <div className="card">
        <form onSubmit={handleCreate} className="row" style={{ alignItems: "flex-end" }}>
          <div className="field" style={{ flex: 1, marginBottom: 0 }}>
            <label>Connection name</label>
            <input
              className="input"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Claude Desktop"
              required
            />
          </div>
          <div className="field" style={{ width: 200, marginBottom: 0 }}>
            <label>Scope</label>
            <select
              className="select"
              value={scope}
              onChange={(e) => setScope(e.target.value as "read_only" | "read_write")}
            >
              <option value="read_only">read_only (search, read, ask)</option>
              <option value="read_write">read_write (+ save notes)</option>
            </select>
          </div>
          <button className="btn">
            <KeyRound size={15} /> Create token
          </button>
        </form>

        {newlyCreated && (
          <div style={{ marginTop: 16 }}>
            <div className="row muted" style={{ color: "var(--amber)", marginBottom: 6 }}>
              <ShieldAlert size={14} /> Copy this token now — it will not be shown again:
            </div>
            <div className="code-block">{newlyCreated}</div>
          </div>
        )}
      </div>

      <div className="card">
        <div className="sidebar-section-label">Active & Revoked Tokens</div>
        {tokens.length === 0 ? (
          <p className="muted">No connection tokens yet.</p>
        ) : (
          tokens.map((t) => (
            <div key={t.id} className="citation-item row space-between">
              <div>
                <strong>{t.name}</strong>{" "}
                <span className="badge" style={{ marginLeft: 6 }}>
                  {t.token_prefix}...
                </span>
                <span
                  className={`badge ${t.scope === "read_write" ? "restricted" : "workspace"}`}
                  style={{ marginLeft: 6 }}
                >
                  {t.scope}
                </span>
                {t.revoked && (
                  <span className="badge private" style={{ marginLeft: 6 }}>
                    revoked
                  </span>
                )}
              </div>
              {!t.revoked && (
                <button
                  type="button"
                  className="btn btn-danger"
                  style={{ padding: "5px 10px", fontSize: "0.78rem" }}
                  onClick={() => handleRevoke(t.id)}
                >
                  Revoke
                </button>
              )}
            </div>
          ))
        )}
      </div>

      <div className="card">
        <div className="sidebar-section-label">MCP Client Configuration</div>
        <div className="code-block">{mcpSnippet}</div>
      </div>
    </div>
  );
};
