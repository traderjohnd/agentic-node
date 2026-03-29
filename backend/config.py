from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    # Data storage
    data_path: str = "/data"

    # Ollama (local LLM)
    ollama_host: str = "http://ollama:11434"
    local_llm_model: str = "mistral"

    # Cloud LLM
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    cloud_llm_provider: str = "anthropic"
    cloud_llm_model: str = "claude-sonnet-4-20250514"

    # Embedding model
    embedding_model: str = "all-MiniLM-L6-v2"

    # RAG settings
    chunk_size: int = 512
    chunk_overlap: int = 50
    top_k: int = 5
    similarity_threshold: float = 0.3

    # Logging
    log_level: str = "info"

    @property
    def documents_path(self) -> Path:
        return Path(self.data_path) / "documents"

    @property
    def faiss_index_path(self) -> Path:
        return Path(self.data_path) / "faiss_index"

    @property
    def api_cache_path(self) -> Path:
        return Path(self.data_path) / "api_cache"

    @property
    def privacy_mappings_path(self) -> Path:
        return Path(self.data_path) / "privacy_mappings"

    def ensure_directories(self):
        """Create data directories if they don't exist."""
        for path in [
            self.documents_path,
            self.faiss_index_path,
            self.api_cache_path,
            self.privacy_mappings_path,
        ]:
            path.mkdir(parents=True, exist_ok=True)

    def is_data_drive_mounted(self) -> bool:
        """Check if the external data drive is accessible."""
        return Path(self.data_path).exists() and Path(self.data_path).is_dir()

    def is_cloud_llm_configured(self) -> bool:
        """Check if a cloud LLM API key is set."""
        if self.cloud_llm_provider == "anthropic":
            return bool(self.anthropic_api_key)
        elif self.cloud_llm_provider == "openai":
            return bool(self.openai_api_key)
        return False

    class Config:
        env_file = ".env"


settings = Settings()
