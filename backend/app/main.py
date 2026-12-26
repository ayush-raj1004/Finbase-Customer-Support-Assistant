"""FastAPI entry point. Run from the backend folder:  uvicorn app.main:app --reload"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import Settings, get_settings
from app.routes.chat import router
from app.services.embeddings import Embedder
from app.services.llm_service import GeminiLLM
from app.services.rag_pipeline import RagPipeline
from app.services.retriever import Retriever
from app.services.vector_store import VectorStore

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("finbase")


def build_pipeline(settings: Settings) -> RagPipeline:
    from scripts.ingest_documents import ingest
    embedder = Embedder(settings.model_dir)
    ingest(settings, embedder)                       # cheap when nothing has changed
    retriever = Retriever(VectorStore(settings.vector_dir), embedder, settings.top_k, settings.min_similarity)
    llm = None
    if settings.gemini_api_key:
        llm = GeminiLLM(settings.gemini_api_key, settings.gemini_model, settings.llm_timeout_s)
    else:
        logger.warning("GEMINI_API_KEY is not set: answering with verbatim policy passages")
    return RagPipeline(retriever, llm)


def create_app(settings: Settings | None = None, pipeline: RagPipeline | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.pipeline = pipeline
        if pipeline is None:
            try:
                app.state.pipeline = build_pipeline(settings)
            except Exception:
                logger.exception("Startup failed; /health will report 'degraded'")
        yield

    app = FastAPI(title="FinBase Customer Support Assistant", version="1.0.0", lifespan=lifespan)
    app.state.settings = settings
    app.add_middleware(CORSMiddleware, allow_origins=settings.allowed_origins,
                       allow_methods=["GET", "POST", "DELETE"], allow_headers=["Content-Type"])
    app.include_router(router)
    if settings.frontend_dist.is_dir():              # one server, one public URL
        app.mount("/", StaticFiles(directory=settings.frontend_dist, html=True), name="frontend")
    return app


app = create_app()
