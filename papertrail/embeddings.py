from collections.abc import Sequence
import hashlib
import math

from .settings import EMBEDDING_DIMENSIONS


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

