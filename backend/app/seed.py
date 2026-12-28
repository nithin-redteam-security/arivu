from sqlalchemy.orm import Session

from app.models import Document, DocumentPermission, SavedNote, User, Workspace, WorkspaceMember
from app.rag.retriever import index_document
from app.security import hash_password


def seed_demo_data(db: Session) -> None:
    """Seed a demo workspace illustrating permission-aware RAG isolation."""
    if db.query(User).count() > 0:
        return

    priya = User(
        email="priya@arivu.dev",
        full_name="Priya Raman",
        password_hash=hash_password("demo1234"),
    )
    karthik = User(
        email="karthik@arivu.dev",
        full_name="Karthik Selvam",
        password_hash=hash_password("demo1234"),
    )
    db.add_all([priya, karthik])
    db.flush()

    ws = Workspace(
        name="Acme Security",
        slug="acme-security",
        description="Shared engineering decisions, runbooks, and security notes.",
        created_by=priya.id,
    )
    db.add(ws)
    db.flush()

    db.add_all(
        [
            WorkspaceMember(workspace_id=ws.id, user_id=priya.id, role="owner"),
            WorkspaceMember(workspace_id=ws.id, user_id=karthik.id, role="member"),
        ]
    )

    sample_docs = [
        Document(
            workspace_id=ws.id,
            owner_id=priya.id,
            title="API Auth Architecture Decision",
            doc_type="decision",
            visibility="workspace",
            source="manual",
            tags=["auth", "security", "architecture"],
            content=(
                "Owner: Priya Raman\n"
                "Decision: All external AI assistants must authenticate using workspace-scoped bearer tokens hashed with SHA-256.\n\n"
                "Arivu enforces read_only and read_write scopes on every MCP connection. "
                "Priya Raman approved token revocation taking effect immediately without waiting for JWT expiration. "
                "Backend Gateway uses FastAPI and depends on PostgreSQL for durable audit metadata."
            ),
        ),
        Document(
            workspace_id=ws.id,
            owner_id=karthik.id,
            title="Incident Response Runbook",
            doc_type="runbook",
            visibility="workspace",
            source="manual",
            tags=["incident", "ops", "runbook"],
            content=(
                "Owner: Karthik Selvam\n"
                "Decision: Rotate compromised API tokens within 10 minutes and record the timeline in the workspace.\n\n"
                "Step 1: Open Connected Apps & Keys in Arivu and revoke the affected token.\n"
                "Step 2: Karthik Selvam reviewed the access logs and verifies no unauthorized queries occurred.\n"
                "Step 3: Publish a short postmortem document tagged with incident."
            ),
        ),
        Document(
            workspace_id=ws.id,
            owner_id=priya.id,
            title="Executive Q4 Acquisition Plan",
            doc_type="spec",
            visibility="restricted",
            source="manual",
            tags=["confidential", "leadership"],
            content=(
                "Owner: Priya Raman\n"
                "Decision: Keep Project Kaveri acquisition budget confidential at $4.2M until board sign-off.\n\n"
                "This document is restricted strictly to workspace owners and explicitly granted reviewers. "
                "Non-granted members must never see Project Kaveri in search, Ask answers, or the knowledge graph."
            ),
        ),
        Document(
            workspace_id=ws.id,
            owner_id=priya.id,
            title="Priya Private Hiring Notes",
            doc_type="note",
            visibility="private",
            source="manual",
            tags=["private", "hiring"],
            content=(
                "Owner: Priya Raman\n"
                "Salary band approval for Staff Security Engineer is held privately until final interview calibration. "
                "Secret phrase: lotus-vault-99."
            ),
        ),
        Document(
            workspace_id=ws.id,
            owner_id=karthik.id,
            title="RAG Indexing Notes",
            doc_type="note",
            visibility="workspace",
            source="manual",
            tags=["rag", "search", "embeddings"],
            content=(
                "Owner: Karthik Selvam\n"
                "Arivu splits markdown documents into 500-character overlapping chunks and computes hybrid keyword plus vector scores. "
                "RAG Retriever depends on Permission Filter before ranking any candidate chunk so unauthorized documents never reach the LLM."
            ),
        ),
    ]

    for doc in sample_docs:
        db.add(doc)
        db.flush()
        index_document(db, doc)

    # No explicit ACL grant for Karthik on the restricted doc -> demonstrates strict isolation.
    # (Owners can grant him access anytime from the UI.)
    db.add(
        SavedNote(
            workspace_id=ws.id,
            user_id=priya.id,
            topic="Token Security",
            fact="Always hash MCP connection tokens with SHA-256 and enforce read_only scope by default.",
            source_document_id=sample_docs[0].id,
        )
    )
    db.add(
        SavedNote(
            workspace_id=ws.id,
            user_id=karthik.id,
            topic="Incident SLA",
            fact="Revoke compromised tokens within 10 minutes via Connected Apps & Keys.",
            source_document_id=sample_docs[1].id,
        )
    )

    _ = DocumentPermission  # explicit import for clarity
    db.commit()
