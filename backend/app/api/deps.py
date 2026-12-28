from dataclasses import dataclass
from datetime import datetime, timezone
from fastapi import Depends, HTTPException, Header, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ConnectionToken, User, WorkspaceMember
from app.security import decode_access_token, hash_connection_token


@dataclass
class AuthContext:
    user: User
    is_connection_token: bool = False
    token_scope: str = "read_write"  # web sessions have full user permissions
    token_workspace_id: int | None = None


def get_auth_context(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> AuthContext:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")

    raw_token = authorization.split(" ", 1)[1].strip()

    # Scoped OAuth-style connection token (used by MCP server & external tools)
    if raw_token.startswith("arv_"):
        digest = hash_connection_token(raw_token)
        tok = (
            db.query(ConnectionToken)
            .filter(ConnectionToken.token_hash == digest, ConnectionToken.revoked.is_(False))
            .first()
        )
        if not tok:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or revoked connection token",
            )
        user = db.query(User).filter(User.id == tok.user_id).first()
        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token owner not found")
        tok.last_used_at = datetime.now(timezone.utc)
        db.commit()
        return AuthContext(
            user=user,
            is_connection_token=True,
            token_scope=tok.scope,
            token_workspace_id=tok.workspace_id,
        )

    # Interactive JWT session token
    payload = decode_access_token(raw_token)
    if not payload or "sub" not in payload:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")

    user = db.query(User).filter(User.id == int(payload["sub"])).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return AuthContext(user=user)


def require_workspace_access(
    workspace_id: int,
    ctx: AuthContext,
    db: Session,
    require_write_scope: bool = False,
) -> WorkspaceMember:
    if ctx.is_connection_token and ctx.token_workspace_id != workspace_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This connection token is scoped to a different workspace",
        )
    if require_write_scope and ctx.token_scope != "read_write":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This connection token is read-only. Grant read_write scope to save data.",
        )

    member = (
        db.query(WorkspaceMember)
        .filter(WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == ctx.user.id)
        .first()
    )
    if not member:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this workspace")
    return member
