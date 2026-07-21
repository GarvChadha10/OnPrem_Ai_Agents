"""
Knowledge Layer — Embedding Model
Wraps sentence-transformers for local, on-prem embedding generation.
Supports bge-large-en-v1.5, e5-large-v2, and instructor-xl.
"""
import logging
import os
from functools import lru_cache
from typing import List

import numpy as np

logger = logging.getLogger(__name__)

EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "BAAI/bge-large-en-v1.5")
EMBEDDING_DEVICE = os.getenv("EMBEDDING_DEVICE", "cpu")
EMBEDDING_BATCH_SIZE = int(os.getenv("EMBEDDING_BATCH_SIZE", "32"))


class EmbeddingModel:
    """
    Local embedding model using sentence-transformers.
    Lazily loads the model on first use to avoid startup delay.
    """

    def __init__(self, model_name: str = EMBEDDING_MODEL, device: str = EMBEDDING_DEVICE):
        self.model_name = model_name
        self.device = device
        self._model = None
        self._dim: int = 0

    def _load(self):
        if self._model is None:
            logger.info(f"[Embedder] Loading model '{self.model_name}' on {self.device}...")
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.model_name, device=self.device)
            self._dim = self._model.get_sentence_embedding_dimension()
            logger.info(f"[Embedder] Model loaded. Embedding dim={self._dim}")

    @property
    def dim(self) -> int:
        self._load()
        return self._dim

    def embed(self, texts: List[str], batch_size: int = EMBEDDING_BATCH_SIZE) -> List[List[float]]:
        """Embed a list of texts. Returns list of float vectors."""
        self._load()
        if not texts:
            return []

        # BGE models benefit from prepending instruction for retrieval
        if "bge" in self.model_name.lower():
            texts = [f"Represent this sentence for retrieval: {t}" for t in texts]

        embeddings = self._model.encode(
            texts,
            batch_size=batch_size,
            normalize_embeddings=True,
            show_progress_bar=len(texts) > 10,
        )
        return embeddings.tolist()

    def embed_query(self, query: str) -> List[float]:
        """Embed a single query string."""
        self._load()
        if "bge" in self.model_name.lower():
            query = f"Represent this sentence for retrieval: {query}"
        vec = self._model.encode(query, normalize_embeddings=True)
        return vec.tolist()


@lru_cache(maxsize=1)
def get_embedding_model() -> EmbeddingModel:
    """Singleton embedding model instance."""
    return EmbeddingModel()
