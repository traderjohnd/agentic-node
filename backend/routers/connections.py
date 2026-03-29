"""
Connections Dashboard API - Manage data source connections.

Each connection represents a data source (local folder, cloud storage,
email, bank, etc.) that feeds into the user's Agentic Node.
"""

import os
import uuid
import logging
from pathlib import Path
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List

from services.structured_db import get_db

logger = logging.getLogger("agentic-node.connections")

router = APIRouter(prefix="/api/connections", tags=["connections"])

# --- Host path mapping ---
# Docker mounts host drives under /host/
# e.g., C:\Users\johnd -> /host/C/Users/johnd
#        D:\            -> /host/D
HOST_MOUNT_ROOT = "/host"

# Available drive mounts (detected at startup)
def get_available_drives() -> list[dict]:
    """Detect which host drives are mounted under /host/."""
    drives = []
    host_path = Path(HOST_MOUNT_ROOT)
    if host_path.exists():
        for entry in sorted(host_path.iterdir()):
            if entry.is_dir():
                drives.append({
                    "name": f"{entry.name}:",
                    "path": str(entry),
                    "host_path": f"{entry.name}:\\",
                })
    return drives


def host_path_to_container(host_path: str) -> str:
    """Convert a Windows host path to container path.
    e.g., 'C:\\Users\\johnd\\Documents' -> '/host/C/Users/johnd/Documents'
    """
    # Normalize the path
    normalized = host_path.replace("\\", "/")
    # Handle drive letter: C:/... -> /host/C/...
    if len(normalized) >= 2 and normalized[1] == ":":
        drive = normalized[0].upper()
        rest = normalized[2:].lstrip("/")
        return f"{HOST_MOUNT_ROOT}/{drive}/{rest}" if rest else f"{HOST_MOUNT_ROOT}/{drive}"
    return normalized


def container_path_to_host(container_path: str) -> str:
    """Convert a container path back to Windows host path.
    e.g., '/host/C/Users/johnd/Documents' -> 'C:\\Users\\johnd\\Documents'
    """
    if container_path.startswith(HOST_MOUNT_ROOT + "/"):
        rest = container_path[len(HOST_MOUNT_ROOT) + 1:]
        parts = rest.split("/", 1)
        drive = parts[0]
        remainder = parts[1] if len(parts) > 1 else ""
        return f"{drive}:\\{remainder}".replace("/", "\\")
    return container_path


# --- Request/Response Models ---

class ConnectionCreate(BaseModel):
    name: str
    connector_type: str  # 'local_folder', 'cloud_storage', 'email', 'calendar', 'banking', 'contacts'
    config: dict = {}


class ConnectionUpdate(BaseModel):
    name: Optional[str] = None
    status: Optional[str] = None
    config: Optional[dict] = None


class ConnectionResponse(BaseModel):
    id: str
    name: str
    connector_type: str
    config: dict
    status: str
    last_sync: Optional[str]
    item_count: int
    storage_bytes: int
    rag_indexed_count: int = 0
    error_message: Optional[str]
    created_at: str
    updated_at: str


# --- Endpoints ---

@router.get("")
async def list_connections():
    """List all data source connections for the dashboard."""
    db = get_db()
    connections = db.list_connections()
    # Enrich with RAG indexed count
    for conn in connections:
        conn["rag_indexed_count"] = db.get_rag_count(conn["id"])
    return connections


@router.post("", response_model=ConnectionResponse)
async def create_connection(req: ConnectionCreate):
    """Add a new data source connection."""
    db = get_db()
    conn_id = str(uuid.uuid4())[:8]

    # Validate connector type
    valid_types = ['local_folder', 'cloud_storage', 'email', 'calendar', 'banking', 'contacts', 'photos']
    if req.connector_type not in valid_types:
        raise HTTPException(status_code=400, detail=f"Invalid connector type. Must be one of: {valid_types}")

    # For local_folder, validate the path exists
    if req.connector_type == 'local_folder':
        folder_path = req.config.get('path', '')
        if folder_path and not Path(folder_path).exists():
            logger.warning(f"Local folder path does not exist: {folder_path}")

    connection = db.add_connection(
        id=conn_id,
        name=req.name,
        connector_type=req.connector_type,
        config=req.config,
    )

    logger.info(f"Created connection: {req.name} ({req.connector_type})")
    return connection


@router.get("/{conn_id}", response_model=ConnectionResponse)
async def get_connection(conn_id: str):
    """Get a specific connection."""
    db = get_db()
    connection = db.get_connection(conn_id)
    if not connection:
        raise HTTPException(status_code=404, detail="Connection not found")
    return connection


@router.patch("/{conn_id}", response_model=ConnectionResponse)
async def update_connection(conn_id: str, req: ConnectionUpdate):
    """Update a connection's settings."""
    db = get_db()
    connection = db.get_connection(conn_id)
    if not connection:
        raise HTTPException(status_code=404, detail="Connection not found")

    updates = {}
    if req.name is not None:
        updates["name"] = req.name
    if req.status is not None:
        updates["status"] = req.status
    if req.config is not None:
        updates["config"] = req.config

    if updates:
        connection = db.update_connection(conn_id, **updates)

    return connection


@router.delete("/{conn_id}")
async def delete_connection(conn_id: str):
    """Delete a connection and all associated data."""
    db = get_db()
    connection = db.get_connection(conn_id)
    if not connection:
        raise HTTPException(status_code=404, detail="Connection not found")

    db.delete_connection(conn_id)
    logger.info(f"Deleted connection: {connection['name']}")
    return {"message": f"Connection '{connection['name']}' deleted"}


@router.post("/{conn_id}/sync")
async def sync_connection(conn_id: str):
    """Trigger a sync for a data source connection."""
    db = get_db()
    connection = db.get_connection(conn_id)
    if not connection:
        raise HTTPException(status_code=404, detail="Connection not found")

    connector_type = connection["connector_type"]

    # Update status to syncing
    db.update_connection(conn_id, status="syncing")

    try:
        if connector_type == "local_folder":
            result = await _sync_local_folder(conn_id, connection)
        else:
            # Other connector types will be implemented as we build them
            result = {"item_count": 0, "message": f"{connector_type} sync not yet implemented"}

        from datetime import datetime
        db.update_connection(
            conn_id,
            status="connected",
            last_sync=datetime.utcnow().isoformat(),
            item_count=result.get("item_count", 0),
            storage_bytes=result.get("storage_bytes", 0),
        )
        logger.info(f"Synced connection: {connection['name']} - {result.get('item_count', 0)} items")
        return {"status": "success", **result}

    except Exception as e:
        db.update_connection(conn_id, status="error", error_message=str(e))
        logger.error(f"Sync failed for {connection['name']}: {e}")
        raise HTTPException(status_code=500, detail=f"Sync failed: {str(e)}")


@router.get("/stats/overview")
async def get_stats():
    """Get overall database statistics for the dashboard."""
    db = get_db()
    return db.get_stats()


# --- Folder Browser API ---

@router.get("/browse/drives")
async def list_drives():
    """List available host drives mounted in the container."""
    drives = get_available_drives()
    if not drives:
        return {"drives": [], "message": "No host drives mounted. Restart Docker to apply drive mounts."}
    return {"drives": drives}


@router.get("/browse/folders")
async def browse_folders(path: str = ""):
    """Browse folders on the host filesystem.

    Accepts either:
    - A container path (e.g., /host/C/Users/johnd)
    - A Windows host path (e.g., C:\\Users\\johnd) which gets auto-converted
    """
    if not path:
        # Return top-level drives
        return await list_drives()

    # Convert Windows path to container path if needed
    container_path = path
    if len(path) >= 2 and path[1] == ":" or path[1:3] == ":\\":
        container_path = host_path_to_container(path)

    target = Path(container_path)
    if not target.exists():
        raise HTTPException(status_code=404, detail=f"Path not found: {path}")
    if not target.is_dir():
        raise HTTPException(status_code=400, detail="Path is not a directory")

    # Security check: must be under /host/
    if not str(target.resolve()).startswith(HOST_MOUNT_ROOT):
        raise HTTPException(status_code=403, detail="Access denied: can only browse mounted host paths")

    folders = []
    files_count = 0

    try:
        for entry in sorted(target.iterdir()):
            try:
                if entry.is_dir():
                    # Skip hidden and system folders
                    if entry.name.startswith('.') or entry.name in (
                        '$Recycle.Bin', 'System Volume Information',
                        'WindowsApps', 'AppData', '$RECYCLE.BIN',
                        'node_modules', '__pycache__', '.git',
                    ):
                        continue
                    folders.append({
                        "name": entry.name,
                        "path": str(entry),
                        "host_path": container_path_to_host(str(entry)),
                        "type": "folder",
                    })
                else:
                    files_count += 1
            except PermissionError:
                continue
    except PermissionError:
        raise HTTPException(status_code=403, detail=f"Permission denied: {path}")

    return {
        "current_path": container_path,
        "host_path": container_path_to_host(container_path),
        "parent_path": str(target.parent) if str(target) != HOST_MOUNT_ROOT else None,
        "parent_host_path": container_path_to_host(str(target.parent)) if str(target) != HOST_MOUNT_ROOT else None,
        "folders": folders,
        "files_count": files_count,
    }


# --- Sync Implementations ---

async def _sync_local_folder(conn_id: str, connection: dict) -> dict:
    """Scan a local folder, catalog files, and ingest text documents into RAG."""
    folder_path = connection["config"].get("path", "")
    if not folder_path:
        raise ValueError("No folder path configured")

    # Convert Windows host path to container path if needed
    container_path = folder_path
    if len(folder_path) >= 2 and folder_path[1] == ":":
        container_path = host_path_to_container(folder_path)

    path = Path(container_path)
    if not path.exists():
        raise ValueError(f"Folder not found: {folder_path} (resolved to: {container_path})")

    db = get_db()

    # File types we catalog (all media + documents)
    all_extensions = [
        ".pdf", ".txt", ".md", ".csv", ".docx",
        ".jpg", ".jpeg", ".png", ".gif",
        ".mp3", ".wav", ".mp4", ".mov",
    ]

    # File types we can actually ingest into RAG (text-based)
    rag_extensions = {".pdf", ".txt", ".md", ".csv", ".docx"}

    item_count = 0
    total_bytes = 0
    rag_ingested = 0
    rag_errors = 0

    # Import RAG service for ingestion
    from services.rag_service import rag_service
    from models.schemas import SourceType

    for file_path in path.rglob("*"):
        if file_path.is_file() and file_path.suffix.lower() in all_extensions:
            file_stat = file_path.stat()
            file_type = _get_file_type(file_path.suffix.lower())

            file_id = f"{conn_id}_{file_path.name}_{file_stat.st_size}"

            db.add_file(
                id=file_id,
                connection_id=conn_id,
                file_path=str(file_path),
                file_name=file_path.name,
                file_type=file_type,
                size_bytes=file_stat.st_size,
                last_modified=str(file_stat.st_mtime),
            )

            # Ingest text-based files into RAG (chunk + embed)
            if file_path.suffix.lower() in rag_extensions:
                try:
                    doc_id = f"conn_{conn_id}_{file_path.stem}"
                    chunks = await rag_service.ingest_document(
                        file_path=str(file_path),
                        doc_id=doc_id,
                        source_type=SourceType.LOCAL_FILE,
                    )
                    rag_ingested += 1
                    # Mark file as indexed in FAISS
                    db.mark_file_indexed(file_id, indexed_in_faiss=True)
                    logger.info(f"RAG ingested: {file_path.name} ({len(chunks)} chunks)")
                except Exception as e:
                    rag_errors += 1
                    logger.warning(f"Failed to RAG ingest {file_path.name}: {e}")

            item_count += 1
            total_bytes += file_stat.st_size

    logger.info(
        f"Sync complete: {item_count} files cataloged, "
        f"{rag_ingested} ingested into RAG, {rag_errors} errors"
    )
    return {"item_count": item_count, "storage_bytes": total_bytes, "rag_ingested": rag_ingested}


def _get_file_type(suffix: str) -> str:
    """Map file extension to type category."""
    type_map = {
        ".pdf": "pdf", ".txt": "txt", ".md": "txt", ".csv": "csv", ".docx": "docx",
        ".jpg": "image", ".jpeg": "image", ".png": "image", ".gif": "image", ".webp": "image",
        ".mp3": "audio", ".wav": "audio", ".flac": "audio", ".aac": "audio",
        ".mp4": "video", ".mov": "video", ".avi": "video", ".mkv": "video",
    }
    return type_map.get(suffix, "other")
