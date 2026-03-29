from fastapi import APIRouter, HTTPException

from models.schemas import DataSourceConfig, DataSourceStatus

router = APIRouter(prefix="/api/sources", tags=["sources"])

# Registered data sources
registered_sources: dict[str, DataSourceStatus] = {}


@router.get("", response_model=list[DataSourceStatus])
async def list_sources():
    """List all configured data sources."""
    return list(registered_sources.values())


@router.post("", response_model=DataSourceStatus)
async def add_source(config: DataSourceConfig):
    """Add a new data source connection."""
    from services.source_manager import source_manager

    status = await source_manager.add_source(config)
    registered_sources[config.name] = status
    return status


@router.delete("/{name}")
async def remove_source(name: str):
    """Remove a data source connection."""
    if name not in registered_sources:
        raise HTTPException(status_code=404, detail="Source not found")
    del registered_sources[name]
    return {"message": f"Source '{name}' removed"}


@router.post("/{name}/sync")
async def sync_source(name: str):
    """Trigger a sync for a specific data source."""
    if name not in registered_sources:
        raise HTTPException(status_code=404, detail="Source not found")

    from services.source_manager import source_manager
    status = await source_manager.sync_source(name)
    registered_sources[name] = status
    return status
