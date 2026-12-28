# Arivu Architecture

## High-Level Flow

```mermaid
flowchart LR
    U[User / React UI] --> API[FastAPI Backend]
    C[Claude / MCP Client] --> MCP[Arivu MCP Server]
    MCP -->|Scoped Bearer Token| API
    API --> SEC[Auth & RBAC / ACL Layer]
    SEC --> DB[(SQLite / PostgreSQL + pgvector)]
    SEC --> RAG[Permission-Aware RAG Engine]
    RAG --> EMB[Embeddings: Gemini / OpenAI / Local]
    RAG --> LLM[Answerer: Gemini / OpenAI / Anthropic / Local]
```

## Security Boundaries

- **JWT Auth** protects interactive web sessions.
- **Scoped Connection Tokens (`arv_...`)** protect MCP and external integrations. Only the SHA-256 hash is stored in the database. Each token is locked to one workspace and one scope (`read_only` or `read_write`).
- **Pre-retrieval ACL enforcement** lives in `backend/app/rag/retriever.py` (`get_accessible_document_ids`). Every endpoint (`search`, `ask`, `graph`, `read_document`) calls this helper first.
- **Token scope enforcement**: `save_note` rejects `read_only` tokens with HTTP `403`.

## Database Schema

- `users`: accounts and password hashes (PBKDF2-SHA256)
- `workspaces`: isolated knowledge tenants
- `workspace_members`: `(workspace_id, user_id, role)`
- `documents`: title, content, doc_type, visibility, source, tags, owner_id
- `document_permissions`: explicit `(document_id, user_id, access)` grants for `restricted` documents
- `document_chunks`: chunk text, chunk index, token count, JSON embedding vector
- `graph_entities`: extracted `person` / `project` / `decision` / `system` nodes linked to `document_id`
- `graph_relations`: directed `(source_entity, relation_type, target_entity, evidence_excerpt, document_id)` edges
- `saved_notes`: private user topic notes and durable facts
- `connection_tokens`: hashed OAuth-style scoped tokens (`read_only` / `read_write`)
