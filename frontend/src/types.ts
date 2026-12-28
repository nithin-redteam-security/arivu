export interface User {
  id: number;
  email: string;
  full_name: string;
  created_at: string;
}

export interface Workspace {
  id: number;
  name: string;
  slug: string;
  description: string;
  role: string;
  document_count: number;
  created_at: string;
}

export interface WorkspaceMember {
  user_id: number;
  email: string;
  full_name: string;
  role: string;
}

export interface DocumentSummary {
  id: number;
  workspace_id: number;
  owner_id: number;
  owner_name: string;
  title: string;
  doc_type: string;
  visibility: "workspace" | "restricted" | "private";
  source: string;
  tags: string[];
  excerpt: string;
  chunk_count: number;
  allowed_user_ids: number[];
  created_at: string;
  updated_at: string;
}

export interface DocumentDetail extends DocumentSummary {
  content: string;
}

export interface CitationHit {
  document_id: number;
  document_title: string;
  visibility: string;
  chunk_index: number;
  snippet: string;
  score: number;
  keyword_score: number;
  semantic_score: number;
}

export interface SearchResponse {
  query: string;
  mode: string;
  hits: CitationHit[];
  total_accessible_docs: number;
}

export interface AskResponse {
  question: string;
  answer: string;
  provider: string;
  citations: CitationHit[];
  total_accessible_docs: number;
}

export interface GraphEntity {
  id: number;
  document_id: number;
  document_title: string;
  name: string;
  entity_type: string;
  excerpt: string;
}

export interface GraphRelation {
  id: number;
  document_id: number;
  document_title: string;
  source_name: string;
  relation_type: string;
  target_name: string;
  excerpt: string;
}

export interface GraphSearchResponse {
  query: string;
  entities: GraphEntity[];
  relations: GraphRelation[];
}

export interface SavedNote {
  id: number;
  workspace_id: number;
  topic: string;
  fact: string;
  source_document_id: number | null;
  created_at: string;
}

export interface ConnectionToken {
  id: number;
  workspace_id: number;
  name: string;
  token_prefix: string;
  scope: "read_only" | "read_write";
  revoked: boolean;
  last_used_at: string | null;
  created_at: string;
}

export interface ConnectionTokenCreated extends ConnectionToken {
  plain_token: string;
}

export type ActiveTab = "ask" | "search" | "documents" | "graph" | "notes" | "connections";
