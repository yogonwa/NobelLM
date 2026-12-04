"""
OpenAI Embedding Service for NobelLM RAG Pipeline (Phase 1).

Replaces rag/modal_embedding_service.py.

Uses OpenAI text-embedding-3-large (3072D) via synchronous API calls.
Eliminates Modal cold starts entirely — OpenAI API is always warm.

Same public interface as the old service:
    from rag.openai_embedding_service import get_embedding_service

    service = get_embedding_service()
    embedding = service.embed_query("What did Toni Morrison say about justice?")
    embeddings = service.embed_batch(["text 1", "text 2"])
"""

import logging
import os
from typing import Optional

import numpy as np
from openai import OpenAI

from rag.model_config import OPENAI_MODEL_ID, get_model_config

logger = logging.getLogger(__name__)

_embedding_service: Optional["OpenAIEmbeddingService"] = None

MODEL_NAME = get_model_config(OPENAI_MODEL_ID)["model_name"]   # "text-embedding-3-large"
EMBEDDING_DIM = get_model_config(OPENAI_MODEL_ID)["embedding_dim"]  # 3072

# Batch size safe for OpenAI embeddings API (max 2048 inputs per request)
_BATCH_SIZE = 100


class OpenAIEmbeddingService:
    """
    Embedding service backed by OpenAI text-embedding-3-large.

    Single responsibility: convert text → normalized 3072-dim embedding.
    No environment branching, no Modal, no FAISS.
    """

    def __init__(self) -> None:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError(
                "OPENAI_API_KEY environment variable is not set. "
                "Set it before using OpenAIEmbeddingService."
            )
        self._client = OpenAI(api_key=api_key)
        logger.info(
            "OpenAIEmbeddingService initialized",
            extra={"model": MODEL_NAME, "dim": EMBEDDING_DIM},
        )

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def embed_query(self, text: str) -> np.ndarray:
        """
        Embed a single text string.

        Returns:
            float32 numpy array, shape (3072,), L2-normalized.
        """
        if not text or not text.strip():
            raise ValueError("text must be a non-empty string")

        response = self._client.embeddings.create(
            model=MODEL_NAME,
            input=text,
        )
        vector = np.array(response.data[0].embedding, dtype=np.float32)
        return self._normalize(vector)

    def embed_batch(self, texts: list[str]) -> list[np.ndarray]:
        """
        Embed a list of texts, dispatching in batches.

        Returns:
            List of float32 numpy arrays, each shape (3072,), L2-normalized.
        """
        if not texts:
            return []

        results: list[np.ndarray] = []
        for i in range(0, len(texts), _BATCH_SIZE):
            batch = texts[i : i + _BATCH_SIZE]
            response = self._client.embeddings.create(
                model=MODEL_NAME,
                input=batch,
            )
            # API returns items in order
            for item in response.data:
                vector = np.array(item.embedding, dtype=np.float32)
                results.append(self._normalize(vector))
            logger.debug(
                "Embedded batch %d/%d (%d texts)",
                i // _BATCH_SIZE + 1,
                (len(texts) - 1) // _BATCH_SIZE + 1,
                len(batch),
            )
        return results

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _normalize(vector: np.ndarray) -> np.ndarray:
        norm = np.linalg.norm(vector)
        if norm == 0:
            return vector
        return vector / norm


def get_embedding_service() -> OpenAIEmbeddingService:
    """Return the global singleton, creating it on first call."""
    global _embedding_service
    if _embedding_service is None:
        _embedding_service = OpenAIEmbeddingService()
    return _embedding_service
