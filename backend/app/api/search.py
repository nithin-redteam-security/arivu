from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context, require_workspace_access
from app.database import get_db
from app.rag.answerer import generate_grounded_answer
from app.rag.retriever import search_graph, search_workspace
from app.schemas import AskRequest, AskResponse, GraphSearchResponse, SearchRequest, SearchResponse

router = APIRouter(prefix="/api/workspaces/{workspace_id}", tags=["search"])


@router.post("/search", response_model=SearchResponse)
def search_docs(
    workspace_id: int,
    payload: SearchRequest,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(workspace_id, ctx, db)
    hits, total_accessible = search_workspace(
        db=db,
        workspace_id=workspace_id,
        user_id=ctx.user.id,
        query=payload.query,
        mode=payload.mode,
        top_k=payload.top_k,
    )
    return SearchResponse(
        query=payload.query,
        mode=payload.mode,
        hits=hits,
        total_accessible_docs=total_accessible,
    )


@router.post("/ask", response_model=AskResponse)
def ask_brain(
    workspace_id: int,
    payload: AskRequest,
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(workspace_id, ctx, db)
    hits, total_accessible = search_workspace(
        db=db,
        workspace_id=workspace_id,
        user_id=ctx.user.id,
        query=payload.question,
        mode="hybrid",
        top_k=payload.top_k,
    )
    answer, provider = generate_grounded_answer(payload.question, hits)
    return AskResponse(
        question=payload.question,
        answer=answer,
        provider=provider,
        citations=hits,
        total_accessible_docs=total_accessible,
    )


@router.get("/graph", response_model=GraphSearchResponse)
def query_knowledge_graph(
    workspace_id: int,
    q: str = Query(default="", max_length=200),
    ctx: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(workspace_id, ctx, db)
    entities, relations = search_graph(db, workspace_id, ctx.user.id, q)
    return GraphSearchResponse(query=q, entities=entities, relations=relations)
