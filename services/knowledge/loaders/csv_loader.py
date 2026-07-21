"""CSV document loader — converts tabular data to readable prose for RAG."""
import csv
import io
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class CsvLoader:
    def load(self, file_path: str, max_rows: int = 2000) -> str:
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"CSV not found: {file_path}")

        rows = []
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            headers = reader.fieldnames or []
            for i, row in enumerate(reader):
                if i >= max_rows:
                    logger.warning(f"[CsvLoader] Truncated at {max_rows} rows")
                    break
                # Convert each row to "Key: Value, Key: Value" format
                parts = [f"{k}: {v}" for k, v in row.items() if v and v.strip()]
                rows.append(" | ".join(parts))

        header_line = f"Columns: {', '.join(headers)}\n\n"
        full_text = header_line + "\n".join(rows)
        logger.info(f"[CsvLoader] Loaded {len(rows)} rows from '{path.name}'")
        return full_text
