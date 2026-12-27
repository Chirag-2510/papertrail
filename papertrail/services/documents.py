from io import BytesIO

from pypdf import PdfReader

from .chunking import PageText, TextChunk, chunk_pages


def extract_pdf(data: bytes) -> list[PageText]:
    """Extract text while preserving the source page number."""
    reader = PdfReader(BytesIO(data))
    pages: list[PageText] = []
    for number, page in enumerate(reader.pages, start=1):
        pages.append(PageText(page_number=number, text=page.extract_text() or ""))
    return pages


def create_chunks(data: bytes) -> list[TextChunk]:
    return chunk_pages(extract_pdf(data))

