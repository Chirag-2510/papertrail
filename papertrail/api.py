from dataclasses import dataclass, field
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from .auth import create_access_token, current_user_id, hash_password, verify_password
from .database import ChunkRecord, DocumentRecord, SessionLocal, UserRecord, get_document
from .embeddings import create_embedding_provider
from .services.documents import create_chunks
from .services.answering import Evidence, ExtractiveAnswerProvider, create_answer_provider
from .services.retrieval import retrieve
from .services.vector_retrieval import retrieve_vectors

router = APIRouter()


@dataclass
class Document:
    id: UUID
    filename: str
    owner_id: UUID
    chunks: list = field(default_factory=list)
    status: str = "processing"
    error_message: str | None = None


documents: dict[UUID, Document] = {}
users: dict[UUID, tuple[str, str]] = {}
embedding_provider = create_embedding_provider()
answer_provider = create_answer_provider()
fallback_answer_provider = ExtractiveAnswerProvider()


class Credentials(BaseModel):
    email: str = Field(min_length=5, max_length=320)
    password: str = Field(min_length=8, max_length=128)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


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
    provider: str


def normalize_email(email: str) -> str:
    value = email.strip().lower()
    if "@" not in value or value.startswith("@"):  # Keep validation dependency-free.
        raise HTTPException(status_code=422, detail="A valid email address is required")
    return value


@router.post("/auth/register", response_model=Token, status_code=201)
async def register(credentials: Credentials) -> Token:
    email = normalize_email(credentials.email)
    if SessionLocal is not None:
        with SessionLocal() as session:
            if session.query(UserRecord).filter_by(email=email).first() is not None:
                raise HTTPException(status_code=409, detail="Email is already registered")
            user = UserRecord(id=uuid4(), email=email, password_hash=hash_password(credentials.password))
            session.add(user)
            session.commit()
            return Token(access_token=create_access_token(user.id))
    if any(existing_email == email for existing_email, _ in users.values()):
        raise HTTPException(status_code=409, detail="Email is already registered")
    user_id = uuid4()
    users[user_id] = (email, hash_password(credentials.password))
    return Token(access_token=create_access_token(user_id))


@router.post("/auth/login", response_model=Token)
async def login(credentials: Credentials) -> Token:
    email = normalize_email(credentials.email)
    if SessionLocal is not None:
        with SessionLocal() as session:
            user = session.query(UserRecord).filter_by(email=email).first()
            if user is None or not verify_password(credentials.password, user.password_hash):
                raise HTTPException(status_code=401, detail="Invalid email or password")
            return Token(access_token=create_access_token(user.id))
    user = next((item for item in users.items() if item[1][0] == email), None)
    if user is None or not verify_password(credentials.password, user[1][1]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return Token(access_token=create_access_token(user[0]))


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
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    owner_id: UUID = Depends(current_user_id),
) -> DocumentSummary:
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=415, detail="Only PDF files are supported")
    data = await file.read()
    document_id = uuid4()
    if SessionLocal is not None:
        with SessionLocal() as session:
            record = DocumentRecord(
                id=document_id,
                owner_id=owner_id,
                filename=file.filename or "document.pdf",
                status="processing",
            )
            session.add(record)
            session.commit()
        background_tasks.add_task(process_document, document_id, data, record.filename)
        return DocumentSummary(
            id=document_id, filename=record.filename, chunks=0, status="processing"
        )

    document = Document(id=document_id, filename=file.filename or "document.pdf", owner_id=owner_id)
    documents[document.id] = document
    background_tasks.add_task(process_document, document_id, data, document.filename)
    return DocumentSummary(id=document.id, filename=document.filename, chunks=0, status="processing")


@router.get("/documents", response_model=list[DocumentSummary])
async def list_documents(owner_id: UUID = Depends(current_user_id)) -> list[DocumentSummary]:
    if SessionLocal is not None:
        with SessionLocal() as session:
            records = (
                session.query(DocumentRecord)
                .filter_by(owner_id=owner_id)
                .order_by(DocumentRecord.created_at.desc())
                .all()
            )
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
        if d.owner_id == owner_id
    ]


async def build_answer(question: str, evidence: list[Evidence]) -> Answer:
    if not evidence:
        return Answer(
            answer="I could not find relevant text in this document.", citations=[], provider="extractive"
        )
    try:
        generated = await answer_provider.generate(question, evidence)
    except Exception:
        generated = await fallback_answer_provider.generate(question, evidence)

    allowed_pages = {item.page for item in evidence}
    valid_pages = set(generated.citations) & allowed_pages
    if not valid_pages:
        generated = await fallback_answer_provider.generate(question, evidence)
        valid_pages = allowed_pages
    citations = [
        Citation(page=item.page, score=round(item.score, 3), excerpt=item.text)
        for item in evidence
        if item.page in valid_pages
    ]
    return Answer(answer=generated.answer, citations=citations, provider=generated.provider)


@router.post("/documents/{document_id}/ask", response_model=Answer)
async def ask_document(
    document_id: UUID, question: Question, owner_id: UUID = Depends(current_user_id)
) -> Answer:
    if SessionLocal is not None:
        with SessionLocal() as session:
            document = get_document(session, document_id)
            if document is None:
                raise HTTPException(status_code=404, detail="Document not found")
            if document.owner_id != owner_id:
                raise HTTPException(status_code=404, detail="Document not found")
            if document.status != "ready":
                raise HTTPException(status_code=409, detail=f"Document is {document.status}")
            matches = retrieve_vectors(
                session, document_id, question.question, embedding_provider, question.limit
            )
            if not matches:
                return await build_answer(question.question, [])
            evidence = [Evidence(page=chunk.page_number, score=score, text=chunk.text) for chunk, score in matches]
            return await build_answer(question.question, evidence)

    document = documents.get(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    if document.owner_id != owner_id:
        raise HTTPException(status_code=404, detail="Document not found")
    if document.status != "ready":
        raise HTTPException(status_code=409, detail=f"Document is {document.status}")
    matches = retrieve(question.question, document.chunks, question.limit)
    evidence = [
        Evidence(page=result.chunk.page_number, score=result.score, text=result.chunk.text)
        for result in matches
    ]
    return await build_answer(question.question, evidence)

