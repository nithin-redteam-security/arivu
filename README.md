# Arivu

**Permission-aware shared AI memory for teams.**

**Live:** https://arivu-lm2q.onrender.com
**Source:** https://github.com/nithin-redteam-security/arivu

[![M8ven Score](https://m8ven.ai/badge/mcp/nithin-redteam-security-arivu-8y9wce?v=d26119ce9c524734fa01ba4a4bd56937)](https://m8ven.ai/mcp/nithin-redteam-security-arivu-8y9wce?s=readme)

> The live app has no demo accounts — register your own account. Demo seeding is only for local runs with `SEED_DEMO_DATA=true`.

Arivu gives your team and AI assistants (via MCP) one governed workspace for notes, documents, decisions, and durable facts. Every search result, knowledge-graph excerpt, and AI-generated answer is **strictly filtered by the caller's permissions before retrieval and before any LLM sees the context**.

> **Core methodology:** `Collect -> Chunk & Index -> Permission Filter -> Retrieve -> Grounded Answer with Citations -> Save Back -> Connect via MCP`

## Features

- **Multi-workspace team memory** — Role-based workspaces (`owner`, `admin`, `member`, `viewer`).
- **Strict permission-aware RAG** — Documents support visibility levels (`workspace`, `restricted`, `private`) and per-user ACL grants. Unauthorized documents are excluded at the query layer before ranking or prompting the LLM.
- **Hybrid Search (Keyword + Semantic)** — Combines lexical keyword scoring with vector similarity embeddings. Works out-of-the-box with a local deterministic embedder, or plug in Gemini / OpenAI embeddings.
- **Grounded "Ask" with inline citations** — Answers are generated strictly from authorized chunks and cite every source document by ID (`[doc:id]`). Supports Gemini, OpenAI, Anthropic, or a zero-key local extractive fallback.
- **Knowledge Graph** — Automatically extracts people, projects, and decisions and their relationships from documents, filtered by document access permissions.
- **Durable Private Notes** — Users (and MCP clients with `read_write` scope) can save durable facts to private topic notes.
- **Scoped Connections (OAuth-style Tokens)** — Issue `read_only` or `read_write` workspace-scoped tokens for AI assistants and revoke them anytime.
- **MCP Server (`backend/mcp_server/server.py`)** — Exposes tools for Claude or any MCP-compatible client:
  - `arivu_search`
  - `arivu_read_document`
  - `arivu_ask`
  - `arivu_graph_search`
  - `arivu_list_notes`
  - `arivu_save_note` (requires `read_write` scope)
- **Clean React + Vite UI** — Ask, Search, Documents & ACLs, Knowledge Graph, Saved Notes, and Connected Apps & Keys.

## Architecture

```
arivu/
├── backend/
│   ├── app/
│   │   ├── api/            # FastAPI routes (auth, workspaces, documents, search/ask/graph, notes)
│   │   ├── rag/            # Chunking, embeddings, graph extraction, permission-aware retrieval, answering
│   │   ├── models.py       # SQLAlchemy models (users, workspaces, docs, ACLs, chunks, graph, notes, tokens)
│   │   ├── security.py     # Password hashing, JWT, scoped connection tokens
│   │   └── seed.py         # Demo workspace with public/restricted/private docs
│   ├── mcp_server/         # Python MCP server using the same permission-aware backend
│   └── tests/              # Security & RAG isolation tests
├── frontend/               # React + Vite + TypeScript dashboard
├── docs/                   # Methodology & architecture documentation
├── docker-compose.yml      # PostgreSQL (pgvector) + Backend + Frontend
└── .env.example
```

## Quick Start (Local, Zero External Keys Required)

### 1. Backend

```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

The API starts at `http://localhost:8000` (interactive docs at `http://localhost:8000/docs`).
With `SEED_DEMO_DATA=true`, Arivu seeds a demo workspace (`Acme Security`) with two accounts so you can immediately verify permission isolation:

| User | Email | Password | Role | Access |
|---|---|---|---|---|
| Priya (Owner) | `priya@arivu.dev` | `demo1234` | `owner` | Sees workspace, restricted, and her private docs |
| Karthik (Member) | `karthik@arivu.dev` | `demo1234` | `member` | Sees workspace docs only (restricted & private docs are completely hidden from search, Ask, and graph) |

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

### 3. Run with Docker Compose (PostgreSQL + pgvector)

```bash
cp .env.example .env
docker compose up --build
```

### 4. Run Tests

```bash
cd backend
pytest -v
```

### 5. Connect the MCP Server

1. Sign in to the Arivu UI -> **Connections** tab.
2. Create a connection token (`read_only` or `read_write`).
3. Run the MCP server (stdio transport) with that token:

```bash
ARIVU_API_URL=http://localhost:8000 ARIVU_TOKEN=<your_token> python -m mcp_server.server
```

Add it to your MCP client config (e.g., Claude Desktop):

```json
{
  "mcpServers": {
    "arivu": {
      "command": "python",
      "args": ["-m", "mcp_server.server"],
      "cwd": "/path/to/arivu/backend",
      "env": {
        "ARIVU_API_URL": "http://localhost:8000",
        "ARIVU_TOKEN": "arv_..."
      }
    }
  }
}
```

## Optional AI Providers

Set any of these in `.env` (or leave blank to use the built-in local fallback):

- `GEMINI_API_KEY` (uses Gemini for embeddings and grounded answers)
- `OPENAI_API_KEY` (uses OpenAI if Gemini is not set)
- `ANTHROPIC_API_KEY` (uses Claude for grounded answers)

## Security Design

1. **Deny by default:** Every document query checks workspace membership and visibility (`workspace`, `restricted` + explicit ACL, or `private` owner-only).
2. **Pre-retrieval filtering:** Permission filtering runs at the SQL/retrieval boundary **before** chunk scoring, graph traversal, or LLM context construction.
3. **Scoped external tokens:** MCP tokens are hashed at rest (SHA-256), scoped to a single workspace, and carry `read_only` or `read_write` permissions. Revocation takes effect immediately.
4. **No secret leakage:** Demo credentials are only seeded when `SEED_DEMO_DATA=true`.

## License

MIT — see [LICENSE](LICENSE).
