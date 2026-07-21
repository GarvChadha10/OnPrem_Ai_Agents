"""
Knowledge Service — FastAPI Application (Layer 6)
Exposes REST endpoints for document ingestion and knowledge retrieval.
"""
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from ingestion.pipeline import IngestionPipeline
from retrieval.retriever import KnowledgeRetriever

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

pipeline = IngestionPipeline()
retriever = KnowledgeRetriever()

UPLOAD_DIR = Path("/app/documents")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Knowledge Service starting...")

    # ── Auto-ingest watcher ──────────────────────────────────────────────────
    # Mount: docker-compose maps ./data/hr_data -> /app/hr_data
    # Drop any .md/.txt/.pdf into data/hr_data/ and it will auto-ingest.
    watch_dir  = os.getenv("WATCH_DIR",    "/app/hr_data")
    watch_tenant = os.getenv("WATCH_TENANT", "enterprise_corp")
    watch_doc_type = os.getenv("WATCH_DOC_TYPE", "policy")

    from ingestion.watcher import KnowledgeWatcher
    watcher = KnowledgeWatcher(watch_dir=watch_dir, tenant_id=watch_tenant, doc_type=watch_doc_type)
    await watcher.start()

    yield

    await watcher.stop()
    logger.info("Knowledge Service shutting down.")


app = FastAPI(
    title="Knowledge Service",
    description="Document ingestion and RAG retrieval for the Agent Platform",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("ALLOWED_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Models ──────────────────────────────────────────────────────────────────

class IngestTextRequest(BaseModel):
    text: str
    source: str
    tenant_id: str
    doc_type: str = "text"
    metadata: dict = {}


class RetrieveRequest(BaseModel):
    query: str
    tenant_id: str
    top_k: int = 5
    score_threshold: float = 0.4
    doc_type_filter: Optional[str] = None


class RetrieveResponse(BaseModel):
    query: str
    tenant_id: str
    results: list[dict]
    context: str


# ── Endpoints ────────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok", "service": "knowledge"}


@app.post("/ingest/text", summary="Ingest raw text")
async def ingest_text(req: IngestTextRequest):
    try:
        count = await pipeline.ingest_text(
            text=req.text,
            source=req.source,
            tenant_id=req.tenant_id,
            doc_type=req.doc_type,
            metadata=req.metadata,
        )
        return {"status": "success", "chunks_ingested": count, "source": req.source}
    except Exception as e:
        logger.error(f"Ingest error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/ingest/file", summary="Upload and ingest a file (PDF, CSV, TXT)")
async def ingest_file(
    file: UploadFile = File(...),
    tenant_id: str = Form(...),
    metadata: str = Form("{}"),
):
    import json

    dest = UPLOAD_DIR / file.filename
    try:
        dest.write_bytes(await file.read())
        meta = json.loads(metadata)
        count = await pipeline.ingest_file(
            file_path=str(dest), tenant_id=tenant_id, metadata=meta
        )
        return {
            "status": "success",
            "filename": file.filename,
            "chunks_ingested": count,
        }
    except Exception as e:
        logger.error(f"File ingest error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if dest.exists():
            dest.unlink()


@app.post("/retrieve", response_model=RetrieveResponse, summary="Semantic knowledge retrieval")
async def retrieve(req: RetrieveRequest):
    try:
        chunks = await retriever.retrieve(
            query=req.query,
            tenant_id=req.tenant_id,
            top_k=req.top_k,
            score_threshold=req.score_threshold,
            doc_type_filter=req.doc_type_filter,
        )
        context = retriever.format_context(chunks)
        return RetrieveResponse(
            query=req.query,
            tenant_id=req.tenant_id,
            results=[
                {
                    "content": c.content,
                    "source": c.source,
                    "score": c.score,
                    "doc_type": c.doc_type,
                    "metadata": c.metadata,
                }
                for c in chunks
            ],
            context=context,
        )
    except Exception as e:
        logger.error(f"Retrieval error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/source/{tenant_id}/{source}", summary="Delete all chunks from a source")
async def delete_source(tenant_id: str, source: str):
    try:
        await pipeline.delete_source(source=source, tenant_id=tenant_id)
        return {"status": "deleted", "source": source, "tenant_id": tenant_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8004, reload=True)
