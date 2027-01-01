"""
Arivu MCP Server (Model Context Protocol).

Connects Claude or any MCP-compatible AI client to your Arivu workspace using
a scoped bearer token (`read_only` or `read_write`). Every call goes through
Arivu's permission-aware FastAPI backend so the AI never sees documents you
cannot open.

Usage:
    ARIVU_API_URL=http://localhost:8000 ARIVU_TOKEN=arv_... python -m mcp_server.server
"""

import os
import sys
import httpx
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

API_URL = os.environ.get("ARIVU_API_URL", "http://localhost:8000").rstrip("/")
TOKEN = os.environ.get("ARIVU_TOKEN", "").strip()

mcp = FastMCP("arivu")


def _headers() -> dict[str, str]:
    if not TOKEN:
        raise RuntimeError("ARIVU_TOKEN environment variable is required.")
    return {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}


def _get_workspace_id(workspace_id: int | None) -> int:
    if workspace_id is not None:
        return workspace_id
    with httpx.Client(timeout=15.0) as client:
        r = client.get(f"{API_URL}/api/workspaces", headers=_headers())
        r.raise_for_status()
        items = r.json()
        if not items:
            raise RuntimeError("No accessible workspace found for this token.")
        return int(items[0]["id"])


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False))
def arivu_search(query: str, mode: str = "hybrid", top_k: int = 5, workspace_id: int | None = None) -> dict:
    """Search your Arivu workspace by keyword, semantic meaning, or hybrid mode."""
    ws_id = _get_workspace_id(workspace_id)
    with httpx.Client(timeout=20.0) as client:
        r = client.post(
            f"{API_URL}/api/workspaces/{ws_id}/search",
            headers=_headers(),
            json={"query": query, "mode": mode, "top_k": top_k},
        )
        r.raise_for_status()
        return r.json()


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False))
def arivu_read_document(document_id: int, workspace_id: int | None = None) -> dict:
    """Read a full document by ID if your permissions allow access."""
    ws_id = _get_workspace_id(workspace_id)
    with httpx.Client(timeout=20.0) as client:
        r = client.get(
            f"{API_URL}/api/workspaces/{ws_id}/documents/{document_id}",
            headers=_headers(),
        )
        r.raise_for_status()
        return r.json()


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False))
def arivu_ask(question: str, top_k: int = 5, workspace_id: int | None = None) -> dict:
    """Ask your Arivu workspace a question and get a grounded answer with document citations."""
    ws_id = _get_workspace_id(workspace_id)
    with httpx.Client(timeout=30.0) as client:
        r = client.post(
            f"{API_URL}/api/workspaces/{ws_id}/ask",
            headers=_headers(),
            json={"question": question, "top_k": top_k},
        )
        r.raise_for_status()
        return r.json()


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False))
def arivu_graph_search(query: str = "", workspace_id: int | None = None) -> dict:
    """Search the permission-filtered knowledge graph for entities and relations."""
    ws_id = _get_workspace_id(workspace_id)
    with httpx.Client(timeout=20.0) as client:
        r = client.get(
            f"{API_URL}/api/workspaces/{ws_id}/graph",
            headers=_headers(),
            params={"q": query},
        )
        r.raise_for_status()
        return r.json()


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False))
def arivu_list_notes(workspace_id: int | None = None) -> list:
    """List your saved private durable facts / topic notes in the workspace."""
    ws_id = _get_workspace_id(workspace_id)
    with httpx.Client(timeout=20.0) as client:
        r = client.get(f"{API_URL}/api/workspaces/{ws_id}/notes", headers=_headers())
        r.raise_for_status()
        return r.json()


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False))
def arivu_save_note(
    topic: str,
    fact: str,
    source_document_id: int | None = None,
    workspace_id: int | None = None,
) -> dict:
    """Save a durable fact to a private topic note (requires read_write token scope)."""
    ws_id = _get_workspace_id(workspace_id)
    with httpx.Client(timeout=20.0) as client:
        r = client.post(
            f"{API_URL}/api/workspaces/{ws_id}/notes",
            headers=_headers(),
            json={
                "topic": topic,
                "fact": fact,
                "source_document_id": source_document_id,
            },
        )
        r.raise_for_status()
        return r.json()


if __name__ == "__main__":
    if not TOKEN:
        print("Error: set ARIVU_TOKEN before starting the Arivu MCP server.", file=sys.stderr)
        sys.exit(1)
    mcp.run()
