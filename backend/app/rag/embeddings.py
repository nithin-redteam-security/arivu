import hashlib
import math
import re
import httpx

from app.config import get_settings

LOCAL_DIM = 192
_STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for", "of",
    "with", "by", "is", "are", "was", "were", "be", "been", "being", "that",
    "this", "it", "as", "from", "into", "about", "what", "who", "when", "where",
    "how", "why", "can", "could", "should", "would", "do", "does", "did", "have",
    "has", "had", "our", "your", "their", "we", "you", "they", "i",
}


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-zA-Z0-9_]+", text.lower())
    return [w for w in words if len(w) > 1 and w not in _STOPWORDS]


def local_embed(text: str, dim: int = LOCAL_DIM) -> list[float]:
    """Deterministic local feature-hashing embedding (zero external API required)."""
    vec = [0.0] * dim
    tokens = tokenize(text)
    if not tokens:
        return vec

    # Unigrams + bigrams for better phrase similarity
    features = list(tokens)
    features.extend(f"{tokens[i]}_{tokens[i+1]}" for i in range(len(tokens) - 1))

    for feat in features:
        h = hashlib.sha256(feat.encode("utf-8")).digest()
        idx = int.from_bytes(h[:4], "little") % dim
        sign = 1.0 if (h[4] & 1) == 0 else -1.0
        vec[idx] += sign

    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [round(v / norm, 6) for v in vec]
    return vec


def embed_text(text: str) -> list[float]:
    """Embed text using Gemini, OpenAI, or deterministic local fallback."""
    settings = get_settings()

    if settings.gemini_api_key:
        try:
            url = (
                "https://generativelanguage.googleapis.com/v1beta/"
                f"models/gemini-embedding-001:embedContent?key={settings.gemini_api_key}"
            )
            payload = {"content": {"parts": [{"text": text}]}}
            with httpx.Client(timeout=15.0) as client:
                r = client.post(url, json=payload)
                if r.status_code == 200:
                    vals = r.json().get("embedding", {}).get("values")
                    if vals:
                        return vals
        except httpx.HTTPError:
            pass

    if settings.openai_api_key:
        try:
            with httpx.Client(timeout=15.0) as client:
                r = client.post(
                    "https://api.openai.com/v1/embeddings",
                    headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                    json={"model": "text-embedding-3-small", "input": text},
                )
                if r.status_code == 200:
                    data = r.json().get("data", [])
                    if data:
                        return data[0]["embedding"]
        except httpx.HTTPError:
            pass

    return local_embed(text)


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return max(0.0, dot / (na * nb))
