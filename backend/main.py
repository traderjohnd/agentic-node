import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from routers import health, documents, chat, sources, connections

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper()),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("agentic-node")

app = FastAPI(
    title="Agentic Node",
    description="Privacy-first personal data management platform powered by RAG + LLM + AI Agents",
    version="0.1.0",
)

# CORS - allow frontend to connect
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount routers
app.include_router(health.router)
app.include_router(documents.router)
app.include_router(chat.router)
app.include_router(sources.router)
app.include_router(connections.router)


@app.on_event("startup")
async def startup():
    logger.info("Starting Agentic Node...")

    # Ensure data directories exist
    settings.ensure_directories()
    logger.info(f"Data path: {settings.data_path}")
    logger.info(f"Data drive mounted: {settings.is_data_drive_mounted()}")
    logger.info(f"Cloud LLM configured: {settings.is_cloud_llm_configured()}")

    # Initialize RAG service (loads FAISS index if it exists)
    from services.rag_service import rag_service
    await rag_service.initialize()
    logger.info("RAG service initialized")

    # Initialize SQLite structured database
    from services.structured_db import get_db
    db = get_db()
    stats = db.get_stats()
    logger.info(f"Structured DB initialized: {stats['connections']} connections, {stats['files']} files, {stats['contacts']} contacts")

    logger.info("Agentic Node is ready.")


@app.get("/")
async def root():
    return {
        "name": "Agentic Node",
        "version": "0.1.0",
        "tagline": "Your data is your power.",
        "status": "running",
    }
