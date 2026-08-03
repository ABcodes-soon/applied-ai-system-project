"""Embedding and retrieval layer for the knowledge base.

Uses Ollama's local embedding model (``nomic-embed-text``) to turn text into
vectors, then retrieves the most relevant chunks for a query using cosine
similarity. The vector index is built lazily on first use and cached in memory
so repeated questions are fast.
"""
from __future__ import annotations

import numpy as np
import requests

from .config import EMBEDDING_MODEL, OLLAMA_URL, REQUEST_TIMEOUT_SECONDS, TOP_K
from .knowledge_base import Chunk, KnowledgeBase


class RetrievalError(RuntimeError):
    """Raised when the embedding model cannot be reached."""


class Retriever:
    """Encodes knowledge chunks and finds the best matches for a query."""

    def __init__(self, knowledge_base: KnowledgeBase, top_k: int = TOP_K) -> None:
        self.kb = knowledge_base
        self.top_k = top_k
        self._matrix: np.ndarray | None = None

    # ── embedding API ────────────────────────────────────────────────────────
    def embed_text(self, text: str) -> list[float]:
        """Return the embedding vector for ``text`` via Ollama."""
        try:
            resp = requests.post(
                f"{OLLAMA_URL}/api/embeddings",
                json={"model": EMBEDDING_MODEL, "prompt": text},
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
            resp.raise_for_status()
            return resp.json()["embedding"]
        except requests.RequestException as exc:
            raise RetrievalError(
                f"Could not reach the embedding model at {OLLAMA_URL}. "
                "Is Ollama running (ollama serve)?"
            ) from exc

    # ── index ────────────────────────────────────────────────────────────────
    def _ensure_index(self) -> None:
        if self._matrix is None:
            if not self.kb.chunks:
                self._matrix = np.zeros((0, 0), dtype=np.float32)
                return
            vectors = [self.embed_text(chunk.text) for chunk in self.kb.chunks]
            self._matrix = np.array(vectors, dtype=np.float32)

    # ── retrieval ────────────────────────────────────────────────────────────
    def retrieve(self, query: str, top_k: int | None = None) -> list[tuple[Chunk, float]]:
        """Return the ``top_k`` most relevant ``(chunk, score)`` pairs."""
        k = top_k or self.top_k
        if not self.kb.chunks:
            return []
        self._ensure_index()

        query_vec = np.array(self.embed_text(query), dtype=np.float32)
        query_norm = float(np.linalg.norm(query_vec)) + 1e-9
        norms = np.linalg.norm(self._matrix, axis=1) + 1e-9
        scores = (self._matrix @ query_vec) / (norms * query_norm)

        top_idx = np.argsort(scores)[::-1][:k]
        return [(self.kb.chunks[int(i)], float(scores[int(i)])) for i in top_idx]
