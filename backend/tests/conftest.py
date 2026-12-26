import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import create_app
from app.services.embeddings import Embedder
from app.services.rag_pipeline import RagPipeline
from app.services.retriever import Retriever
from app.services.vector_store import VectorStore
from scripts.ingest_documents import ingest


@pytest.fixture(scope="session")
def settings(tmp_path_factory):
    config = get_settings()
    config.vector_dir = tmp_path_factory.mktemp("vectors")     # never touches your real index
    config.gemini_api_key = ""
    return config


@pytest.fixture(scope="session")
def embedder(settings):
    return Embedder(settings.model_dir)


@pytest.fixture(scope="session")
def index_summary(settings, embedder):
    return ingest(settings, embedder)


@pytest.fixture(scope="session")
def retriever(settings, embedder, index_summary):
    return Retriever(VectorStore(settings.vector_dir), embedder, settings.top_k, settings.min_similarity)


@pytest.fixture
def pipeline(retriever):
    return RagPipeline(retriever)


@pytest.fixture
def client(settings, pipeline):
    from app.routes import chat
    chat._recent.clear()
    with TestClient(create_app(settings, pipeline)) as test_client:
        yield test_client
