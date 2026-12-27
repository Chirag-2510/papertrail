from dataclasses import dataclass


@dataclass(frozen=True)
class PageText:
    page_number: int
    text: str


@dataclass(frozen=True)
class TextChunk:
    page_number: int
    chunk_index: int
    text: str

    @property
    def citation(self) -> str:
        return f"page {self.page_number}"


def chunk_pages(pages: list[PageText], size: int = 800, overlap: int = 120) -> list[TextChunk]:
    """Split page text without mixing citations across pages."""
    if size <= 0:
        raise ValueError("size must be positive")
    if overlap < 0 or overlap >= size:
        raise ValueError("overlap must be between 0 and size - 1")

    chunks: list[TextChunk] = []
    for page in pages:
        words = page.text.split()
        if not words:
            continue
        step = size - overlap
        for start in range(0, len(words), step):
            text = " ".join(words[start : start + size]).strip()
            if text:
                chunks.append(TextChunk(page.page_number, len(chunks), text))
            if start + size >= len(words):
                break
    return chunks

