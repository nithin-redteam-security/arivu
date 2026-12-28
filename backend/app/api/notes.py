from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context, require_workspace_access
from app.database import get_db
from app.models import Document, SavedNote
from app.rag.retriever import user_can_read_document
from app.schemas import SavedNoteCreate, SavedNoteOut

router = APIRouter(prefix="/api/workspaces/{workspace_id}/notes", tags=["notes"])


@router.get("", response_model=list[SavedNoteOut])
def list_notes(
    workspace_id: int,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(workspace_id, ctx, db)
    rows = (
        db.query(SavedNote)
        .filter(SavedNote.workspace_id == workspace_id, SavedNote.user_id == ctx.user.id)
        .order_by(SavedNote.created_at.desc())
        .all()
    )
    return [SavedNoteOut.model_validate(r) for r in rows]


@router.post("", response_model=SavedNoteOut, status_code=status.HTTP_201_CREATED)
def save_note(
    workspace_id: int,
    payload: SavedNoteCreate,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(workspace_id, ctx, db, require_write_scope=True)

    source_doc_id = payload.source_document_id
    if source_doc_id is not None:
        doc = (
            db.query(Document)
            .filter(Document.id == source_doc_id, Document.workspace_id == workspace_id)
            .first()
        )
        if not doc or not user_can_read_document(db, doc, ctx.user.id):
            raise HTTPException(status_code=404, detail="Referenced source document not found")

    note = SavedNote(
        workspace_id=workspace_id,
        user_id=ctx.user.id,
        topic=payload.topic.strip(),
        fact=payload.fact.strip(),
        source_document_id=source_doc_id,
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    return SavedNoteOut.model_validate(note)


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(
    workspace_id: int,
    note_id: int,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(workspace_id, ctx, db, require_write_scope=True)
    note = (
        db.query(SavedNote)
        .filter(
            SavedNote.id == note_id,
            SavedNote.workspace_id == workspace_id,
            SavedNote.user_id == ctx.user.id,
        )
        .first()
    )
    if not note:
        raise HTTPException(status_code=404, detail="Note not found")
    db.delete(note)
    db.commit()
