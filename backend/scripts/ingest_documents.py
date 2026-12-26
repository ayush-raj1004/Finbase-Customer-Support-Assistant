"""Build (or refresh) the vector index from the PDFs in backend/data.

Run from the backend folder:  python -m scripts.ingest_documents
"""
import hashlib
import json
import logging

from app.config import BACKEND_DIR, Settings, get_settings
from app.services.chunking import Chunk, chunk_document
from app.services.document_loader import list_pdfs, load_pdf
from app.services.embeddings import MODEL_NAME, Embedder
from app.services.vector_store import VectorStore

logger = logging.getLogger("ingest")


def build_chunks(settings: Settings) -> list[Chunk]:
    chunks: list[Chunk] = []
    for path in list_pdfs(settings.data_dir):
        found = chunk_document(path.name, load_pdf(path), settings.max_chunk_chars)
        if not found:
            raise ValueError(f"{path.name} produced no chunks; check the file")
        logger.info("%s: %d chunks", path.name, len(found))
        chunks.extend(found)
    return chunks


def fingerprint(settings: Settings) -> str:
    """Changes whenever a PDF, the chunking code or the model changes."""
    digest = hashlib.sha256(f"{MODEL_NAME}|{settings.max_chunk_chars}".encode())
    services = BACKEND_DIR / "app" / "services"
    code = [services / name for name in ("document_loader.py", "preprocessing.py", "chunking.py")]
    for path in [*list_pdfs(settings.data_dir), *code]:
        digest.update(path.name.encode() + path.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()


def ingest(settings: Settings, embedder: Embedder | None = None) -> dict:
    store = VectorStore(settings.vector_dir)
    manifest = settings.vector_dir / "manifest.json"
    current = fingerprint(settings)
    if manifest.exists() and store.count():
        saved = json.loads(manifest.read_text())
        if saved["fingerprint"] == current and saved["chunks"] == store.count():
            logger.info("Index is up to date (%d chunks)", store.count())
            return {"total": store.count(), "added": 0, "removed": 0}

    chunks = build_chunks(settings)
    existing = store.ids()
    new = [c for c in chunks if c.chunk_id not in existing]    # embed only what changed
    if new:
        embedder = embedder or Embedder(settings.model_dir)
        store.upsert(new, embedder.embed([c.text for c in new]))
    stale = existing - {c.chunk_id for c in chunks}
    store.delete(stale)
    manifest.write_text(json.dumps({"fingerprint": current, "chunks": store.count(),
                                    "embedding_model": MODEL_NAME}, indent=2))
    summary = {"total": store.count(), "added": len(new), "removed": len(stale)}
    logger.info("Index ready: %s", summary)
    return summary


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    ingest(get_settings())
