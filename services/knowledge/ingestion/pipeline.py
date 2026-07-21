"""
Knowledge Layer — Full Ingestion Pipeline
Document → Load → Chunk → Embed → Upsert to Qdrant
"""
import logging
import os
from pathlib import Path
from typing import Optional
from uuid import uuid4

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from .chunker import RecursiveTextChunker, TextChunk
from .embedder import get_embedding_model

logger = logging.getLogger(__name__)

QDRANT_HOST = os.getenv("QDRANT_HOST", "qdrant")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY") or None
COLLECTION_PREFIX = os.getenv("QDRANT_COLLECTION_PREFIX", "tenant_")


class IngestionPipeline:
    """
    End-to-end ingestion: load documents, chunk, embed, and store in Qdrant.
    Each tenant gets its own collection: tenant_{tenant_id}
    """

    def __init__(
        self,
        chunk_size: int = 2048,
        chunk_overlap: int = 256,
        batch_size: int = 32,
    ):
        self.chunker = RecursiveTextChunker(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        self.embedder = get_embedding_model()
        self.batch_size = batch_size
        self._client: Optional[AsyncQdrantClient] = None

    async def _get_client(self) -> AsyncQdrantClient:
        if self._client is None:
            self._client = AsyncQdrantClient(
                url=f"http://{QDRANT_HOST}:{QDRANT_PORT}", api_key=QDRANT_API_KEY
            )
        return self._client

    def _collection_name(self, tenant_id: str) -> str:
        return f"{COLLECTION_PREFIX}{tenant_id}"

    async def _ensure_collection(self, tenant_id: str) -> None:
        client = await self._get_client()
        col_name = self._collection_name(tenant_id)
        existing = await client.get_collections()
        names = [c.name for c in existing.collections]
        if col_name not in names:
            await client.create_collection(
                collection_name=col_name,
                vectors_config=VectorParams(
                    size=self.embedder.dim,
                    distance=Distance.COSINE,
                ),
            )
            logger.info(f"[Pipeline] Created Qdrant collection '{col_name}'")

    async def ingest_text(
        self,
        text: str,
        source: str,
        tenant_id: str,
        doc_type: str = "text",
        metadata: Optional[dict] = None,
    ) -> int:
        """Ingest raw text. Returns number of chunks stored."""
        await self._ensure_collection(tenant_id)
        client = await self._get_client()
        col_name = self._collection_name(tenant_id)

        # 1. Extract doc_title and chunk by sections
        lines = text.split("\n")
        doc_title = None
        for line in lines:
            if line.startswith("# "):
                doc_title = line[2:].strip()
                break
        if not doc_title:
            doc_title = Path(source).stem.replace("_", " ").title()

        sections = []
        current_section_title = None
        current_section_lines = []
        
        for line in lines:
            if line.startswith("## "):
                if current_section_lines:
                    sections.append((current_section_title, "\n".join(current_section_lines)))
                current_section_title = line[3:].strip()
                current_section_lines = [line]
            else:
                current_section_lines.append(line)
                
        if current_section_lines:
            sections.append((current_section_title, "\n".join(current_section_lines)))

        chunks = []
        global_chunk_idx = 0
        for sec_title, sec_text in sections:
            sec_metadata = metadata.copy() if metadata else {}
            sec_metadata["doc_title"] = doc_title
            if sec_title:
                sec_metadata["section_heading"] = sec_title
                
            sec_chunks: list[TextChunk] = self.chunker.split(
                sec_text, source=source, metadata=sec_metadata
            )
            for c in sec_chunks:
                c.chunk_index = global_chunk_idx
                chunks.append(c)
                global_chunk_idx += 1
                
        for c in chunks:
            c.total_chunks = len(chunks)

        if not chunks:
            logger.warning(f"[Pipeline] No chunks produced from '{source}'")
            return 0

        # 2. Embed in batches
        all_texts = [c.content for c in chunks]
        all_vectors = []
        for i in range(0, len(all_texts), self.batch_size):
            batch = all_texts[i : i + self.batch_size]
            all_vectors.extend(self.embedder.embed(batch))

        # 3. Build Qdrant points
        points = []
        for chunk, vector in zip(chunks, all_vectors):
            points.append(
                PointStruct(
                    id=str(uuid4()),
                    vector=vector,
                    payload={
                        "content": chunk.content,
                        "source": chunk.source,
                        "chunk_index": chunk.chunk_index,
                        "total_chunks": chunk.total_chunks,
                        "tenant_id": tenant_id,
                        "doc_type": doc_type,
                        **(chunk.metadata),
                    },
                )
            )

        # 4. Upsert to Qdrant (in batches of 100)
        total_upserted = 0
        for i in range(0, len(points), 100):
            batch = points[i : i + 100]
            await client.upsert(collection_name=col_name, points=batch)
            total_upserted += len(batch)

        logger.info(
            f"[Pipeline] Ingested {total_upserted} chunks from '{source}' → '{col_name}'"
        )
        return total_upserted

    async def ingest_file(
        self,
        file_path: str,
        tenant_id: str,
        metadata: Optional[dict] = None,
    ) -> int:
        """Auto-detect file type and ingest."""
        path = Path(file_path)
        suffix = path.suffix.lower()

        if suffix == ".pdf":
            from loaders.pdf_loader import PdfLoader
            text = PdfLoader().load(file_path)
            doc_type = "pdf"
        elif suffix == ".csv":
            from loaders.csv_loader import CsvLoader
            text = CsvLoader().load(file_path)
            doc_type = "csv"
        else:
            from loaders.text_loader import TextLoader
            text = TextLoader().load(file_path)
            doc_type = "text"

        return await self.ingest_text(
            text=text,
            source=path.name,
            tenant_id=tenant_id,
            doc_type=doc_type,
            metadata={"filename": path.name, **(metadata or {})},
        )

    async def delete_source(self, source: str, tenant_id: str) -> int:
        """Delete all points from a specific source document."""
        from qdrant_client.models import Filter, FieldCondition, MatchValue

        client = await self._get_client()
        col_name = self._collection_name(tenant_id)
        result = await client.delete(
            collection_name=col_name,
            points_selector=Filter(
                must=[FieldCondition(key="source", match=MatchValue(value=source))]
            ),
        )
        logger.info(f"[Pipeline] Deleted points for source '{source}' from '{col_name}'")
        return result.operation_id or 0
