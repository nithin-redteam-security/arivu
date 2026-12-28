import React, { useEffect, useState } from "react";
import { api, getStoredToken, setStoredToken } from "./api";
import { AskView } from "./components/AskView";
import { AuthPage } from "./components/AuthPage";
import { ConnectionsView } from "./components/ConnectionsView";
import { DocumentsView } from "./components/DocumentsView";
import { GraphView } from "./components/GraphView";
import { NotesView } from "./components/NotesView";
import { SearchView } from "./components/SearchView";
import { Sidebar } from "./components/Sidebar";
import type { ActiveTab, User, Workspace } from "./types";

export default function App() {
  const [user, setUser] = useState<User | null>(null);
  const [booting, setBooting] = useState(true);
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [activeWsId, setActiveWsId] = useState<number | null>(null);
  const [activeTab, setActiveTab] = useState<ActiveTab>("ask");
  const [selectedDocId, setSelectedDocId] = useState<number | null>(null);

  const loadWorkspaces = async () => {
    const list = await api.listWorkspaces();
    setWorkspaces(list);
    if (list.length > 0 && !list.some((w) => w.id === activeWsId)) {
      setActiveWsId(list[0].id);
    }
  };

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      setBooting(false);
      return;
    }
    api
      .me()
      .then(async (u) => {
        setUser(u);
        await loadWorkspaces();
      })
      .catch(() => {
        setStoredToken(null);
      })
      .finally(() => setBooting(false));
  }, []);

  const handleAuth = async (u: User) => {
    setUser(u);
    await loadWorkspaces();
  };

  const handleLogout = () => {
    setStoredToken(null);
    setUser(null);
    setWorkspaces([]);
    setActiveWsId(null);
  };

  const openDocument = (docId: number) => {
    setSelectedDocId(docId);
    setActiveTab("documents");
  };

  if (booting) {
    return (
      <div className="auth-shell">
        <div className="muted">Loading Arivu...</div>
      </div>
    );
  }

  if (!user) {
    return <AuthPage onAuth={handleAuth} />;
  }

  const activeWorkspace = workspaces.find((w) => w.id === activeWsId) ?? null;

  return (
    <div className="app-shell">
      <Sidebar
        user={user}
        workspaces={workspaces}
        activeWorkspace={activeWorkspace}
        activeTab={activeTab}
        onSelectWorkspace={(id) => {
          setActiveWsId(id);
          setSelectedDocId(null);
        }}
        onSelectTab={setActiveTab}
        onLogout={handleLogout}
      />
      <main className="main-area">
        {activeWorkspace ? (
          <>
            {activeTab === "ask" && (
              <AskView workspaceId={activeWorkspace.id} onOpenDocument={openDocument} />
            )}
            {activeTab === "search" && (
              <SearchView workspaceId={activeWorkspace.id} onOpenDocument={openDocument} />
            )}
            {activeTab === "documents" && (
              <DocumentsView
                workspaceId={activeWorkspace.id}
                selectedDocId={selectedDocId}
                onClearSelectedDoc={() => setSelectedDocId(null)}
                onDocsChanged={loadWorkspaces}
              />
            )}
            {activeTab === "graph" && (
              <GraphView workspaceId={activeWorkspace.id} onOpenDocument={openDocument} />
            )}
            {activeTab === "notes" && <NotesView workspaceId={activeWorkspace.id} />}
            {activeTab === "connections" && <ConnectionsView workspaceId={activeWorkspace.id} />}
          </>
        ) : (
          <div className="card">No workspace found.</div>
        )}
      </main>
    </div>
  );
}
