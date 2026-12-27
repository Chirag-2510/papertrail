from dataclasses import dataclass, field
from uuid import UUID, uuid4

from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from .services.documents import create_chunks
from .services.retrieval import retrieve

router = APIRouter()


@dataclass
class Document:
    id: UUID
    filename: str
    chunks: list = field(default_factory=list)


documents: dict[UUID, Document] = {}


class DocumentSummary(BaseModel):
    id: UUID
    filename: str
    chunks: int


class Question(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    limit: int = Field(default=3, ge=1, le=10)


class Citation(BaseModel):
    page: int
    score: float
    excerpt: str


class Answer(BaseModel):
    answer: str
    citations: list[Citation]


@router.post("/documents", response_model=DocumentSummary, status_code=201)
async def upload_document(file: UploadFile = File(...)) -> DocumentSummary:
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=415, detail="Only PDF files are supported")
    data = await file.read()
    try:
        chunks = create_chunks(data)
    except Exception as exc:  # PDF parser errors should become a client-facing response.
        raise HTTPException(status_code=400, detail="The PDF could not be parsed") from exc
    document = Document(id=uuid4(), filename=file.filename or "document.pdf", chunks=chunks)
    documents[document.id] = document
    return DocumentSummary(id=document.id, filename=document.filename, chunks=len(chunks))


@router.get("/documents", response_model=list[DocumentSummary])
async def list_documents() -> list[DocumentSummary]:
    return [DocumentSummary(id=d.id, filename=d.filename, chunks=len(d.chunks)) for d in documents.values()]


@router.post("/documents/{document_id}/ask", response_model=Answer)
async def ask_document(document_id: UUID, question: Question) -> Answer:
    document = documents.get(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    matches = retrieve(question.question, document.chunks, question.limit)
    if not matches:
        return Answer(answer="I could not find relevant text in this document.", citations=[])
    citations = [
        Citation(page=result.chunk.page_number, score=round(result.score, 3), excerpt=result.chunk.text)
        for result in matches
    ]
    answer = "Relevant excerpts: " + " ".join(result.chunk.text for result in matches)
    return Answer(answer=answer, citations=citations)

