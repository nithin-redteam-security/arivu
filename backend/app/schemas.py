from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field


# --- Auth ---
class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    full_name: str = Field(..., min_length=1, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)


class LoginRequest(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    created_at: datetime

    model_config = {"from_attributes": True}


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# --- Workspaces ---
class WorkspaceCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    description: str = ""


class WorkspaceMemberOut(BaseModel):
    user_id: int
    email: str
    full_name: str
    role: str


class WorkspaceMemberAdd(BaseModel):
    email: str
    role: Literal["admin", "member", "viewer"] = "member"


class WorkspaceOut(BaseModel):
    id: int
    name: str
    slug: str
    description: str
    role: str
    document_count: int = 0
    created_at: datetime


# --- Documents ---
class DocumentCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    content: str = Field(..., min_length=1)
    doc_type: Literal["note", "decision", "runbook", "spec", "upload"] = "note"
    visibility: Literal["workspace", "restricted", "private"] = "workspace"
    source: str = "manual"
    tags: list[str] = Field(default_factory=list)
    allowed_user_ids: list[int] = Field(default_factory=list)


class DocumentAclUpdate(BaseModel):
    visibility: Literal["workspace", "restricted", "private"]
    allowed_user_ids: list[int] = Field(default_factory=list)


class DocumentSummary(BaseModel):
    id: int
    workspace_id: int
    owner_id: int
    owner_name: str
    title: str
    doc_type: str
    visibility: str
    source: str
    tags: list[str]
    excerpt: str
    chunk_count: int
    allowed_user_ids: list[int]
    created_at: datetime
    updated_at: datetime


class DocumentDetail(DocumentSummary):
    content: str


# --- Search / Ask / Knowledge Graph ---
class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=1000)
    mode: Literal["hybrid", "keyword", "semantic"] = "hybrid"
    top_k: int = Field(default=5, ge=1, le=20)


class CitationHit(BaseModel):
    document_id: int
    document_title: str
    visibility: str
    chunk_index: int
    snippet: str
    score: float
    keyword_score: float
    semantic_score: float


class SearchResponse(BaseModel):
    query: str
    mode: str
    hits: list[CitationHit]
    total_accessible_docs: int


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=12)


class AskResponse(BaseModel):
    question: str
    answer: str
    provider: str
    citations: list[CitationHit]
    total_accessible_docs: int


class GraphEntityOut(BaseModel):
    id: int
    document_id: int
    document_title: str
    name: str
    entity_type: str
    excerpt: str


class GraphRelationOut(BaseModel):
    id: int
    document_id: int
    document_title: str
    source_name: str
    relation_type: str
    target_name: str
    excerpt: str


class GraphSearchResponse(BaseModel):
    query: str
    entities: list[GraphEntityOut]
    relations: list[GraphRelationOut]


# --- Saved Notes (Durable Facts) ---
class SavedNoteCreate(BaseModel):
    topic: str = Field(..., min_length=1, max_length=160)
    fact: str = Field(..., min_length=1, max_length=4000)
    source_document_id: int | None = None


class SavedNoteOut(BaseModel):
    id: int
    workspace_id: int
    topic: str
    fact: str
    source_document_id: int | None
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Connection Tokens (OAuth-style scoped MCP keys) ---
class ConnectionTokenCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    scope: Literal["read_only", "read_write"] = "read_only"


class ConnectionTokenOut(BaseModel):
    id: int
    workspace_id: int
    name: str
    token_prefix: str
    scope: str
    revoked: bool
    last_used_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ConnectionTokenCreated(ConnectionTokenOut):
    plain_token: str
