import re
from dataclasses import dataclass

from .chunking import TextChunk


@dataclass(frozen=True)
class RetrievalResult:
    chunk: TextChunk
    score: float


def _tokens(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-z0-9]+", text.lower()) if len(token) > 1}


def retrieve(query: str, chunks: list[TextChunk], limit: int = 3) -> list[RetrievalResult]:
    """Rank chunks by query-token coverage; replaceable by vector search later."""
    query_tokens = _tokens(query)
    if not query_tokens:
        return []

    scored: list[RetrievalResult] = []
    for chunk in chunks:
        chunk_tokens = _tokens(chunk.text)
        overlap = query_tokens & chunk_tokens
        if overlap:
            score = len(overlap) / len(query_tokens)
            scored.append(RetrievalResult(chunk=chunk, score=score))
    scored.sort(key=lambda item: (-item.score, item.chunk.page_number, item.chunk.chunk_index))
    return scored[:limit]

