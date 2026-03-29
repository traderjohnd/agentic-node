from fastapi import APIRouter
import httpx
from config import settings
from models.schemas import HealthResponse, ServiceStatus

router = APIRouter(prefix="/api/health", tags=["health"])


@router.get("", response_model=HealthResponse)
async def health_check():
    """Check the status of all Agentic Node services."""
    services = []
    overall_status = "healthy"

    # Check Ollama (local LLM)
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{settings.ollama_host}/api/tags")
            if resp.status_code == 200:
                models = resp.json().get("models", [])
                model_names = [m["name"] for m in models]
                has_model = any(
                    settings.local_llm_model in name for name in model_names
                )
                if has_model:
                    services.append(ServiceStatus(
                        name="ollama",
                        status="healthy",
                        details=f"Model '{settings.local_llm_model}' available"
                    ))
                else:
                    services.append(ServiceStatus(
                        name="ollama",
                        status="degraded",
                        details=(
                            f"Ollama running but '{settings.local_llm_model}' "
                            f"not found. Available: {model_names}"
                        )
                    ))
                    overall_status = "degraded"
            else:
                services.append(ServiceStatus(
                    name="ollama",
                    status="offline",
                    details=f"Ollama returned status {resp.status_code}"
                ))
                overall_status = "degraded"
    except Exception as e:
        services.append(ServiceStatus(
            name="ollama",
            status="offline",
            details=str(e)
        ))
        overall_status = "degraded"

    # Check data drive
    drive_mounted = settings.is_data_drive_mounted()
    if drive_mounted:
        services.append(ServiceStatus(
            name="data_drive",
            status="healthy",
            details=f"Mounted at {settings.data_path}"
        ))
    else:
        services.append(ServiceStatus(
            name="data_drive",
            status="offline",
            details="External data drive not detected"
        ))
        overall_status = "offline"

    # Check FAISS index
    index_path = settings.faiss_index_path / "index.faiss"
    if index_path.exists():
        services.append(ServiceStatus(
            name="faiss_index",
            status="healthy",
            details="Index loaded"
        ))
    else:
        services.append(ServiceStatus(
            name="faiss_index",
            status="degraded",
            details="No index found - upload documents to create one"
        ))

    # Check cloud LLM availability
    cloud_available = settings.is_cloud_llm_configured()
    services.append(ServiceStatus(
        name="cloud_llm",
        status="healthy" if cloud_available else "degraded",
        details=(
            f"{settings.cloud_llm_provider} configured"
            if cloud_available
            else "No API key set - local-only mode"
        )
    ))

    return HealthResponse(
        status=overall_status,
        services=services,
        data_drive_mounted=drive_mounted,
        cloud_llm_available=cloud_available,
    )
