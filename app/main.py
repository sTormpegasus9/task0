import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import init_db
from app.services.rag_service import init_rag_pipeline
from app.routers import submit, summary, ask

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting up GreenPack EPR Service...")
    # Initialize SQLite schema
    await init_db()
    # Initialize RAG Pipeline (SentenceTransformers + ChromaDB)
    init_rag_pipeline()
    yield
    logger.info("Shutting down GreenPack EPR Service...")

app = FastAPI(
    title="GreenPack EPR Service",
    description="Extended Producer Responsibility (EPR) reporting backend",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(submit.router)
app.include_router(summary.router)
app.include_router(ask.router)

# Mount frontend UI
import os
from fastapi.staticfiles import StaticFiles
if os.path.exists("static"):
    app.mount("/ui", StaticFiles(directory="static", html=True), name="static")

@app.get("/", tags=["Root"])
async def root():
    """Root endpoint — returns API info and available endpoints."""
    return {
        "service": "GreenPack EPR Service",
        "version": "1.0.0",
        "description": "Extended Producer Responsibility (EPR) reporting backend for GreenPack Industries",
        "endpoints": {
            "submit_declaration": "POST /submit/",
            "get_summary": "GET /summary/{producer_id}/{month}",
            "ask_question": "POST /ask/",
            "health_check": "GET /health",
            "api_docs": "GET /docs"
        }
    }


@app.get("/health", tags=["Health"])
async def health_check():
    return {"status": "healthy"}

