"""
Knowledge Auto-Ingestion Watcher
Watches a directory for new/modified files and automatically ingests them
into the Qdrant knowledge base. Uses a file manifest to skip already-ingested,
unchanged files (based on SHA-256 hash).

Supported file types: .md, .txt, .pdf
"""
import asyncio
import hashlib
import json
import logging
import os
import threading
from pathlib import Path
from typing import Optional

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from .pipeline import IngestionPipeline

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {".md", ".txt", ".pdf"}
MANIFEST_FILENAME = ".ingest_manifest.json"


def _file_hash(path: Path) -> str:
    """SHA-256 hash of a file for change detection."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class KnowledgeWatcher:
    """
    Watches `watch_dir` for new/changed files and ingests them into Qdrant
    under the given `tenant_id`.

    Usage:
        watcher = KnowledgeWatcher(watch_dir="/app/hr_data", tenant_id="enterprise_corp")
        await watcher.start()          # starts background thread + initial sweep
        ...
        await watcher.stop()
    """

    def __init__(self, watch_dir: str, tenant_id: str, doc_type: str = "policy"):
        self.watch_dir = Path(watch_dir)
        self.tenant_id = tenant_id
        self.doc_type = doc_type
        self.pipeline = IngestionPipeline()
        self.manifest_path = self.watch_dir / MANIFEST_FILENAME
        self._manifest: dict = {}           # {filepath: hash}
        self._observer: Optional[Observer] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    # ── Manifest helpers ──────────────────────────────────────────────────────

    def _load_manifest(self):
        if self.manifest_path.exists():
            try:
                self._manifest = json.loads(self.manifest_path.read_text())
            except Exception:
                self._manifest = {}

    def _save_manifest(self):
        try:
            self.manifest_path.write_text(json.dumps(self._manifest, indent=2))
        except Exception as e:
            logger.warning(f"[Watcher] Could not save manifest: {e}")

    # ── Ingestion ─────────────────────────────────────────────────────────────

    async def _ingest_file(self, path: Path) -> bool:
        """Ingest a single file. Returns True if ingestion was performed."""
        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            return False
        if path.name.startswith("."):          # skip hidden files / manifests
            return False

        # Skip known non-policy subdirectories (e.g. payslips/ contains JSON)
        IGNORE_DIRS = {"payslips", "generated_pdfs", "__pycache__"}
        if any(part in IGNORE_DIRS for part in path.parts):
            return False

        try:
            current_hash = _file_hash(path)
        except Exception as e:
            logger.warning(f"[Watcher] Cannot hash {path}: {e}")
            return False

        key = str(path)
        if self._manifest.get(key) == current_hash:
            logger.debug(f"[Watcher] Unchanged, skipping: {path.name}")
            return False

        logger.info(f"[Watcher] Ingesting: {path.name}")
        try:
            # Delete old chunks if this is an update (not first-time ingest)
            if key in self._manifest:
                logger.info(f"[Watcher] File changed — clearing old chunks for: {path.name}")
                try:
                    await self.pipeline.delete_source(source=path.name, tenant_id=self.tenant_id)
                except Exception as e:
                    logger.warning(f"[Watcher] Could not delete old chunks (possibly collection doesn't exist): {e}")

            if path.suffix.lower() in {".md", ".txt"}:
                text = path.read_text(encoding="utf-8", errors="replace")
                count = await self.pipeline.ingest_text(
                    text=text,
                    source=path.name,
                    tenant_id=self.tenant_id,
                    doc_type=self.doc_type,
                    metadata={"source_file": path.name},
                )
            else:
                count = await self.pipeline.ingest_file(
                    file_path=str(path),
                    tenant_id=self.tenant_id,
                    metadata={"source_file": path.name},
                )

            self._manifest[key] = current_hash
            self._save_manifest()
            logger.info(f"[Watcher] ✅ Ingested {count} chunks from {path.name}")
            return True

        except Exception as e:
            logger.error(f"[Watcher] ❌ Failed to ingest {path.name}: {e}", exc_info=True)
            return False

    async def _sweep(self):
        """Scan all supported files in watch_dir and ingest new/changed ones."""
        if not self.watch_dir.exists():
            logger.warning(f"[Watcher] Watch dir does not exist: {self.watch_dir}")
            return
        self._load_manifest()
        ingested = 0
        for path in sorted(self.watch_dir.rglob("*")):
            if path.is_file():
                if await self._ingest_file(path):
                    ingested += 1
        if ingested:
            logger.info(f"[Watcher] Sweep complete — ingested {ingested} file(s)")
        else:
            logger.info(f"[Watcher] Sweep complete — all files already up to date")

    # ── Watchdog event handler ────────────────────────────────────────────────

    def _schedule_ingest(self, path_str: str):
        """Called from watchdog thread — schedule coroutine on the asyncio loop."""
        path = Path(path_str)
        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            return
        if path.name.startswith("."):
            return
        if self._loop and not self._loop.is_closed():
            asyncio.run_coroutine_threadsafe(self._ingest_file(path), self._loop)

    class _Handler(FileSystemEventHandler):
        def __init__(self, watcher: "KnowledgeWatcher"):
            self._watcher = watcher

        def on_created(self, event):
            if not event.is_directory:
                logger.info(f"[Watcher] New file detected: {event.src_path}")
                self._watcher._schedule_ingest(event.src_path)

        def on_modified(self, event):
            if not event.is_directory:
                logger.info(f"[Watcher] File modified: {event.src_path}")
                self._watcher._schedule_ingest(event.src_path)

        def on_moved(self, event):
            if not event.is_directory:
                logger.info(f"[Watcher] File moved to: {event.dest_path}")
                self._watcher._schedule_ingest(event.dest_path)

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    async def start(self):
        """Start the watcher: initial sweep + background observer."""
        self._loop = asyncio.get_running_loop()
        self.watch_dir.mkdir(parents=True, exist_ok=True)

        logger.info(f"[Watcher] Starting — watching '{self.watch_dir}' for tenant '{self.tenant_id}'")

        # Initial sweep on startup
        await self._sweep()

        # Start watchdog observer in a background thread
        handler = self._Handler(self)
        self._observer = Observer()
        self._observer.schedule(handler, str(self.watch_dir), recursive=True)
        self._observer.start()
        logger.info(f"[Watcher] Observer running — drop any .md/.txt/.pdf into '{self.watch_dir}' to auto-ingest")

    async def stop(self):
        """Stop the watchdog observer."""
        if self._observer:
            self._observer.stop()
            self._observer.join()
            logger.info("[Watcher] Observer stopped")
