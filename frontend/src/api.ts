import type {
  AskResponse,
  ConnectionToken,
  ConnectionTokenCreated,
  DocumentDetail,
  DocumentSummary,
  GraphSearchResponse,
  SavedNote,
  SearchResponse,
  User,
  Workspace,
  WorkspaceMember,
} from "./types";

const TOKEN_KEY = "arivu_access_token";

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  if (!(options.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  const res = await fetch(path, { ...options, headers });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) detail = data.detail;
    } catch {
      // ignore non-JSON body
    }
    throw new Error(detail);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export const api = {
  register: (payload: { email: string; full_name: string; password: string }) =>
    request<{ access_token: string; user: User }>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  login: (payload: { email: string; password: string }) =>
    request<{ access_token: string; user: User }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  me: () => request<User>("/api/auth/me"),

  listWorkspaces: () => request<Workspace[]>("/api/workspaces"),

  createWorkspace: (payload: { name: string; description: string }) =>
    request<Workspace>("/api/workspaces", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listMembers: (wsId: number) => request<WorkspaceMember[]>(`/api/workspaces/${wsId}/members`),

  listDocuments: (wsId: number) => request<DocumentSummary[]>(`/api/workspaces/${wsId}/documents`),

  getDocument: (wsId: number, docId: number) =>
    request<DocumentDetail>(`/api/workspaces/${wsId}/documents/${docId}`),

  createDocument: (
    wsId: number,
    payload: {
      title: string;
      content: string;
      doc_type: string;
      visibility: "workspace" | "restricted" | "private";
      tags: string[];
      allowed_user_ids: number[];
    }
  ) =>
    request<DocumentDetail>(`/api/workspaces/${wsId}/documents`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  uploadDocument: (wsId: number, formData: FormData) =>
    request<DocumentDetail>(`/api/workspaces/${wsId}/documents/upload`, {
      method: "POST",
      body: formData,
    }),

  updateDocumentAcl: (
    wsId: number,
    docId: number,
    payload: { visibility: "workspace" | "restricted" | "private"; allowed_user_ids: number[] }
  ) =>
    request<DocumentSummary>(`/api/workspaces/${wsId}/documents/${docId}/acl`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  deleteDocument: (wsId: number, docId: number) =>
    request<void>(`/api/workspaces/${wsId}/documents/${docId}`, { method: "DELETE" }),

  search: (wsId: number, query: string, mode: "hybrid" | "keyword" | "semantic") =>
    request<SearchResponse>(`/api/workspaces/${wsId}/search`, {
      method: "POST",
      body: JSON.stringify({ query, mode, top_k: 6 }),
    }),

  ask: (wsId: number, question: string) =>
    request<AskResponse>(`/api/workspaces/${wsId}/ask`, {
      method: "POST",
      body: JSON.stringify({ question, top_k: 5 }),
    }),

  graph: (wsId: number, q: string) =>
    request<GraphSearchResponse>(`/api/workspaces/${wsId}/graph?q=${encodeURIComponent(q)}`),

  listNotes: (wsId: number) => request<SavedNote[]>(`/api/workspaces/${wsId}/notes`),

  saveNote: (wsId: number, payload: { topic: string; fact: string; source_document_id?: number | null }) =>
    request<SavedNote>(`/api/workspaces/${wsId}/notes`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  deleteNote: (wsId: number, noteId: number) =>
    request<void>(`/api/workspaces/${wsId}/notes/${noteId}`, { method: "DELETE" }),

  listTokens: (wsId: number) => request<ConnectionToken[]>(`/api/auth/workspaces/${wsId}/tokens`),

  createToken: (wsId: number, payload: { name: string; scope: "read_only" | "read_write" }) =>
    request<ConnectionTokenCreated>(`/api/auth/workspaces/${wsId}/tokens`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  revokeToken: (tokenId: number) =>
    request<void>(`/api/auth/tokens/${tokenId}`, { method: "DELETE" }),
};
