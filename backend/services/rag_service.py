import logging
import numpy as np
from sentence_transformers import SentenceTransformer

from config import settings
from vectorstore.faiss_store import faiss_store
from ingestion.local_files import local_file_loader
from ingestion.base import DocumentChunk
from models.schemas import SourceType

logger = logging.getLogger("agentic-node.rag")


class RAGService:
    """RAG Pipeline - The Anchor.

    Handles embedding generation, document ingestion, and similarity search.
    All processing happens locally - embeddings never leave the Node.
    """

    def __init__(self):
        self.model: SentenceTransformer = None

    async def initialize(self):
        """Load the embedding model and FAISS index."""
        logger.info(f"Loading embedding model: {settings.embedding_model}")
        self.model = SentenceTransformer(settings.embedding_model)
        faiss_store.initialize()
        logger.info("RAG service ready")

    def embed_text(self, text: str) -> np.ndarray:
        """Generate embedding for a single text."""
        return self.model.encode([text], convert_to_numpy=True)[0]

    def embed_texts(self, texts: list[str]) -> np.ndarray:
        """Generate embeddings for multiple texts."""
        return self.model.encode(texts, convert_to_numpy=True, show_progress_bar=False)

    async def ingest_document(
        self, file_path: str, doc_id: str, source_type: SourceType
    ) -> list[DocumentChunk]:
        """Ingest a document: load -> chunk -> embed -> store in FAISS."""
        from pathlib import Path

        filename = Path(file_path).name

        # Load raw data
        raw_data = await local_file_loader.fetch(file_path=file_path)

        # Transform into chunks
        chunks = await local_file_loader.transform(
            raw_data=raw_data,
            doc_id=doc_id,
            source_name=filename,
        )

        if not chunks:
            logger.warning(f"No chunks created from '{filename}'")
            return []

        # Generate embeddings locally
        texts = [chunk.text for chunk in chunks]
        embeddings = self.embed_texts(texts)

        # Store in FAISS (on external drive)
        faiss_store.add_chunks(chunks, embeddings)

        logger.info(f"Ingested '{filename}': {len(chunks)} chunks embedded and indexed")
        return chunks

    async def retrieve(self, query: str, top_k: int = None) -> list[dict]:
        """Retrieve relevant chunks for a query."""
        if faiss_store.total_vectors == 0:
            return []

        k = top_k or settings.top_k
        query_embedding = self.embed_text(query)

        results = faiss_store.search(
            query_embedding=query_embedding,
            top_k=k,
            threshold=settings.similarity_threshold,
        )

        logger.info(f"Retrieved {len(results)} chunks for query: '{query[:50]}...'")
        return results

    def remove_document(self, doc_id: str):
        """Remove a document from the FAISS index."""
        faiss_store.remove_document(doc_id)


# Singleton
rag_service = RAGService()
