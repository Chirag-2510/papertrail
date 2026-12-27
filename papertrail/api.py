from dataclasses import dataclass, field
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from .database import ChunkRecord, DocumentRecord, SessionLocal, get_document
from .embeddings import create_embedding_provider
from .services.documents import create_chunks
from .services.retrieval import retrieve
from .services.vector_retrieval import retrieve_vectors

router = APIRouter()


@dataclass
class Document:
    id: UUID
    filename: str
    chunks: list = field(default_factory=list)
    status: str = "processing"
    error_message: str | None = None


documents: dict[UUID, Document] = {}
embedding_provider = create_embedding_provider()


class DocumentSummary(BaseModel):
    id: UUID
    filename: str
    chunks: int
    status: str
    error_message: str | None = None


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


def process_document(document_id: UUID, data: bytes, filename: str) -> None:
    """Extract, embed, and persist a document outside the request path."""
    try:
        chunks = create_chunks(data)
        vectors = embedding_provider.embed([chunk.text for chunk in chunks])
        if SessionLocal is not None:
            with SessionLocal() as session:
                record = get_document(session, document_id)
                if record is None:
                    return
                record.chunks = [
                    ChunkRecord(
                        page_number=chunk.page_number,
                        chunk_index=chunk.chunk_index,
                        text=chunk.text,
                        embedding=vector,
                    )
                    for chunk, vector in zip(chunks, vectors, strict=True)
                ]
                record.status = "ready"
                session.commit()
        else:
            document = documents.get(document_id)
            if document is not None:
                document.chunks = chunks
                document.status = "ready"
    except Exception as exc:
        if SessionLocal is not None:
            with SessionLocal() as session:
                record = get_document(session, document_id)
                if record is not None:
                    record.status = "failed"
                    record.error_message = str(exc)[:500]
                    session.commit()
        elif document_id in documents:
            documents[document_id].status = "failed"
            documents[document_id].error_message = str(exc)[:500]


@router.post("/documents", response_model=DocumentSummary, status_code=202)
async def upload_document(
    background_tasks: BackgroundTasks, file: UploadFile = File(...)
) -> DocumentSummary:
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=415, detail="Only PDF files are supported")
    data = await file.read()
    document_id = uuid4()
    if SessionLocal is not None:
        with SessionLocal() as session:
            record = DocumentRecord(
                id=document_id, filename=file.filename or "document.pdf", status="processing"
            )
            session.add(record)
            session.commit()
        background_tasks.add_task(process_document, document_id, data, record.filename)
        return DocumentSummary(
            id=document_id, filename=record.filename, chunks=0, status="processing"
        )

    document = Document(id=document_id, filename=file.filename or "document.pdf")
    documents[document.id] = document
    background_tasks.add_task(process_document, document_id, data, document.filename)
    return DocumentSummary(id=document.id, filename=document.filename, chunks=0, status="processing")


@router.get("/documents", response_model=list[DocumentSummary])
async def list_documents() -> list[DocumentSummary]:
    if SessionLocal is not None:
        with SessionLocal() as session:
            records = session.query(DocumentRecord).order_by(DocumentRecord.created_at.desc()).all()
            return [
                DocumentSummary(
                    id=r.id,
                    filename=r.filename,
                    chunks=len(r.chunks),
                    status=r.status,
                    error_message=r.error_message,
                )
                for r in records
            ]
    return [
        DocumentSummary(
            id=d.id,
            filename=d.filename,
            chunks=len(d.chunks),
            status=d.status,
            error_message=d.error_message,
        )
        for d in documents.values()
    ]


@router.post("/documents/{document_id}/ask", response_model=Answer)
async def ask_document(document_id: UUID, question: Question) -> Answer:
    if SessionLocal is not None:
        with SessionLocal() as session:
            document = get_document(session, document_id)
            if document is None:
                raise HTTPException(status_code=404, detail="Document not found")
            if document.status != "ready":
                raise HTTPException(status_code=409, detail=f"Document is {document.status}")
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
    if document.status != "ready":
        raise HTTPException(status_code=409, detail=f"Document is {document.status}")
    matches = retrieve(question.question, document.chunks, question.limit)
    if not matches:
        return Answer(answer="I could not find relevant text in this document.", citations=[])
    citations = [
        Citation(page=result.chunk.page_number, score=round(result.score, 3), excerpt=result.chunk.text)
        for result in matches
    ]
    answer = "Relevant excerpts: " + " ".join(result.chunk.text for result in matches)
    return Answer(answer=answer, citations=citations)

