import json
import logging
from pathlib import Path

import chromadb
from chromadb.config import Settings

logger = logging.getLogger(__name__)


class VectorStore:
    def __init__(self, persist_dir: str | None = None):
        self.persist_dir = persist_dir or str(Path(__file__).resolve().parents[2] / "data" / "chroma")
        Path(self.persist_dir).mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=self.persist_dir, settings=Settings(anonymized_telemetry=False))
        self.collection = self.client.get_or_create_collection(name="neurosearch")

    def clear(self):
        """Wipe all previously indexed content so a new crawl starts fresh."""
        try:
            self.client.delete_collection(name="neurosearch")
        except Exception:
            pass
        self.collection = self.client.get_or_create_collection(name="neurosearch")

    def add_documents(self, documents: list[dict]):
        if not documents:
            return
        ids = [doc["id"] for doc in documents]
        texts = [doc["text"] for doc in documents]
        metadatas = [doc.get("metadata", {}) for doc in documents]
        embeddings = [doc["embedding"] for doc in documents]
        self.collection.add(ids=ids, documents=texts, embeddings=embeddings, metadatas=metadatas)

    def search(self, query_embedding: list[float], top_k: int = 4):
        return self.collection.query(query_embeddings=[query_embedding], n_results=top_k)
