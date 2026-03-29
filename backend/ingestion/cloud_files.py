import logging
from pathlib import Path

from ingestion.base import DataSource, DocumentChunk
from ingestion.local_files import local_file_loader
from config import settings

logger = logging.getLogger("agentic-node.ingestion.cloud")


class CloudFileSource(DataSource):
    """Sync and ingest files from S3-compatible cloud storage.

    For the MVP demo, this downloads files from cloud storage to local
    cache, then processes them through the same pipeline as local files.
    This demonstrates the pattern without requiring real cloud credentials.

    In production, this would connect to:
    - Personal cloud storage (iCloud, Google Drive, OneDrive, Dropbox)
    - S3-compatible storage (AWS S3, MinIO, Wasabi)
    - Any file-based cloud service

    Key privacy point: files are pulled INTO the Node, processed locally,
    and only vector embeddings are stored. The cached files can be deleted
    after indexing.
    """

    def __init__(self, name: str, endpoint: str = "", bucket: str = "",
                 access_key: str = "", secret_key: str = ""):
        self.name = name
        self.endpoint = endpoint
        self.bucket = bucket
        self.access_key = access_key
        self.secret_key = secret_key
        self._connected = False

    async def connect(self) -> bool:
        """Test connection to cloud storage."""
        # For MVP, we simulate this with a local directory
        # In production, use boto3 or similar S3 client
        cloud_sim_path = settings.api_cache_path / "cloud_files" / self.name
        cloud_sim_path.mkdir(parents=True, exist_ok=True)
        self._connected = True
        logger.info(f"Cloud source '{self.name}' connected (simulated at {cloud_sim_path})")
        return True

    async def fetch(self, **kwargs) -> list[dict]:
        """Fetch file list from cloud storage and download to local cache."""
        cloud_sim_path = settings.api_cache_path / "cloud_files" / self.name

        files = []
        for file_path in cloud_sim_path.iterdir():
            if file_path.is_file() and file_path.suffix.lower() in {".pdf", ".txt", ".md", ".csv", ".docx"}:
                raw_data = await local_file_loader.fetch(file_path=str(file_path))
                for item in raw_data:
                    item["cloud_source"] = self.name
                    item["cloud_path"] = str(file_path)
                files.extend(raw_data)

        logger.info(f"Fetched {len(files)} items from cloud source '{self.name}'")
        return files

    async def transform(self, raw_data: list[dict], doc_id: str = "", **kwargs) -> list[DocumentChunk]:
        """Transform cloud file data into chunks."""
        return await local_file_loader.transform(
            raw_data=raw_data,
            doc_id=doc_id,
            source_name=f"cloud:{self.name}",
        )

    def get_metadata(self) -> dict:
        return {
            "type": "cloud_file",
            "name": self.name,
            "endpoint": self.endpoint,
            "bucket": self.bucket,
            "connected": self._connected,
        }
