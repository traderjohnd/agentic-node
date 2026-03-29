from typing import Optional
from ingestion.base import DocumentChunk


class TextChunker:
    """Split text into overlapping chunks with metadata preservation."""

    def __init__(self, chunk_size: int = 512, chunk_overlap: int = 50):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk_text(
        self,
        text: str,
        doc_id: str,
        source_name: str,
        source_type: str,
        page_number: Optional[int] = None,
        metadata: Optional[dict] = None,
    ) -> list[DocumentChunk]:
        """Split text into overlapping chunks."""
        if not text or not text.strip():
            return []

        # Split into sentences first for cleaner boundaries
        sentences = self._split_into_sentences(text)
        chunks = []
        current_chunk = ""
        chunk_index = 0

        for sentence in sentences:
            # If adding this sentence would exceed chunk size, save current chunk
            if len(current_chunk) + len(sentence) > self.chunk_size and current_chunk:
                chunks.append(DocumentChunk(
                    text=current_chunk.strip(),
                    doc_id=doc_id,
                    chunk_index=chunk_index,
                    source_name=source_name,
                    source_type=source_type,
                    page_number=page_number,
                    metadata=metadata or {},
                ))
                chunk_index += 1

                # Keep overlap from end of previous chunk
                words = current_chunk.split()
                overlap_words = words[-self.chunk_overlap:] if len(words) > self.chunk_overlap else words
                current_chunk = " ".join(overlap_words) + " "

            current_chunk += sentence + " "

        # Don't forget the last chunk
        if current_chunk.strip():
            chunks.append(DocumentChunk(
                text=current_chunk.strip(),
                doc_id=doc_id,
                chunk_index=chunk_index,
                source_name=source_name,
                source_type=source_type,
                page_number=page_number,
                metadata=metadata or {},
            ))

        return chunks

    def _split_into_sentences(self, text: str) -> list[str]:
        """Simple sentence splitting."""
        import re
        # Split on sentence-ending punctuation followed by whitespace
        sentences = re.split(r'(?<=[.!?])\s+', text)
        return [s for s in sentences if s.strip()]


# Singleton instance
chunker = TextChunker()
