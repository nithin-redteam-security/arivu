from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context, require_workspace_access
from app.database import get_db
from app.models import Document, DocumentChunk, DocumentPermission, User
from app.rag.retriever import get_accessible_document_ids, index_document, user_can_read_document
from app.schemas import DocumentAclUpdate, DocumentCreate, DocumentDetail, DocumentSummary

router = APIRouter(prefix="/api/workspaces/{workspace_id}/documents", tags=["documents"])


def _to_summary(db: Session, doc: Document) -> DocumentSummary:
    owner = db.query(User).filter(User.id == doc.owner_id).first()
    chunk_count = db.query(DocumentChunk).filter(DocumentChunk.document_id == doc.id).count()
    allowed_ids = [
        p.user_id
        for p in db.query(DocumentPermission).filter(DocumentPermission.document_id == doc.id).all()
    ]
    excerpt = doc.content[:180].replace("\n", " ").strip()
    if len(doc.content) > 180:
        excerpt += "..."
    return DocumentSummary(
        id=doc.id,
        workspace_id=doc.workspace_id,
        owner_id=doc.owner_id,
        owner_name=owner.full_name if owner else "Unknown",
        title=doc.title,
        doc_type=doc.doc_type,
        visibility=doc.visibility,
        source=doc.source,
        tags=doc.tags or [],
        excerpt=excerpt,
        chunk_count=chunk_count,
        allowed_user_ids=allowed_ids,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


@router.get("", response_model=list[DocumentSummary])
def list_documents(
    workspace_id: int,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(workspace_id, ctx, db)
    accessible_ids = get_accessible_document_ids(db, workspace_id, ctx.user.id)
    if not accessible_ids:
        return []
    docs = (
        db.query(Document)
        .filter(Document.workspace_id == workspace_id, Document.id.in_(accessible_ids))
        .order_by(Document.updated_at.desc())
        .all()
    )
    return [_to_summary(db, d) for d in docs]


@router.post("", response_model=DocumentDetail, status_code=status.HTTP_201_CREATED)
def create_document(
    workspace_id: int,
    payload: DocumentCreate,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    member = require_workspace_access(workspace_id, ctx, db, require_write_scope=True)
    if member.role == "viewer":
        raise HTTPException(status_code=403, detail="Viewers cannot create documents")

    doc = Document(
        workspace_id=workspace_id,
        owner_id=ctx.user.id,
        title=payload.title.strip(),
        content=payload.content.strip(),
        doc_type=payload.doc_type,
        visibility=payload.visibility,
        source=payload.source,
        tags=[t.strip() for t in payload.tags if t.strip()],
    )
    db.add(doc)
    db.flush()

    if payload.visibility == "restricted":
        for uid in set(payload.allowed_user_ids):
            if uid != ctx.user.id:
                db.add(DocumentPermission(document_id=doc.id, user_id=uid, access="read"))

    index_document(db, doc)
    db.commit()
    db.refresh(doc)
    summary = _to_summary(db, doc)
    return DocumentDetail(**summary.model_dump(), content=doc.content)


@router.post("/upload", response_model=DocumentDetail, status_code=status.HTTP_201_CREATED)
async def upload_document(
    workspace_id: int,
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    visibility: str = Form(default="workspace"),
    tags: str = Form(default=""),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    member = require_workspace_access(workspace_id, ctx, db, require_write_scope=True)
    if member.role == "viewer":
        raise HTTPException(status_code=403, detail="Viewers cannot upload documents")
    if visibility not in {"workspace", "restricted", "private"}:
        raise HTTPException(status_code=400, detail="Invalid visibility")

    raw = await file.read()
    if len(raw) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File too large (max 5 MB)")
    try:
        content = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="Only UTF-8 text/markdown files are supported") from exc

    doc_title = (title or file.filename or "Uploaded Document").strip()
    tag_list = [t.strip() for t in tags.split(",") if t.strip()]

    doc = Document(
        workspace_id=workspace_id,
        owner_id=ctx.user.id,
        title=doc_title,
        content=content.strip(),
        doc_type="upload",
        visibility=visibility,
        source="upload",
        tags=tag_list,
    )
    db.add(doc)
    db.flush()
    index_document(db, doc)
    db.commit()
    db.refresh(doc)
    summary = _to_summary(db, doc)
    return DocumentDetail(**summary.model_dump(), content=doc.content)


@router.get("/{document_id}", response_model=DocumentDetail)
def read_document(
    workspace_id: int,
    document_id: int,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(workspace_id, ctx, db)
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.workspace_id == workspace_id)
        .first()
    )
    if not doc or not user_can_read_document(db, doc, ctx.user.id):
        # Return 404 to prevent leaking existence of restricted/private documents
        raise HTTPException(status_code=404, detail="Document not found")

    summary = _to_summary(db, doc)
    return DocumentDetail(**summary.model_dump(), content=doc.content)


@router.put("/{document_id}/acl", response_model=DocumentSummary)
def update_document_acl(
    workspace_id: int,
    document_id: int,
    payload: DocumentAclUpdate,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    member = require_workspace_access(workspace_id, ctx, db, require_write_scope=True)
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.workspace_id == workspace_id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.owner_id != ctx.user.id and member.role not in {"owner", "admin"}:
        raise HTTPException(status_code=403, detail="Only the owner or workspace admin can update ACL")

    doc.visibility = payload.visibility
    db.query(DocumentPermission).filter(DocumentPermission.document_id == doc.id).delete()
    if payload.visibility == "restricted":
        for uid in set(payload.allowed_user_ids):
            if uid != doc.owner_id:
                db.add(DocumentPermission(document_id=doc.id, user_id=uid, access="read"))
    db.commit()
    db.refresh(doc)
    return _to_summary(db, doc)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    workspace_id: int,
    document_id: int,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    member = require_workspace_access(workspace_id, ctx, db, require_write_scope=True)
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.workspace_id == workspace_id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.owner_id != ctx.user.id and member.role not in {"owner", "admin"}:
        raise HTTPException(status_code=403, detail="Only the owner or workspace admin can delete")
    db.delete(doc)
    db.commit()
