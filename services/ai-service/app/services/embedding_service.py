"""
Embedding Service
Generates vector embeddings for semantic search and recommendations.
"""

import numpy as np
import logging
from typing import List, Optional

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Text and content embedding service for semantic search."""

    def __init__(self):
        self.is_ready = False
        self._model = None
        self.dimension = 384  # Default for all-MiniLM-L6-v2

    async def initialize(self):
        """Load sentence transformer model."""
        try:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer('all-MiniLM-L6-v2')
            self.dimension = self._model.get_sentence_embedding_dimension()
            self.is_ready = True
            logger.info(f"Embedding model loaded (dimension={self.dimension})")
        except Exception as e:
            logger.error(f"Failed to load embedding model: {e}")
            self.is_ready = False

    async def embed_text(self, text: str) -> List[float]:
        """Generate embedding for a single text."""
        if not self._model:
            return [0.0] * self.dimension
        embedding = self._model.encode(text, normalize_embeddings=True)
        return embedding.tolist()

    async def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts."""
        if not self._model:
            return [[0.0] * self.dimension] * len(texts)
        embeddings = self._model.encode(texts, normalize_embeddings=True)
        return embeddings.tolist()

    async def compute_similarity(self, emb1: List[float], emb2: List[float]) -> float:
        """Compute cosine similarity between two embeddings."""
        a = np.array(emb1)
        b = np.array(emb2)
        similarity = np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))
        return float(similarity)

    async def find_similar(
        self,
        query_embedding: List[float],
        candidate_embeddings: List[List[float]],
        top_k: int = 10
    ) -> List[dict]:
        """Find top-k most similar embeddings."""
        query = np.array(query_embedding)
        similarities = []

        for i, candidate in enumerate(candidate_embeddings):
            cand = np.array(candidate)
            sim = np.dot(query, cand) / (np.linalg.norm(query) * np.linalg.norm(cand))
            similarities.append({"index": i, "score": float(sim)})

        similarities.sort(key=lambda x: x["score"], reverse=True)
        return similarities[:top_k]
