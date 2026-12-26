"""All settings, read from environment variables (or backend/.env)."""
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_DIR / ".env")


def _path(name: str, default: str) -> Path:
    path = Path(os.getenv(name, default))
    return path if path.is_absolute() else BACKEND_DIR / path


@dataclass
class Settings:
    data_dir: Path = field(default_factory=lambda: _path("DATA_DIR", "data"))
    vector_dir: Path = field(default_factory=lambda: _path("VECTOR_DB_PATH", "vector_store"))
    model_dir: Path = field(default_factory=lambda: _path("EMBEDDING_MODEL_DIR", "models/all-MiniLM-L6-v2"))
    frontend_dist: Path = field(default_factory=lambda: _path("FRONTEND_DIST", "../frontend/dist"))
    gemini_api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY", "").strip())
    gemini_model: str = field(default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"))
    llm_timeout_s: float = field(default_factory=lambda: float(os.getenv("LLM_TIMEOUT_SECONDS", "30")))
    top_k: int = field(default_factory=lambda: int(os.getenv("TOP_K", "5")))
    min_similarity: float = field(default_factory=lambda: float(os.getenv("MIN_SIMILARITY", "0.32")))
    max_chunk_chars: int = field(default_factory=lambda: int(os.getenv("MAX_CHUNK_CHARS", "800")))
    allowed_origins: list[str] = field(default_factory=lambda: [
        o.strip() for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",") if o.strip()])


def get_settings() -> Settings:
    return Settings()
