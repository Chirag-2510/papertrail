from papertrail.services.chunking import TextChunk
from papertrail.services.retrieval import retrieve


def test_retrieval_ranks_matching_chunks() -> None:
    chunks = [
        TextChunk(1, 0, "cache invalidation and cache eviction strategies"),
        TextChunk(2, 1, "database indexes improve query performance"),
    ]

    results = retrieve("cache eviction", chunks)

    assert len(results) == 1
    assert results[0].chunk.page_number == 1
    assert results[0].score == 1.0


def test_empty_query_returns_no_results() -> None:
    assert retrieve("!", [TextChunk(1, 0, "some text")]) == []

