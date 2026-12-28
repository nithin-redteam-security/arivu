import re
import secrets
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context, require_workspace_access
from app.database import get_db
from app.models import User, Workspace, WorkspaceMember
from app.rag.retriever import get_accessible_document_ids
from app.schemas import WorkspaceCreate, WorkspaceMemberAdd, WorkspaceMemberOut, WorkspaceOut

router = APIRouter(prefix="/api/workspaces", tags=["workspaces"])


def _make_slug(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "workspace"
    return f"{base[:60]}-{secrets.token_hex(3)}"


@router.get("", response_model=list[WorkspaceOut])
def list_workspaces(ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    query = (
        db.query(Workspace, WorkspaceMember.role)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .filter(WorkspaceMember.user_id == ctx.user.id)
    )
    if ctx.is_connection_token and ctx.token_workspace_id is not None:
        query = query.filter(Workspace.id == ctx.token_workspace_id)

    results: list[WorkspaceOut] = []
    for ws, role in query.order_by(Workspace.created_at.asc()).all():
        accessible_count = len(get_accessible_document_ids(db, ws.id, ctx.user.id))
        results.append(
            WorkspaceOut(
                id=ws.id,
                name=ws.name,
                slug=ws.slug,
                description=ws.description,
                role=role,
                document_count=accessible_count,
                created_at=ws.created_at,
            )
        )
    return results


@router.post("", response_model=WorkspaceOut, status_code=status.HTTP_201_CREATED)
def create_workspace(
    payload: WorkspaceCreate,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    if ctx.is_connection_token:
        raise HTTPException(status_code=403, detail="Connection tokens cannot create workspaces")

    ws = Workspace(
        name=payload.name.strip(),
        slug=_make_slug(payload.name),
        description=payload.description.strip(),
        created_by=ctx.user.id,
    )
    db.add(ws)
    db.flush()
    db.add(WorkspaceMember(workspace_id=ws.id, user_id=ctx.user.id, role="owner"))
    db.commit()
    db.refresh(ws)
    return WorkspaceOut(
        id=ws.id,
        name=ws.name,
        slug=ws.slug,
        description=ws.description,
        role="owner",
        document_count=0,
        created_at=ws.created_at,
    )


@router.get("/{workspace_id}/members", response_model=list[WorkspaceMemberOut])
def list_members(
    workspace_id: int,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(workspace_id, ctx, db)
    rows = (
        db.query(User, WorkspaceMember.role)
        .join(WorkspaceMember, WorkspaceMember.user_id == User.id)
        .filter(WorkspaceMember.workspace_id == workspace_id)
        .order_by(User.full_name.asc())
        .all()
    )
    return [
        WorkspaceMemberOut(user_id=u.id, email=u.email, full_name=u.full_name, role=role)
        for u, role in rows
    ]


@router.post("/{workspace_id}/members", response_model=WorkspaceMemberOut, status_code=status.HTTP_201_CREATED)
def add_member(
    workspace_id: int,
    payload: WorkspaceMemberAdd,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    member = require_workspace_access(workspace_id, ctx, db, require_write_scope=True)
    if member.role not in {"owner", "admin"}:
        raise HTTPException(status_code=403, detail="Only owners or admins can add members")

    user = db.query(User).filter(User.email == payload.email.strip().lower()).first()
    if not user:
        raise HTTPException(status_code=404, detail="No user found with that email")

    existing = (
        db.query(WorkspaceMember)
        .filter(WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == user.id)
        .first()
    )
    if existing:
        existing.role = payload.role
        db.commit()
        return WorkspaceMemberOut(
            user_id=user.id, email=user.email, full_name=user.full_name, role=existing.role
        )

    wm = WorkspaceMember(workspace_id=workspace_id, user_id=user.id, role=payload.role)
    db.add(wm)
    db.commit()
    return WorkspaceMemberOut(user_id=user.id, email=user.email, full_name=user.full_name, role=wm.role)
