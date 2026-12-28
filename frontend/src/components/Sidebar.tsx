import React from "react";
import {
  Bookmark,
  Brain,
  FileText,
  KeyRound,
  LogOut,
  Network,
  Search,
  Sparkles,
} from "lucide-react";
import type { ActiveTab, User, Workspace } from "../types";

interface Props {
  user: User;
  workspaces: Workspace[];
  activeWorkspace: Workspace | null;
  activeTab: ActiveTab;
  onSelectWorkspace: (wsId: number) => void;
  onSelectTab: (tab: ActiveTab) => void;
  onLogout: () => void;
}

const NAV_ITEMS: { id: ActiveTab; label: string; icon: React.ReactNode }[] = [
  { id: "ask", label: "Ask Brain", icon: <Sparkles size={17} /> },
  { id: "search", label: "Search", icon: <Search size={17} /> },
  { id: "documents", label: "Documents & ACL", icon: <FileText size={17} /> },
  { id: "graph", label: "Knowledge Graph", icon: <Network size={17} /> },
  { id: "notes", label: "Saved Notes", icon: <Bookmark size={17} /> },
  { id: "connections", label: "Connections & MCP", icon: <KeyRound size={17} /> },
];

export const Sidebar: React.FC<Props> = ({
  user,
  workspaces,
  activeWorkspace,
  activeTab,
  onSelectWorkspace,
  onSelectTab,
  onLogout,
}) => (
  <aside className="sidebar">
    <div className="brand-mark">
      <span className="brand-badge">
        <Brain size={19} />
      </span>
      Arivu
    </div>

    <div>
      <div className="sidebar-section-label">Workspace</div>
      <select
        className="select"
        value={activeWorkspace?.id ?? ""}
        onChange={(e) => onSelectWorkspace(Number(e.target.value))}
      >
        {workspaces.map((ws) => (
          <option key={ws.id} value={ws.id}>
            {ws.name} ({ws.role})
          </option>
        ))}
      </select>
      {activeWorkspace && (
        <div className="muted" style={{ marginTop: 6, fontSize: "0.78rem" }}>
          {activeWorkspace.document_count} accessible docs
        </div>
      )}
    </div>

    <nav className="nav-list">
      {NAV_ITEMS.map((item) => (
        <button
          key={item.id}
          type="button"
          className={`nav-item ${activeTab === item.id ? "active" : ""}`}
          onClick={() => onSelectTab(item.id)}
        >
          {item.icon}
          <span>{item.label}</span>
        </button>
      ))}
    </nav>

    <div className="sidebar-footer">
      <div>
        <div style={{ fontWeight: 600, fontSize: "0.9rem" }}>{user.full_name}</div>
        <div className="muted" style={{ fontSize: "0.78rem" }}>
          {user.email}
        </div>
      </div>
      <button type="button" className="btn btn-secondary" onClick={onLogout}>
        <LogOut size={15} /> Sign out
      </button>
    </div>
  </aside>
);
