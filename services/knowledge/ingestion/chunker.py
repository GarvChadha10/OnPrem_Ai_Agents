"""
Knowledge Layer — Text Chunker
Splits documents into overlapping chunks for embedding.
Supports fixed-size, sentence-aware, and recursive splitting strategies.
"""
import re
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class TextChunk:
    content: str
    chunk_index: int
    total_chunks: int
    source: str
    metadata: dict


class RecursiveTextChunker:
    """
    Recursively splits text using a hierarchy of separators,
    similar to LangChain's RecursiveCharacterTextSplitter.
    """

    SEPARATORS = ["\n\n", "\n", ". ", "? ", "! ", " ", ""]

    def __init__(self, chunk_size: int = 512, chunk_overlap: int = 64):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def _is_stranded_header(self, text: str) -> bool:
        import re
        stripped = text.strip()
        if re.match(r'^#{1,6}\s+.*$', stripped, flags=re.MULTILINE):
            clean = re.sub(r'^#{1,6}\s+', '', stripped, flags=re.MULTILINE).strip()
            if len(clean) < 40 and '\n' not in clean:
                return True
        return False

    def split(
        self,
        text: str,
        source: str = "unknown",
        metadata: Optional[dict] = None,
    ) -> List[TextChunk]:
        """Split text into overlapping chunks."""
        raw_chunks = self._recursive_split(text.strip(), self.SEPARATORS)
        merged = self._merge_chunks(raw_chunks)
        
        # Post-process: merge stranded headers with the next chunk
        final_merged = []
        i = 0
        while i < len(merged):
            chunk = merged[i]
            if i < len(merged) - 1 and self._is_stranded_header(chunk):
                final_merged.append(chunk + "\n\n" + merged[i+1])
                i += 2
            else:
                final_merged.append(chunk)
                i += 1
                
        # Filter out any remaining chunks that are purely headers
        final_merged = [c for c in final_merged if not self._is_stranded_header(c)]

        chunks = []
        for i, content in enumerate(final_merged):
            chunks.append(
                TextChunk(
                    content=content.strip(),
                    chunk_index=i,
                    total_chunks=len(final_merged),
                    source=source,
                    metadata=metadata or {},
                )
            )
        return chunks

    def _recursive_split(self, text: str, separators: List[str]) -> List[str]:
        if not separators:
            return [text]

        separator = separators[0]
        remaining = separators[1:]

        if len(text) <= self.chunk_size:
            return [text]

        splits = text.split(separator) if separator else list(text)
        splits = [s for s in splits if s.strip()]

        result = []
        for s in splits:
            if len(s) <= self.chunk_size:
                result.append(s)
            else:
                result.extend(self._recursive_split(s, remaining))
        return result

    def _merge_chunks(self, splits: List[str]) -> List[str]:
        """Merge small splits into chunks of target size with overlap."""
        chunks = []
        current = ""

        for split in splits:
            candidate = (current + " " + split).strip() if current else split
            if len(candidate) <= self.chunk_size:
                current = candidate
            else:
                if current:
                    chunks.append(current)
                    # Apply overlap: take last `chunk_overlap` chars as new start
                    overlap_text = current[-self.chunk_overlap:] if self.chunk_overlap else ""
                    current = (overlap_text + " " + split).strip() if overlap_text else split
                else:
                    # Single split exceeds chunk_size — include as-is
                    chunks.append(split[:self.chunk_size])
                    current = ""

        if current:
            chunks.append(current)

        return [c for c in chunks if c.strip()]
