# Arivu Methodology

Arivu implements a **permission-aware Retrieval-Augmented Generation (RAG)** pipeline designed for team knowledge.

```
Collect -> Chunk & Index -> Permission Filter -> Retrieve -> Grounded Answer with Citations -> Save Back -> Connect via MCP
```

## 1. Collect
Team knowledge is ingested into a governed workspace:
- Markdown notes, design docs, meeting decisions, incident postmortems
- File uploads (`.md`, `.txt`)
- Future connectors: Google Drive, Notion, Slack, GitHub

Every document carries explicit access metadata:
- `visibility`: `workspace` | `restricted` | `private`
- `owner_id`: creator of the document
- `DocumentPermission`: explicit user-level ACL grants for `restricted` documents

## 2. Chunk & Index
When a document is created or updated:
1. It is split into overlapping chunks (`CHUNK_SIZE=500`, `CHUNK_OVERLAP=80`) respecting paragraph boundaries.
2. Each chunk receives an embedding vector (Gemini, OpenAI, or local deterministic fallback vector).
3. Lightweight entity & relation extraction populates the workspace knowledge graph (people, projects, decisions, systems).

## 3. Permission Filter (Core Security Invariant)
Before **any** keyword search, vector similarity ranking, graph lookup, or LLM prompt construction, Arivu resolves the exact set of `document_id`s the calling user is allowed to read:
- `workspace`: visible to any member of the workspace
- `restricted`: visible to owner, workspace `owner`/`admin`, or users with an explicit `DocumentPermission` grant
- `private`: visible **only** to `owner_id`

Unauthorized documents are never retrieved, ranked, or leaked into the AI context window.

## 4. Retrieve
Hybrid ranking runs exclusively over authorized chunks:
- Lexical keyword score (token overlap + phrase bonus)
- Semantic cosine similarity score between query embedding and chunk embedding
- Combined score ranks the top-`k` chunks

## 5. Grounded Answer with Citations
The LLM (or local extractive synthesizer when no API key is set) receives only the authorized top-`k` chunks and is instructed to:
- Answer strictly using the provided excerpts
- Cite each fact with its document ID (`[doc:<id>]`)
- Explicitly say when the workspace does not contain enough authorized information

## 6. Save Back
Users (or AI clients granted `read_write` scope) can save durable facts to private topic notes so institutional memory compounds over time.

## 7. Connect via MCP
The Arivu MCP server exposes these capabilities (`search`, `read_document`, `ask`, `graph_search`, `list_notes`, `save_note`) using scoped workspace tokens (`read_only` or `read_write`) that can be revoked immediately from the UI.
