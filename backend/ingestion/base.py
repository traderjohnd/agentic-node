from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime


@dataclass
class DocumentChunk:
    """A chunk of text with metadata from any data source."""
    text: str
    doc_id: str
    chunk_index: int
    source_name: str
    source_type: str  # "local_file", "api", "cloud_file"
    metadata: dict = field(default_factory=dict)
    page_number: Optional[int] = None
    created_at: datetime = field(default_factory=datetime.utcnow)


class DataSource(ABC):
    """Abstract base class for all data sources.

    Every data source in the Agentic Node implements this interface,
    making it easy to add new sources (email, calendar, APIs, etc.)
    by simply creating a new subclass.
    """

    @abstractmethod
    async def connect(self) -> bool:
        """Establish connection to the data source. Returns True if successful."""
        pass

    @abstractmethod
    async def fetch(self, **kwargs) -> list[dict]:
        """Fetch raw data from the source. Returns list of raw data items."""
        pass

    @abstractmethod
    async def transform(self, raw_data: list[dict]) -> list[DocumentChunk]:
        """Transform raw data into DocumentChunks ready for embedding."""
        pass

    @abstractmethod
    def get_metadata(self) -> dict:
        """Return metadata about this data source."""
        pass
