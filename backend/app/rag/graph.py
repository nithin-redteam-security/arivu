import re
from sqlalchemy.orm import Session

from app.models import Document, GraphEntity, GraphRelation

# Lightweight rule-based extractor so knowledge graph works out-of-the-box without LLM calls.
_RELATION_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b([A-Z][a-zA-Z0-9_-]+(?:\s+[A-Z][a-zA-Z0-9_-]+)?)\s+(owns|leads|manages|authored|created)\s+([A-Z][a-zA-Z0-9_\- ]{2,40})"), "owns"),
    (re.compile(r"\b([A-Z][a-zA-Z0-9_-]+(?:\s+[A-Z][a-zA-Z0-9_-]+)?)\s+(approved|decided|chose|selected)\s+([^.\n]{3,60})"), "decided"),
    (re.compile(r"\b([A-Z][a-zA-Z0-9_-]+(?:\s+[A-Z][a-zA-Z0-9_-]+)?)\s+(depends on|uses|integrates with|connects to)\s+([A-Z][a-zA-Z0-9_\- ]{2,40})"), "uses"),
    (re.compile(r"\b([A-Z][a-zA-Z0-9_-]+(?:\s+[A-Z][a-zA-Z0-9_-]+)?)\s+(reviewed|audited|verified)\s+([A-Z][a-zA-Z0-9_\- ]{2,40})"), "reviewed"),
]

_DECISION_RE = re.compile(r"(?im)^(?:decision|agreed|resolution)\s*:\s*(.+)$")
_OWNER_RE = re.compile(r"(?im)^(?:owner|lead|author)\s*:\s*([A-Za-z][A-Za-z .'-]{1,40})$")


def _clean_label(value: str) -> str:
    return re.sub(r"[\s,;:.]+$", "", value.strip())[:120]


def rebuild_graph_for_document(db: Session, doc: Document) -> None:
    """Extract entities and relations for a document and persist them."""
    db.query(GraphEntity).filter(GraphEntity.document_id == doc.id).delete()
    db.query(GraphRelation).filter(GraphRelation.document_id == doc.id).delete()

    seen_entities: set[tuple[str, str]] = set()
    seen_relations: set[tuple[str, str, str]] = set()

    def add_entity(name: str, entity_type: str, excerpt: str) -> None:
        label = _clean_label(name)
        if len(label) < 2:
            return
        key = (label.lower(), entity_type)
        if key in seen_entities:
            return
        seen_entities.add(key)
        db.add(
            GraphEntity(
                workspace_id=doc.workspace_id,
                document_id=doc.id,
                name=label,
                entity_type=entity_type,
                excerpt=excerpt[:280],
            )
        )

    def add_relation(source: str, rel_type: str, target: str, excerpt: str) -> None:
        s = _clean_label(source)
        t = _clean_label(target)
        if len(s) < 2 or len(t) < 2 or s.lower() == t.lower():
            return
        key = (s.lower(), rel_type, t.lower())
        if key in seen_relations:
            return
        seen_relations.add(key)
        db.add(
            GraphRelation(
                workspace_id=doc.workspace_id,
                document_id=doc.id,
                source_name=s,
                relation_type=rel_type,
                target_name=t,
                excerpt=excerpt[:280],
            )
        )

    # Always index the document title as a project/topic node
    doc_entity_type = "decision" if doc.doc_type == "decision" else "project"
    add_entity(doc.title, doc_entity_type, doc.content[:220])

    for tag in doc.tags or []:
        add_entity(str(tag), "topic", f"Tagged on {doc.title}")

    lines = [ln.strip() for ln in doc.content.splitlines() if ln.strip()]
    for line in lines:
        owner_match = _OWNER_RE.match(line)
        if owner_match:
            person = _clean_label(owner_match.group(1))
            add_entity(person, "person", line)
            add_relation(person, "owns", doc.title, line)

        decision_match = _DECISION_RE.match(line)
        if decision_match:
            dec = _clean_label(decision_match.group(1))
            add_entity(dec, "decision", line)
            add_relation(doc.title, "records_decision", dec, line)

        for pattern, rel_type in _RELATION_PATTERNS:
            for m in pattern.finditer(line):
                src = _clean_label(m.group(1))
                tgt = _clean_label(m.group(3))
                src_type = "person" if " " not in src else "system"
                tgt_type = "decision" if rel_type == "decided" else "system"
                add_entity(src, src_type, line)
                add_entity(tgt, tgt_type, line)
                add_relation(src, rel_type, tgt, line)
