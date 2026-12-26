"""Persistent ChromaDB collection. Re-running ingestion never creates duplicates."""
from pathlib import Path

import chromadb
import numpy as np
from chromadb.config import Settings as ChromaSettings

from app.services.chunking import Chunk

COLLECTION = "finbase_kb"


class VectorStore:
    def __init__(self, directory: Path):
        directory.mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=str(directory),
                                                settings=ChromaSettings(anonymized_telemetry=False))
        self.collection = self.client.get_or_create_collection(
            COLLECTION, configuration={"hnsw": {"space": "cosine", "ef_search": 200}},
            embedding_function=None)

    def count(self) -> int:
        return self.collection.count()

    def ids(self) -> set[str]:
        return set(self.collection.get(include=[])["ids"])

    def upsert(self, chunks: list[Chunk], vectors: np.ndarray) -> None:
        self.collection.upsert(ids=[c.chunk_id for c in chunks], documents=[c.text for c in chunks],
                               embeddings=vectors.tolist(), metadatas=[c.metadata() for c in chunks])

    def delete(self, ids: set[str]) -> None:
        if ids:
            self.collection.delete(ids=sorted(ids))

    def all(self) -> list[dict]:
        data = self.collection.get(include=["documents", "metadatas"])
        return [{"id": i, "text": d, "metadata": m}
                for i, d, m in zip(data["ids"], data["documents"], data["metadatas"])]

    def search(self, vector: np.ndarray, limit: int, category: str | None = None) -> list[tuple[str, float]]:
        """Return (chunk id, cosine similarity) pairs, best first."""
        result = self.collection.query(query_embeddings=[vector.tolist()], n_results=min(limit, self.count()),
                                       where={"category": category} if category else None, include=["distances"])
        return [(i, 1.0 - d) for i, d in zip(result["ids"][0], result["distances"][0])]
