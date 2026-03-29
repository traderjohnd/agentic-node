import logging
import json
from datetime import datetime
from pathlib import Path

import httpx

from ingestion.base import DataSource, DocumentChunk
from ingestion.chunker import chunker
from config import settings

logger = logging.getLogger("agentic-node.ingestion.api")


class APIDataSource(DataSource):
    """Connect to external APIs and ingest data into the RAG system.

    This is a demo connector using a free news API. The same pattern
    applies to any API: Gmail, calendar, finance, health, etc.
    Each new API source is just a new subclass of DataSource.
    """

    def __init__(self, name: str, api_url: str, api_key: str = "", params: dict = None):
        self.name = name
        self.api_url = api_url
        self.api_key = api_key
        self.params = params or {}
        self._connected = False

    async def connect(self) -> bool:
        """Test the API connection."""
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                headers = {}
                if self.api_key:
                    headers["Authorization"] = f"Bearer {self.api_key}"
                resp = await client.get(self.api_url, headers=headers, params=self.params)
                self._connected = resp.status_code == 200
                return self._connected
        except Exception as e:
            logger.error(f"API connection failed for '{self.name}': {e}")
            self._connected = False
            return False

    async def fetch(self, **kwargs) -> list[dict]:
        """Fetch data from the API."""
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                headers = {}
                if self.api_key:
                    headers["Authorization"] = f"Bearer {self.api_key}"

                resp = await client.get(
                    self.api_url,
                    headers=headers,
                    params={**self.params, **kwargs},
                )
                resp.raise_for_status()
                data = resp.json()

                # Cache the raw response locally
                cache_file = settings.api_cache_path / f"{self.name}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
                cache_file.write_text(json.dumps(data, indent=2))

                # Extract items - adapt based on API response structure
                items = self._extract_items(data)
                logger.info(f"Fetched {len(items)} items from API '{self.name}'")
                return items

        except Exception as e:
            logger.error(f"API fetch failed for '{self.name}': {e}")
            return []

    async def transform(self, raw_data: list[dict], doc_id: str = "", **kwargs) -> list[DocumentChunk]:
        """Transform API response items into document chunks."""
        all_chunks = []

        for i, item in enumerate(raw_data):
            text = item.get("text", "")
            if not text:
                continue

            chunks = chunker.chunk_text(
                text=text,
                doc_id=doc_id or f"api_{self.name}_{i}",
                source_name=f"api:{self.name}",
                source_type="api",
                metadata={
                    "api_source": self.name,
                    "item_index": i,
                    **{k: v for k, v in item.items() if k != "text"},
                },
            )
            all_chunks.extend(chunks)

        return all_chunks

    def get_metadata(self) -> dict:
        return {
            "type": "api",
            "name": self.name,
            "url": self.api_url,
            "connected": self._connected,
        }

    def _extract_items(self, data: dict) -> list[dict]:
        """Extract text items from API response.

        Override this in subclasses for specific API formats.
        Default: looks for common patterns in JSON responses.
        """
        items = []

        # Handle list responses
        if isinstance(data, list):
            for item in data:
                text = self._item_to_text(item)
                if text:
                    items.append({"text": text, **item})
            return items

        # Handle dict responses with common list keys
        for key in ["articles", "results", "items", "data", "entries"]:
            if key in data and isinstance(data[key], list):
                for item in data[key]:
                    text = self._item_to_text(item)
                    if text:
                        items.append({"text": text, **item})
                return items

        # Fallback: treat entire response as text
        items.append({"text": json.dumps(data, indent=2)})
        return items

    def _item_to_text(self, item: dict) -> str:
        """Convert an API response item to text for embedding."""
        parts = []
        for key in ["title", "name", "subject", "headline"]:
            if key in item:
                parts.append(str(item[key]))
        for key in ["description", "content", "body", "text", "summary"]:
            if key in item:
                parts.append(str(item[key]))
        return "\n".join(parts)
