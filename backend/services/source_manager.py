import logging
from datetime import datetime

from models.schemas import DataSourceConfig, DataSourceStatus, SourceType
from ingestion.api_source import APIDataSource
from ingestion.cloud_files import CloudFileSource
from services.rag_service import rag_service

logger = logging.getLogger("agentic-node.sources")


class SourceManager:
    """Manages data source connections and syncing."""

    def __init__(self):
        self._sources: dict[str, object] = {}

    async def add_source(self, config: DataSourceConfig) -> DataSourceStatus:
        """Add and connect a new data source."""
        if config.source_type == SourceType.API:
            source = APIDataSource(
                name=config.name,
                api_url=config.config.get("url", ""),
                api_key=config.config.get("api_key", ""),
                params=config.config.get("params", {}),
            )
        elif config.source_type == SourceType.CLOUD_FILE:
            source = CloudFileSource(
                name=config.name,
                endpoint=config.config.get("endpoint", ""),
                bucket=config.config.get("bucket", ""),
                access_key=config.config.get("access_key", ""),
                secret_key=config.config.get("secret_key", ""),
            )
        else:
            return DataSourceStatus(
                name=config.name,
                source_type=config.source_type,
                connected=False,
                error="Unsupported source type for dynamic connection",
            )

        connected = await source.connect()
        self._sources[config.name] = source

        return DataSourceStatus(
            name=config.name,
            source_type=config.source_type,
            connected=connected,
            last_sync=None,
            error=None if connected else "Connection failed",
        )

    async def sync_source(self, name: str) -> DataSourceStatus:
        """Sync data from a source into the RAG pipeline."""
        source = self._sources.get(name)
        if not source:
            return DataSourceStatus(
                name=name,
                source_type=SourceType.API,
                connected=False,
                error="Source not found",
            )

        try:
            # Fetch data from source
            raw_data = await source.fetch()

            # Transform into chunks
            chunks = await source.transform(raw_data, doc_id=f"source_{name}")

            if chunks:
                # Embed and store
                texts = [c.text for c in chunks]
                embeddings = rag_service.embed_texts(texts)
                from vectorstore.faiss_store import faiss_store
                faiss_store.add_chunks(chunks, embeddings)

            metadata = source.get_metadata()
            return DataSourceStatus(
                name=name,
                source_type=metadata.get("type", "api"),
                connected=True,
                last_sync=datetime.utcnow(),
                document_count=len(chunks),
            )

        except Exception as e:
            logger.error(f"Sync failed for source '{name}': {e}")
            return DataSourceStatus(
                name=name,
                source_type=SourceType.API,
                connected=True,
                error=str(e),
            )


# Singleton
source_manager = SourceManager()
