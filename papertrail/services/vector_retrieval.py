from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import ChunkRecord
from ..embeddings import EmbeddingProvider


def retrieve_vectors(
    session: Session,
    document_id: UUID,
    question: str,
    provider: EmbeddingProvider,
    limit: int,
) -> list[tuple[ChunkRecord, float]]:
    """Retrieve nearest chunks using pgvector cosine distance."""
    query_vector = provider.embed([question])[0]
    distance = ChunkRecord.embedding.cosine_distance(query_vector).label("distance")
    rows = session.execute(
        select(ChunkRecord, distance)
        .where(ChunkRecord.document_id == document_id)
        .order_by(distance)
        .limit(limit)
    ).all()
    return [(chunk, max(0.0, 1.0 - float(distance_value))) for chunk, distance_value in rows]

