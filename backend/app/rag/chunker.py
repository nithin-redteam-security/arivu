import re
from app.config import get_settings


def estimate_tokens(text: str) -> int:
    return len(re.findall(r"\S+", text))


def chunk_text(text: str, chunk_size: int | None = None, overlap: int | None = None) -> list[str]:
    """Split text into overlapping chunks respecting paragraph boundaries."""
    settings = get_settings()
    size = chunk_size or settings.chunk_size
    ov = overlap if overlap is not None else settings.chunk_overlap

    cleaned = text.strip()
    if not cleaned:
        return []

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", cleaned) if p.strip()]
    chunks: list[str] = []
    current = ""

    for para in paragraphs:
        if len(para) > size:
            if current:
                chunks.append(current.strip())
                current = ""
            start = 0
            step = max(size - ov, 1)
            while start < len(para):
                piece = para[start : start + size].strip()
                if piece:
                    chunks.append(piece)
                start += step
            continue

        candidate = f"{current}\n\n{para}".strip() if current else para
        if len(candidate) <= size:
            current = candidate
        else:
            if current:
                chunks.append(current.strip())
                tail = current[-ov:].strip() if ov > 0 else ""
                current = f"{tail}\n\n{para}".strip() if tail else para
            else:
                current = para

    if current.strip():
        chunks.append(current.strip())

    return chunks
