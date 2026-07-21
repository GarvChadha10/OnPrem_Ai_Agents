"""Plain text / Markdown document loader."""
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class TextLoader:
    def load(self, file_path: str, encoding: str = "utf-8") -> str:
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        text = path.read_text(encoding=encoding, errors="replace")
        logger.info(f"[TextLoader] Loaded {len(text)} chars from '{path.name}'")
        return text
