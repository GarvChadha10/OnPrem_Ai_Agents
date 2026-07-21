"""PDF document loader using PyMuPDF (fitz) — fast, no Java required."""
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class PdfLoader:
    def load(self, file_path: str) -> str:
        try:
            import fitz  # PyMuPDF
        except ImportError:
            raise ImportError("Install PyMuPDF: pip install pymupdf")

        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"PDF not found: {file_path}")

        doc = fitz.open(str(path))
        pages = []
        for page_num, page in enumerate(doc):
            text = page.get_text("text")
            if text.strip():
                pages.append(f"[Page {page_num + 1}]\n{text.strip()}")
        doc.close()

        full_text = "\n\n".join(pages)
        logger.info(f"[PdfLoader] Loaded {len(pages)} pages from '{path.name}'")
        return full_text
