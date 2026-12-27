from dataclasses import dataclass, field
from uuid import UUID, uuid4

from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from .database import ChunkRecord, DocumentRecord, SessionLocal, get_document
from .embeddings import HashEmbeddingProvider
from .services.documents import create_chunks
from .services.retrieval import retrieve
from .services.vector_retrieval import retrieve_vectors

router = APIRouter()


@dataclass
class Document:
    id: UUID
    filename: str
    chunks: list = field(default_factory=list)


documents: dict[UUID, Document] = {}
embedding_provider = HashEmbeddingProvider()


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

    document_id = uuid4()
    if SessionLocal is not None:
        with SessionLocal() as session:
            record = DocumentRecord(id=document_id, filename=file.filename or "document.pdf")
            vectors = embedding_provider.embed([chunk.text for chunk in chunks])
            record.chunks = [
                ChunkRecord(
                    page_number=chunk.page_number,
                    chunk_index=chunk.chunk_index,
                    text=chunk.text,
                    embedding=vector,
                )
                for chunk, vector in zip(chunks, vectors, strict=True)
            ]
            session.add(record)
            session.commit()
        return DocumentSummary(id=document_id, filename=record.filename, chunks=len(chunks))

    document = Document(id=document_id, filename=file.filename or "document.pdf", chunks=chunks)
    documents[document.id] = document
    return DocumentSummary(id=document.id, filename=document.filename, chunks=len(chunks))


@router.get("/documents", response_model=list[DocumentSummary])
async def list_documents() -> list[DocumentSummary]:
    if SessionLocal is not None:
        with SessionLocal() as session:
            records = session.query(DocumentRecord).order_by(DocumentRecord.created_at.desc()).all()
            return [DocumentSummary(id=r.id, filename=r.filename, chunks=len(r.chunks)) for r in records]
    return [DocumentSummary(id=d.id, filename=d.filename, chunks=len(d.chunks)) for d in documents.values()]


@router.post("/documents/{document_id}/ask", response_model=Answer)
async def ask_document(document_id: UUID, question: Question) -> Answer:
    if SessionLocal is not None:
        with SessionLocal() as session:
            document = get_document(session, document_id)
            if document is None:
                raise HTTPException(status_code=404, detail="Document not found")
            matches = retrieve_vectors(
                session, document_id, question.question, embedding_provider, question.limit
            )
            if not matches:
                return Answer(answer="I could not find relevant text in this document.", citations=[])
            citations = [
                Citation(page=chunk.page_number, score=round(score, 3), excerpt=chunk.text)
                for chunk, score in matches
            ]
            return Answer(
                answer="Relevant excerpts: " + " ".join(chunk.text for chunk, _ in matches),
                citations=citations,
            )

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

