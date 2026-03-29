from fastapi import APIRouter, UploadFile, File, HTTPException
from typing import List
import uuid
import json
import aiofiles
from datetime import datetime
from pathlib import Path

from config import settings
from models.schemas import (
    DocumentInfo, DocumentListResponse, UploadResponse, SourceType
)

router = APIRouter(prefix="/api/documents", tags=["documents"])

# In-memory document registry (persisted to disk)
REGISTRY_FILE = "document_registry.json"


def _registry_path() -> Path:
    return settings.documents_path / REGISTRY_FILE


def _load_registry() -> dict:
    path = _registry_path()
    if path.exists():
        return json.loads(path.read_text())
    return {}


def _save_registry(registry: dict):
    path = _registry_path()
    path.write_text(json.dumps(registry, indent=2, default=str))


@router.post("/upload", response_model=UploadResponse)
async def upload_document(file: UploadFile = File(...)):
    """Upload a document to the Agentic Node for indexing."""
    if not settings.is_data_drive_mounted():
        raise HTTPException(
            status_code=503,
            detail="Data drive not mounted. Please connect your external drive."
        )

    # Validate file type
    allowed_extensions = {".pdf", ".txt", ".md", ".csv", ".docx"}
    suffix = Path(file.filename).suffix.lower()
    if suffix not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{suffix}'. Allowed: {allowed_extensions}"
        )

    # Save file to data drive
    doc_id = str(uuid.uuid4())
    save_dir = settings.documents_path / doc_id
    save_dir.mkdir(parents=True, exist_ok=True)
    file_path = save_dir / file.filename

    async with aiofiles.open(file_path, "wb") as f:
        content = await file.read()
        await f.write(content)

    # Import here to avoid circular imports at module level
    from services.rag_service import rag_service

    # Ingest and index the document
    chunks = await rag_service.ingest_document(
        file_path=str(file_path),
        doc_id=doc_id,
        source_type=SourceType.LOCAL_FILE,
    )

    # Register the document
    registry = _load_registry()
    registry[doc_id] = {
        "id": doc_id,
        "filename": file.filename,
        "source_type": SourceType.LOCAL_FILE.value,
        "size_bytes": len(content),
        "chunk_count": len(chunks),
        "indexed_at": datetime.utcnow().isoformat(),
        "metadata": {"original_path": str(file_path)},
    }
    _save_registry(registry)

    return UploadResponse(
        document_id=doc_id,
        filename=file.filename,
        chunks_created=len(chunks),
        message=f"Document '{file.filename}' indexed with {len(chunks)} chunks.",
    )


@router.get("", response_model=DocumentListResponse)
async def list_documents():
    """List all indexed documents."""
    registry = _load_registry()
    documents = []
    total_chunks = 0

    for doc_data in registry.values():
        documents.append(DocumentInfo(
            id=doc_data["id"],
            filename=doc_data["filename"],
            source_type=doc_data["source_type"],
            size_bytes=doc_data["size_bytes"],
            chunk_count=doc_data["chunk_count"],
            indexed_at=doc_data["indexed_at"],
            metadata=doc_data.get("metadata", {}),
        ))
        total_chunks += doc_data["chunk_count"]

    return DocumentListResponse(documents=documents, total_chunks=total_chunks)


@router.delete("/{doc_id}")
async def delete_document(doc_id: str):
    """Remove a document and its chunks from the index."""
    registry = _load_registry()
    if doc_id not in registry:
        raise HTTPException(status_code=404, detail="Document not found")

    # Remove from FAISS index
    from services.rag_service import rag_service
    rag_service.remove_document(doc_id)

    # Remove files from disk
    doc_dir = settings.documents_path / doc_id
    if doc_dir.exists():
        import shutil
        shutil.rmtree(doc_dir)

    # Remove from registry
    del registry[doc_id]
    _save_registry(registry)

    return {"message": f"Document {doc_id} deleted"}
