"""
Security & RAG isolation tests for Arivu.

These tests prove the core invariant:
unauthorized users (and read-only tokens) can NEVER read, search, ask about,
or traverse restricted/private documents.
"""

import os
import tempfile

# Use an isolated temporary SQLite database for tests BEFORE importing app.
_TMP_DB = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_TMP_DB.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DB.name}"
os.environ["SEED_DEMO_DATA"] = "true"

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402


def _login(client: TestClient, email: str, password: str = "demo1234") -> str:
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_permission_isolation_across_read_search_ask_and_graph():
    with TestClient(app) as client:
        priya_tok = _login(client, "priya@arivu.dev")
        karthik_tok = _login(client, "karthik@arivu.dev")

        ws_list = client.get("/api/workspaces", headers=_auth(priya_tok)).json()
        ws_id = ws_list[0]["id"]

        priya_docs = client.get(f"/api/workspaces/{ws_id}/documents", headers=_auth(priya_tok)).json()
        karthik_docs = client.get(
            f"/api/workspaces/{ws_id}/documents", headers=_auth(karthik_tok)
        ).json()

        # Priya (owner) sees all 5 seeded docs; Karthik (member) sees only 3 workspace docs.
        assert len(priya_docs) == 5
        assert len(karthik_docs) == 3

        restricted_doc = next(d for d in priya_docs if d["visibility"] == "restricted")
        private_doc = next(d for d in priya_docs if d["visibility"] == "private")

        # Direct read returns 404 (no existence leak)
        assert (
            client.get(
                f"/api/workspaces/{ws_id}/documents/{restricted_doc['id']}",
                headers=_auth(karthik_tok),
            ).status_code
            == 404
        )
        assert (
            client.get(
                f"/api/workspaces/{ws_id}/documents/{private_doc['id']}",
                headers=_auth(karthik_tok),
            ).status_code
            == 404
        )

        # Search for restricted secret "Kaveri"
        priya_search = client.post(
            f"/api/workspaces/{ws_id}/search",
            headers=_auth(priya_tok),
            json={"query": "Project Kaveri acquisition budget", "mode": "hybrid"},
        ).json()
        karthik_search = client.post(
            f"/api/workspaces/{ws_id}/search",
            headers=_auth(karthik_tok),
            json={"query": "Project Kaveri acquisition budget", "mode": "hybrid"},
        ).json()

        assert any(h["document_id"] == restricted_doc["id"] for h in priya_search["hits"])
        assert all(h["document_id"] != restricted_doc["id"] for h in karthik_search["hits"])

        # Ask for private secret "lotus-vault-99"
        priya_ask = client.post(
            f"/api/workspaces/{ws_id}/ask",
            headers=_auth(priya_tok),
            json={"question": "What is the secret phrase lotus-vault-99?"},
        ).json()
        karthik_ask = client.post(
            f"/api/workspaces/{ws_id}/ask",
            headers=_auth(karthik_tok),
            json={"question": "What is the secret phrase lotus-vault-99?"},
        ).json()

        assert "lotus-vault-99" in priya_ask["answer"]
        assert "lotus-vault-99" not in karthik_ask["answer"]

        # Knowledge graph must also filter out restricted doc
        priya_graph = client.get(
            f"/api/workspaces/{ws_id}/graph?q=Kaveri", headers=_auth(priya_tok)
        ).json()
        karthik_graph = client.get(
            f"/api/workspaces/{ws_id}/graph?q=Kaveri", headers=_auth(karthik_tok)
        ).json()

        assert len(priya_graph["entities"]) + len(priya_graph["relations"]) > 0
        assert len(karthik_graph["entities"]) == 0
        assert len(karthik_graph["relations"]) == 0


def test_scoped_connection_tokens_and_revocation():
    with TestClient(app) as client:
        karthik_tok = _login(client, "karthik@arivu.dev")
        ws_id = client.get("/api/workspaces", headers=_auth(karthik_tok)).json()[0]["id"]

        # Create a read_only MCP token
        ro_resp = client.post(
            f"/api/auth/workspaces/{ws_id}/tokens",
            headers=_auth(karthik_tok),
            json={"name": "RO Claude", "scope": "read_only"},
        )
        assert ro_resp.status_code == 201
        ro_data = ro_resp.json()
        ro_token = ro_data["plain_token"]

        # Can search with read_only token
        search_r = client.post(
            f"/api/workspaces/{ws_id}/search",
            headers=_auth(ro_token),
            json={"query": "incident", "mode": "hybrid"},
        )
        assert search_r.status_code == 200

        # Cannot save a durable note with read_only token
        save_r = client.post(
            f"/api/workspaces/{ws_id}/notes",
            headers=_auth(ro_token),
            json={"topic": "Test", "fact": "Should be rejected"},
        )
        assert save_r.status_code == 403

        # Create a read_write MCP token -> saving works
        rw_resp = client.post(
            f"/api/auth/workspaces/{ws_id}/tokens",
            headers=_auth(karthik_tok),
            json={"name": "RW Claude", "scope": "read_write"},
        )
        rw_token = rw_resp.json()["plain_token"]
        rw_save = client.post(
            f"/api/workspaces/{ws_id}/notes",
            headers=_auth(rw_token),
            json={"topic": "MCP Fact", "fact": "Saved via read_write token"},
        )
        assert rw_save.status_code == 201

        # Revoke token -> immediate 401
        rev = client.delete(f"/api/auth/tokens/{ro_data['id']}", headers=_auth(karthik_tok))
        assert rev.status_code == 204
        after_rev = client.post(
            f"/api/workspaces/{ws_id}/search",
            headers=_auth(ro_token),
            json={"query": "incident", "mode": "hybrid"},
        )
        assert after_rev.status_code == 401
