"""
Layer 7C — Semantic Memory (Qdrant)
Stores and retrieves semantically meaningful memories about users
(preferences, past intents, notable interactions) using vector search.
"""
import logging
import os
from typing import Optional
from uuid import uuid4

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import (
    Distance,
    PointStruct,
    VectorParams,
    Filter,
    FieldCondition,
    MatchValue,
)

logger = logging.getLogger(__name__)

QDRANT_HOST = os.getenv("QDRANT_HOST", "qdrant")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY") or None
SEMANTIC_MEMORY_COLLECTION = "semantic_memory"
EMBEDDING_DIM = 384  # multi-qa-MiniLM-L6-cos-v1 output dimension


class SemanticMemory:
    """Qdrant-backed semantic memory for agent context enrichment."""

    def __init__(self):
        self._client: Optional[AsyncQdrantClient] = None

    async def _get_client(self) -> AsyncQdrantClient:
        if self._client is None:
            self._client = AsyncQdrantClient(
                url=f"http://{QDRANT_HOST}:{QDRANT_PORT}",
                api_key=QDRANT_API_KEY,
            )
            await self._ensure_collection()
        return self._client

    async def _ensure_collection(self) -> None:
        client = self._client
        existing = await client.get_collections()
        names = [c.name for c in existing.collections]
        if SEMANTIC_MEMORY_COLLECTION not in names:
            await client.create_collection(
                collection_name=SEMANTIC_MEMORY_COLLECTION,
                vectors_config=VectorParams(
                    size=EMBEDDING_DIM,
                    distance=Distance.COSINE,
                ),
            )
            logger.info(f"[SemanticMemory] Created collection '{SEMANTIC_MEMORY_COLLECTION}'")

    async def store(
        self,
        user_id: str,
        tenant_id: str,
        content: str,
        embedding: list[float],
        memory_type: str = "interaction",
        metadata: Optional[dict] = None,
    ) -> str:
        """Store a semantic memory vector for a user."""
        client = await self._get_client()
        point_id = str(uuid4())
        payload = {
            "user_id": user_id,
            "tenant_id": tenant_id,
            "content": content,
            "memory_type": memory_type,
            **(metadata or {}),
        }
        await client.upsert(
            collection_name=SEMANTIC_MEMORY_COLLECTION,
            points=[PointStruct(id=point_id, vector=embedding, payload=payload)],
        )
        logger.debug(f"[SemanticMemory] Stored memory for user {user_id}")
        return point_id

    async def search(
        self,
        query_embedding: list[float],
        user_id: str,
        tenant_id: str,
        top_k: int = 5,
        score_threshold: float = 0.6,
    ) -> list[dict]:
        """Find semantically similar memories for a user."""
        client = await self._get_client()
        results = await client.search(
            collection_name=SEMANTIC_MEMORY_COLLECTION,
            query_vector=query_embedding,
            query_filter=Filter(
                must=[
                    FieldCondition(key="user_id", match=MatchValue(value=user_id)),
                    FieldCondition(key="tenant_id", match=MatchValue(value=tenant_id)),
                ]
            ),
            limit=top_k,
            score_threshold=score_threshold,
        )
        return [
            {"content": r.payload.get("content", ""), "score": r.score, "metadata": r.payload}
            for r in results
        ]

    async def ping(self) -> bool:
        try:
            client = await self._get_client()
            await client.get_collections()
            return True
        except Exception:
            return False


_semantic_memory: Optional[SemanticMemory] = None


def get_semantic_memory() -> SemanticMemory:
    global _semantic_memory
    if _semantic_memory is None:
        _semantic_memory = SemanticMemory()
    return _semantic_memory
