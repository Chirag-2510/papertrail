from collections.abc import Sequence
import hashlib
import math

from .settings import EMBEDDING_DIMENSIONS, EMBEDDING_MODEL, EMBEDDING_PROVIDER


class EmbeddingProvider:
    """Small interface that lets us swap the local provider for a model later."""

    dimensions = EMBEDDING_DIMENSIONS

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        raise NotImplementedError


class HashEmbeddingProvider(EmbeddingProvider):
    """Deterministic local embeddings for development and tests.

    This is not a semantic model. It gives the database layer a reproducible vector
    representation until a SentenceTransformer or hosted embedding provider is added.
    """

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            vector = [0.0] * self.dimensions
            for token in text.lower().split():
                digest = hashlib.sha256(token.encode("utf-8")).digest()
                index = int.from_bytes(digest[:4], "big") % self.dimensions
                vector[index] += 1.0 if digest[4] % 2 else -1.0
            norm = math.sqrt(sum(value * value for value in vector)) or 1.0
            vectors.append([value / norm for value in vector])
        return vectors


class SentenceTransformerEmbeddingProvider(EmbeddingProvider):
    """Semantic embeddings backed by a locally downloaded SentenceTransformer."""

    def __init__(self, model_name: str = EMBEDDING_MODEL) -> None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise RuntimeError(
                "Install the ml extra to use SentenceTransformer embeddings: "
                "pip install -e '.[ml]'"
            ) from exc
        self.model = SentenceTransformer(model_name)

    @property
    def dimensions(self) -> int:  # type: ignore[override]
        return int(self.model.get_sentence_embedding_dimension())

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return self.model.encode(list(texts), normalize_embeddings=True).tolist()


def create_embedding_provider() -> EmbeddingProvider:
    if EMBEDDING_PROVIDER == "sentence-transformers":
        return SentenceTransformerEmbeddingProvider()
    if EMBEDDING_PROVIDER != "hash":
        raise ValueError(f"Unsupported EMBEDDING_PROVIDER: {EMBEDDING_PROVIDER}")
    return HashEmbeddingProvider()

