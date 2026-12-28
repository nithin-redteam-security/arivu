import re
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context, require_workspace_access
from app.database import get_db
from app.models import ConnectionToken, User, Workspace, WorkspaceMember
from app.schemas import (
    AuthResponse,
    ConnectionTokenCreate,
    ConnectionTokenCreated,
    ConnectionTokenOut,
    LoginRequest,
    RegisterRequest,
    UserOut,
)
from app.security import (
    create_access_token,
    generate_connection_token,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "workspace"
    return base[:80]


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="Email is already registered")

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.flush()

    # Auto-create a personal starter workspace
    ws_slug = f"{_slugify(payload.full_name)}-space-{user.id}"
    ws = Workspace(
        name=f"{payload.full_name.strip().split()[0]}'s Brain",
        slug=ws_slug,
        description="Personal team knowledge workspace",
        created_by=user.id,
    )
    db.add(ws)
    db.flush()
    db.add(WorkspaceMember(workspace_id=ws.id, user_id=user.id, role="owner"))
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, user.email)
    return AuthResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    token = create_access_token(user.id, user.email)
    return AuthResponse(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(ctx: AuthContext = Depends(get_auth_context)):
    return UserOut.model_validate(ctx.user)


@router.get("/workspaces/{workspace_id}/tokens", response_model=list[ConnectionTokenOut])
def list_connection_tokens(
    workspace_id: int,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(workspace_id, ctx, db)
    rows = (
        db.query(ConnectionToken)
        .filter(
            ConnectionToken.workspace_id == workspace_id,
            ConnectionToken.user_id == ctx.user.id,
        )
        .order_by(ConnectionToken.created_at.desc())
        .all()
    )
    return [ConnectionTokenOut.model_validate(r) for r in rows]


@router.post(
    "/workspaces/{workspace_id}/tokens",
    response_model=ConnectionTokenCreated,
    status_code=status.HTTP_201_CREATED,
)
def create_connection_token(
    workspace_id: int,
    payload: ConnectionTokenCreate,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    if ctx.is_connection_token:
        raise HTTPException(status_code=403, detail="Connection tokens cannot mint new tokens")
    require_workspace_access(workspace_id, ctx, db)

    plain, prefix, digest = generate_connection_token()
    tok = ConnectionToken(
        workspace_id=workspace_id,
        user_id=ctx.user.id,
        name=payload.name.strip(),
        token_prefix=prefix,
        token_hash=digest,
        scope=payload.scope,
    )
    db.add(tok)
    db.commit()
    db.refresh(tok)
    return ConnectionTokenCreated(
        **ConnectionTokenOut.model_validate(tok).model_dump(),
        plain_token=plain,
    )


@router.delete("/tokens/{token_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_connection_token(
    token_id: int,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    tok = (
        db.query(ConnectionToken)
        .filter(ConnectionToken.id == token_id, ConnectionToken.user_id == ctx.user.id)
        .first()
    )
    if not tok:
        raise HTTPException(status_code=404, detail="Token not found")
    tok.revoked = True
    db.commit()
