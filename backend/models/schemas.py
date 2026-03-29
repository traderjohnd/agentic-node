from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from enum import Enum


class LLMTier(str, Enum):
    LOCAL = "local"
    CLOUD = "cloud"
    AUTO = "auto"


class SourceType(str, Enum):
    LOCAL_FILE = "local_file"
    API = "api"
    CLOUD_FILE = "cloud_file"


# --- Chat ---

class ChatRequest(BaseModel):
    message: str
    llm_tier: LLMTier = LLMTier.AUTO
    conversation_id: Optional[str] = None


class SourceCitation(BaseModel):
    source_name: str
    source_type: SourceType
    chunk_text: str
    page_number: Optional[int] = None
    similarity_score: float


class PrivacyReport(BaseModel):
    tier_used: LLMTier
    pii_items_detected: int
    pii_types_found: list[str] = []
    data_sent_externally: bool
    anonymized_fields: list[str] = []


class ChatResponse(BaseModel):
    response: str
    sources: list[SourceCitation] = []
    privacy_report: Optional[PrivacyReport] = None
    conversation_id: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# --- Documents ---

class DocumentInfo(BaseModel):
    id: str
    filename: str
    source_type: SourceType
    size_bytes: int
    chunk_count: int
    indexed_at: datetime
    metadata: dict = {}


class DocumentListResponse(BaseModel):
    documents: list[DocumentInfo]
    total_chunks: int


class UploadResponse(BaseModel):
    document_id: str
    filename: str
    chunks_created: int
    message: str


# --- Data Sources ---

class DataSourceConfig(BaseModel):
    name: str
    source_type: SourceType
    config: dict = {}  # Source-specific config (API URL, credentials, etc.)


class DataSourceStatus(BaseModel):
    name: str
    source_type: SourceType
    connected: bool
    last_sync: Optional[datetime] = None
    document_count: int = 0
    error: Optional[str] = None


# --- Health ---

class ServiceStatus(BaseModel):
    name: str
    status: str  # "healthy", "degraded", "offline"
    details: Optional[str] = None


class HealthResponse(BaseModel):
    status: str  # "healthy", "degraded", "offline"
    services: list[ServiceStatus]
    data_drive_mounted: bool
    cloud_llm_available: bool
    timestamp: datetime = Field(default_factory=datetime.utcnow)
