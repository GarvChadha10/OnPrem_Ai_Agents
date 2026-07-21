"""
Knowledge Layer — Qdrant Retriever
Performs semantic search against tenant-scoped Qdrant collections.
Supports hybrid reranking and metadata filtering.
"""
import logging
import os
from dataclasses import dataclass
from typing import Optional

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchValue

from ingestion.embedder import get_embedding_model

logger = logging.getLogger(__name__)

QDRANT_HOST = os.getenv("QDRANT_HOST", "qdrant")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY") or None
COLLECTION_PREFIX = os.getenv("QDRANT_COLLECTION_PREFIX", "tenant_")


@dataclass
class RetrievedChunk:
    content: str
    source: str
    score: float
    doc_type: str
    metadata: dict


class KnowledgeRetriever:
    """Retrieves relevant knowledge chunks from Qdrant for a given query."""

    def __init__(self):
        self.embedder = get_embedding_model()
        self._client: Optional[AsyncQdrantClient] = None

    async def _get_client(self) -> AsyncQdrantClient:
        if self._client is None:
            self._client = AsyncQdrantClient(
                url=f"http://{QDRANT_HOST}:{QDRANT_PORT}", api_key=QDRANT_API_KEY
            )
        return self._client

    def _collection_name(self, tenant_id: str) -> str:
        return f"{COLLECTION_PREFIX}{tenant_id}"

    async def retrieve(
        self,
        query: str,
        tenant_id: str,
        top_k: int = 5,
        score_threshold: float = 0.4,
        doc_type_filter: Optional[str] = None,
    ) -> list[RetrievedChunk]:
        """
        Embed query and retrieve top-k relevant chunks from Qdrant.
        Optionally filter by doc_type (pdf, csv, text).
        """
        client = await self._get_client()
        col_name = self._collection_name(tenant_id)

        # Check collection exists
        existing = await client.get_collections()
        names = [c.name for c in existing.collections]
        if col_name not in names:
            logger.warning(f"[Retriever] Collection '{col_name}' does not exist yet.")
            return []

        # Embed query
        query_vector = self.embedder.embed_query(query)

        # Build optional filter
        must_conditions = []
        if doc_type_filter:
            must_conditions.append(
                FieldCondition(key="doc_type", match=MatchValue(value=doc_type_filter))
            )
        query_filter = Filter(must=must_conditions) if must_conditions else None

        # Search
        results = await client.search(
            collection_name=col_name,
            query_vector=query_vector,
            query_filter=query_filter,
            limit=top_k,
            score_threshold=score_threshold,
            with_payload=True,
        )

        chunks = []
        for r in results:
            payload = r.payload or {}
            chunks.append(
                RetrievedChunk(
                    content=payload.get("content", ""),
                    source=payload.get("source", "unknown"),
                    score=r.score,
                    doc_type=payload.get("doc_type", "text"),
                    metadata=payload,
                )
            )

        logger.info(
            f"[Retriever] Query='{query[:60]}...' → {len(chunks)} chunks from '{col_name}'"
        )
        return chunks

    def format_context(self, chunks: list[RetrievedChunk], max_chars: int = 3000) -> str:
        """Format retrieved chunks into a clean context block for the LLM prompt."""
        if not chunks:
            return "No relevant knowledge found."

        grouped = {}
        for chunk in chunks:
            doc_title = chunk.metadata.get("doc_title", chunk.source)
            section = chunk.metadata.get("section_heading")
            key = (doc_title, section)
            
            if key not in grouped:
                grouped[key] = {"score": chunk.score, "contents": []}
            else:
                grouped[key]["score"] = max(grouped[key]["score"], chunk.score)
            
            grouped[key]["contents"].append(chunk.content)

        parts = []
        total = 0
        for (doc_title, section), data in grouped.items():
            if section:
                header = f"[Source: {doc_title} | Section: {section} | Relevance: {data['score']:.2f}]"
            else:
                header = f"[Source: {doc_title} | Relevance: {data['score']:.2f}]"
            
            combined_content = "\n...\n".join(data["contents"])
            block = f"{header}\n{combined_content}"
            if total + len(block) > max_chars:
                break
            parts.append(block)
            total += len(block)

        return "\n\n---\n\n".join(parts)
