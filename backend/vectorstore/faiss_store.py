import logging
import json
import numpy as np
import faiss
from pathlib import Path
from typing import Optional

from config import settings
from ingestion.base import DocumentChunk

logger = logging.getLogger("agentic-node.vectorstore")


class FAISSStore:
    """Local FAISS vector store for the Agentic Node.

    All data stays on the user's device (external drive).
    The index and metadata are persisted to disk for cross-session use.
    """

    def __init__(self):
        self.index: Optional[faiss.IndexFlatIP] = None
        self.dimension: int = 384  # all-MiniLM-L6-v2 outputs 384-dim vectors
        self.chunks: list[dict] = []  # Metadata for each vector
        self._index_path = settings.faiss_index_path / "index.faiss"
        self._metadata_path = settings.faiss_index_path / "metadata.json"

    def initialize(self):
        """Load existing index from disk, or create a new one."""
        if self._index_path.exists() and self._metadata_path.exists():
            self.index = faiss.read_index(str(self._index_path))
            self.chunks = json.loads(self._metadata_path.read_text())
            logger.info(f"Loaded FAISS index with {self.index.ntotal} vectors")
        else:
            self.index = faiss.IndexFlatIP(self.dimension)  # Inner product (cosine similarity with normalized vectors)
            self.chunks = []
            logger.info("Created new FAISS index")

    def add_chunks(self, chunks: list[DocumentChunk], embeddings: np.ndarray):
        """Add document chunks with their embeddings to the index."""
        if self.index is None:
            self.initialize()

        # Normalize for cosine similarity
        faiss.normalize_L2(embeddings)

        self.index.add(embeddings)

        for chunk in chunks:
            self.chunks.append({
                "text": chunk.text,
                "doc_id": chunk.doc_id,
                "chunk_index": chunk.chunk_index,
                "source_name": chunk.source_name,
                "source_type": chunk.source_type,
                "page_number": chunk.page_number,
                "metadata": chunk.metadata,
            })

        self._save()
        logger.info(f"Added {len(chunks)} chunks. Total: {self.index.ntotal}")

    def search(self, query_embedding: np.ndarray, top_k: int = 5,
               threshold: float = 0.3) -> list[dict]:
        """Search for similar chunks. Returns chunks with similarity scores."""
        if self.index is None or self.index.ntotal == 0:
            return []

        # Normalize query
        query = query_embedding.reshape(1, -1).astype(np.float32)
        faiss.normalize_L2(query)

        # Search
        scores, indices = self.index.search(query, min(top_k, self.index.ntotal))

        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx == -1 or score < threshold:
                continue
            chunk_data = self.chunks[idx].copy()
            chunk_data["similarity_score"] = float(score)
            results.append(chunk_data)

        return results

    def remove_document(self, doc_id: str):
        """Remove all chunks for a document and rebuild the index.

        FAISS doesn't support deletion natively, so we rebuild.
        """
        if self.index is None:
            return

        # Find indices to keep
        keep_indices = [i for i, c in enumerate(self.chunks) if c["doc_id"] != doc_id]

        if len(keep_indices) == len(self.chunks):
            return  # Document not found

        if not keep_indices:
            # All chunks removed, reset index
            self.index = faiss.IndexFlatIP(self.dimension)
            self.chunks = []
            self._save()
            return

        # Reconstruct vectors for kept chunks
        vectors = np.zeros((len(keep_indices), self.dimension), dtype=np.float32)
        for new_idx, old_idx in enumerate(keep_indices):
            vectors[new_idx] = self.index.reconstruct(old_idx)

        # Rebuild
        new_index = faiss.IndexFlatIP(self.dimension)
        new_index.add(vectors)

        self.index = new_index
        self.chunks = [self.chunks[i] for i in keep_indices]
        self._save()
        logger.info(f"Removed document {doc_id}. Remaining: {self.index.ntotal} vectors")

    def _save(self):
        """Persist index and metadata to disk."""
        settings.faiss_index_path.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self.index, str(self._index_path))
        self._metadata_path.write_text(json.dumps(self.chunks, indent=2, default=str))

    @property
    def total_vectors(self) -> int:
        return self.index.ntotal if self.index else 0


# Singleton
faiss_store = FAISSStore()
