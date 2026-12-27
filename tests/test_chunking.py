import pytest

from papertrail.services.chunking import PageText, chunk_pages


def test_chunks_preserve_page_citations() -> None:
    chunks = chunk_pages([PageText(2, "one two three four five")], size=3, overlap=1)

    assert [chunk.citation for chunk in chunks] == ["page 2", "page 2"]
    assert chunks[0].text == "one two three"
    assert chunks[1].text == "three four five"


def test_invalid_overlap_is_rejected() -> None:
    with pytest.raises(ValueError):
        chunk_pages([PageText(1, "text")], size=10, overlap=10)

