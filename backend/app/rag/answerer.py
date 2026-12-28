import re
import httpx

from app.config import get_settings
from app.rag.embeddings import tokenize
from app.schemas import CitationHit


def _build_prompt(question: str, hits: list[CitationHit]) -> str:
    context_blocks = []
    for h in hits:
        context_blocks.append(
            f"[doc:{h.document_id}] Title: {h.document_title}\nExcerpt: {h.snippet}"
        )
    context = "\n\n---\n\n".join(context_blocks)
    return (
        "You are Arivu, a grounded team knowledge assistant.\n"
        "Answer the user's question using ONLY the excerpts below.\n"
        "Cite every factual claim with its document ID like [doc:12].\n"
        "If the excerpts do not contain the answer, say so clearly and do not invent details.\n\n"
        f"Excerpts:\n{context}\n\n"
        f"Question: {question}\n"
        "Grounded answer:"
    )


def _local_extractive_answer(question: str, hits: list[CitationHit]) -> str:
    """Zero-key grounded answer synthesizer using the highest-matching sentences."""
    if not hits:
        return (
            "I could not find any authorized documents in this workspace that answer your question."
        )

    q_tokens = set(tokenize(question))
    scored_sentences: list[tuple[float, str, int]] = []

    for h in hits:
        sentences = re.split(r"(?<=[.!?])\s+|\n+", h.snippet.strip())
        for sent in sentences:
            s = sent.strip()
            if len(s) < 12:
                continue
            s_tokens = set(tokenize(s))
            overlap = len(q_tokens & s_tokens) / max(len(q_tokens), 1)
            combined = overlap * 0.7 + h.score * 0.3
            scored_sentences.append((combined, s, h.document_id))

    scored_sentences.sort(key=lambda item: item[0], reverse=True)
    chosen: list[str] = []
    seen: set[str] = set()
    for _, s, doc_id in scored_sentences:
        norm = s.lower()
        if norm in seen:
            continue
        seen.add(norm)
        chosen.append(f"- {s} [doc:{doc_id}]")
        if len(chosen) >= 4:
            break

    if not chosen:
        top = hits[0]
        return f"Based on your accessible documents:\n\n- {top.snippet[:260]} [doc:{top.document_id}]"

    return (
        "Based on the authorized documents in this workspace:\n\n"
        + "\n".join(chosen)
    )


def generate_grounded_answer(question: str, hits: list[CitationHit]) -> tuple[str, str]:
    """Return (answer_text, provider_name)."""
    if not hits:
        return (
            "I could not find any authorized documents in this workspace that answer your question.",
            "none",
        )

    settings = get_settings()
    prompt = _build_prompt(question, hits)

    if settings.gemini_api_key:
        try:
            url = (
                "https://generativelanguage.googleapis.com/v1beta/models/"
                f"{settings.gemini_model}:generateContent?key={settings.gemini_api_key}"
            )
            with httpx.Client(timeout=25.0) as client:
                r = client.post(url, json={"contents": [{"parts": [{"text": prompt}]}]})
                if r.status_code == 200:
                    candidates = r.json().get("candidates", [])
                    if candidates:
                        text = candidates[0]["content"]["parts"][0]["text"].strip()
                        return text, f"gemini:{settings.gemini_model}"
        except (httpx.HTTPError, KeyError, IndexError):
            pass

    if settings.openai_api_key:
        try:
            with httpx.Client(timeout=25.0) as client:
                r = client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                    json={
                        "model": settings.openai_model,
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.1,
                    },
                )
                if r.status_code == 200:
                    text = r.json()["choices"][0]["message"]["content"].strip()
                    return text, f"openai:{settings.openai_model}"
        except (httpx.HTTPError, KeyError, IndexError):
            pass

    if settings.anthropic_api_key:
        try:
            with httpx.Client(timeout=25.0) as client:
                r = client.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={
                        "x-api-key": settings.anthropic_api_key,
                        "anthropic-version": "2023-06-01",
                    },
                    json={
                        "model": settings.anthropic_model,
                        "max_tokens": 512,
                        "messages": [{"role": "user", "content": prompt}],
                    },
                )
                if r.status_code == 200:
                    text = r.json()["content"][0]["text"].strip()
                    return text, f"anthropic:{settings.anthropic_model}"
        except (httpx.HTTPError, KeyError, IndexError):
            pass

    return _local_extractive_answer(question, hits), "local-extractive"
