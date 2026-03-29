import logging
from pathlib import Path
from typing import Optional

from ingestion.base import DataSource, DocumentChunk
from ingestion.chunker import chunker

logger = logging.getLogger("agentic-node.ingestion.local")


class LocalFileLoader(DataSource):
    """Load and process local files (PDF, TXT, MD, CSV, DOCX)."""

    def __init__(self):
        self.supported_extensions = {".pdf", ".txt", ".md", ".csv", ".docx"}

    async def connect(self) -> bool:
        return True  # Local files are always "connected"

    async def fetch(self, file_path: str = "", **kwargs) -> list[dict]:
        """Read a file and return its content as raw data."""
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        suffix = path.suffix.lower()
        if suffix not in self.supported_extensions:
            raise ValueError(f"Unsupported file type: {suffix}")

        if suffix == ".pdf":
            return self._load_pdf(path)
        elif suffix == ".docx":
            return self._load_docx(path)
        elif suffix in {".txt", ".md", ".csv"}:
            return self._load_text(path)

        return []

    async def transform(
        self,
        raw_data: list[dict],
        doc_id: str = "",
        source_name: str = "",
    ) -> list[DocumentChunk]:
        """Transform raw file data into document chunks."""
        all_chunks = []

        for item in raw_data:
            chunks = chunker.chunk_text(
                text=item["text"],
                doc_id=doc_id,
                source_name=source_name,
                source_type="local_file",
                page_number=item.get("page_number"),
                metadata=item.get("metadata", {}),
            )
            all_chunks.extend(chunks)

        logger.info(f"Created {len(all_chunks)} chunks from '{source_name}'")
        return all_chunks

    def get_metadata(self) -> dict:
        return {
            "type": "local_file",
            "supported_formats": list(self.supported_extensions),
        }

    def _load_pdf(self, path: Path) -> list[dict]:
        """Extract text from PDF, page by page."""
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        pages = []
        for i, page in enumerate(reader.pages):
            text = page.extract_text()
            if text and text.strip():
                pages.append({
                    "text": text,
                    "page_number": i + 1,
                    "metadata": {"total_pages": len(reader.pages)},
                })

        logger.info(f"Loaded PDF '{path.name}': {len(pages)} pages with text")
        return pages

    def _load_docx(self, path: Path) -> list[dict]:
        """Extract text from DOCX."""
        from docx import Document

        doc = Document(str(path))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        full_text = "\n".join(paragraphs)

        return [{"text": full_text, "metadata": {"paragraph_count": len(paragraphs)}}]

    def _load_text(self, path: Path) -> list[dict]:
        """Load plain text files."""
        text = path.read_text(encoding="utf-8", errors="replace")
        return [{"text": text, "metadata": {"encoding": "utf-8"}}]


# Singleton
local_file_loader = LocalFileLoader()
