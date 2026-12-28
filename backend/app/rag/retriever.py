from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.models import (
    Document,
    DocumentChunk,
    DocumentPermission,
    GraphEntity,
    GraphRelation,
    WorkspaceMember,
)
from app.rag.chunker import chunk_text, estimate_tokens
from app.rag.embeddings import cosine_similarity, embed_text, tokenize
from app.rag.graph import rebuild_graph_for_document
from app.schemas import CitationHit, GraphEntityOut, GraphRelationOut


def get_membership_role(db: Session, workspace_id: int, user_id: int) -> str | None:
    member = (
        db.query(WorkspaceMember)
        .filter(WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == user_id)
        .first()
    )
    return member.role if member else None


def get_accessible_document_ids(db: Session, workspace_id: int, user_id: int) -> list[int]:
    """
    CORE SECURITY INVARIANT:
    Resolve the exact list of document IDs the user is allowed to read BEFORE
    performing any keyword search, vector similarity, graph lookup, or LLM call.
    """
    role = get_membership_role(db, workspace_id, user_id)
    if not role:
        return []

    # Private docs are strictly owner-only, even for workspace admins.
    if role in {"owner", "admin"}:
        rows = (
            db.query(Document.id)
            .filter(
                Document.workspace_id == workspace_id,
                or_(
                    Document.visibility.in_(["workspace", "restricted"]),
                    and_(Document.visibility == "private", Document.owner_id == user_id),
                ),
            )
            .all()
        )
        return [r[0] for r in rows]

    acl_doc_ids = select(DocumentPermission.document_id).where(
        DocumentPermission.user_id == user_id
    )

    rows = (
        db.query(Document.id)
        .filter(
            Document.workspace_id == workspace_id,
            or_(
                Document.visibility == "workspace",
                and_(Document.visibility == "private", Document.owner_id == user_id),
                and_(
                    Document.visibility == "restricted",
                    or_(Document.owner_id == user_id, Document.id.in_(acl_doc_ids)),
                ),
            ),
        )
        .all()
    )
    return [r[0] for r in rows]


def user_can_read_document(db: Session, doc: Document, user_id: int) -> bool:
    role = get_membership_role(db, doc.workspace_id, user_id)
    if not role:
        return False
    if doc.visibility == "workspace":
        return True
    if doc.visibility == "private":
        return doc.owner_id == user_id
    if doc.visibility == "restricted":
        if doc.owner_id == user_id or role in {"owner", "admin"}:
            return True
        grant = (
            db.query(DocumentPermission)
            .filter(DocumentPermission.document_id == doc.id, DocumentPermission.user_id == user_id)
            .first()
        )
        return grant is not None
    return False


def index_document(db: Session, doc: Document) -> int:
    """Chunk, embed, and extract knowledge graph for a document."""
    db.query(DocumentChunk).filter(DocumentChunk.document_id == doc.id).delete()

    pieces = chunk_text(doc.content)
    if not pieces:
        pieces = [doc.content.strip()]

    for idx, piece in enumerate(pieces):
        combined = f"{doc.title}\n{piece}"
        db.add(
            DocumentChunk(
                document_id=doc.id,
                workspace_id=doc.workspace_id,
                chunk_index=idx,
                content=piece,
                token_count=estimate_tokens(piece),
                embedding=embed_text(combined),
            )
        )

    rebuild_graph_for_document(db, doc)
    return len(pieces)


def _keyword_score(query: str, query_tokens: set[str], doc_title: str, chunk_text_val: str) -> float:
    if not query_tokens:
        return 0.0
    haystack = f"{doc_title} {chunk_text_val}".lower()
    hay_tokens = set(tokenize(haystack))
    overlap = len(query_tokens & hay_tokens) / len(query_tokens)
    phrase_bonus = 0.25 if query.lower().strip() in haystack else 0.0
    title_bonus = 0.15 if query_tokens & set(tokenize(doc_title)) else 0.0
    return min(1.0, round(overlap * 0.75 + phrase_bonus + title_bonus, 4))


def search_workspace(
    db: Session,
    workspace_id: int,
    user_id: int,
    query: str,
    mode: str = "hybrid",
    top_k: int = 5,
) -> tuple[list[CitationHit], int]:
    """
    Search strictly inside documents the user is authorized to read.
    """
    accessible_ids = get_accessible_document_ids(db, workspace_id, user_id)
    total_accessible = len(accessible_ids)
    if not accessible_ids:
        return [], 0

    rows = (
        db.query(DocumentChunk, Document)
        .join(Document, Document.id == DocumentChunk.document_id)
        .filter(
            DocumentChunk.workspace_id == workspace_id,
            DocumentChunk.document_id.in_(accessible_ids),
        )
        .all()
    )

    query_tokens = set(tokenize(query))
    query_vec = embed_text(query) if mode in {"hybrid", "semantic"} else []

    scored: list[CitationHit] = []
    for chunk, doc in rows:
        kw = _keyword_score(query, query_tokens, doc.title, chunk.content)
        sem = cosine_similarity(query_vec, chunk.embedding or []) if query_vec else 0.0

        if mode == "keyword":
            final_score = kw
        elif mode == "semantic":
            final_score = sem
        else:
            final_score = round(0.55 * kw + 0.45 * sem, 4)

        if final_score <= 0.02:
            continue

        scored.append(
            CitationHit(
                document_id=doc.id,
                document_title=doc.title,
                visibility=doc.visibility,
                chunk_index=chunk.chunk_index,
                snippet=chunk.content[:420],
                score=round(final_score, 4),
                keyword_score=round(kw, 4),
                semantic_score=round(sem, 4),
            )
        )

    scored.sort(key=lambda h: h.score, reverse=True)
    return scored[:top_k], total_accessible


def search_graph(
    db: Session,
    workspace_id: int,
    user_id: int,
    query: str,
    limit: int = 20,
) -> tuple[list[GraphEntityOut], list[GraphRelationOut]]:
    """Query knowledge graph entities and relations filtered by document ACL."""
    accessible_ids = get_accessible_document_ids(db, workspace_id, user_id)
    if not accessible_ids:
        return [], []

    q = f"%{query.strip()}%" if query.strip() else "%"

    ent_rows = (
        db.query(GraphEntity, Document.title)
        .join(Document, Document.id == GraphEntity.document_id)
        .filter(
            GraphEntity.workspace_id == workspace_id,
            GraphEntity.document_id.in_(accessible_ids),
            or_(GraphEntity.name.ilike(q), GraphEntity.excerpt.ilike(q)),
        )
        .limit(limit)
        .all()
    )

    rel_rows = (
        db.query(GraphRelation, Document.title)
        .join(Document, Document.id == GraphRelation.document_id)
        .filter(
            GraphRelation.workspace_id == workspace_id,
            GraphRelation.document_id.in_(accessible_ids),
            or_(
                GraphRelation.source_name.ilike(q),
                GraphRelation.target_name.ilike(q),
                GraphRelation.relation_type.ilike(q),
                GraphRelation.excerpt.ilike(q),
            ),
        )
        .limit(limit)
        .all()
    )

    entities = [
        GraphEntityOut(
            id=e.id,
            document_id=e.document_id,
            document_title=title,
            name=e.name,
            entity_type=e.entity_type,
            excerpt=e.excerpt,
        )
        for e, title in ent_rows
    ]
    relations = [
        GraphRelationOut(
            id=r.id,
            document_id=r.document_id,
            document_title=title,
            source_name=r.source_name,
            relation_type=r.relation_type,
            target_name=r.target_name,
            excerpt=r.excerpt,
        )
        for r, title in rel_rows
    ]
    return entities, relations
