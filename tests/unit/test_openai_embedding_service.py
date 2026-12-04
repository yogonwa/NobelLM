"""
Unit tests for rag/openai_embedding_service.py

All OpenAI API calls are mocked — no network required.
"""

import os
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

# We need OPENAI_API_KEY set before importing the module
os.environ.setdefault("OPENAI_API_KEY", "test-key-for-unit-tests")


def _make_embedding_response(vectors: list[list[float]]) -> MagicMock:
    """Build a mock openai.Embedding response with the given vectors."""
    response = MagicMock()
    response.data = []
    for i, vec in enumerate(vectors):
        item = MagicMock()
        item.embedding = vec
        item.index = i
        response.data.append(item)
    return response


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def reset_singleton():
    """Reset the module-level singleton before each test."""
    import rag.openai_embedding_service as svc
    svc._embedding_service = None
    yield
    svc._embedding_service = None


# ---------------------------------------------------------------------------
# Initialization
# ---------------------------------------------------------------------------

class TestInit:
    def test_raises_without_api_key(self):
        import rag.openai_embedding_service as svc
        with patch.dict(os.environ, {}, clear=True):
            # Remove the key we set at module level
            env = {k: v for k, v in os.environ.items() if k != "OPENAI_API_KEY"}
            with patch.dict(os.environ, env, clear=True):
                with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
                    svc.OpenAIEmbeddingService()

    def test_initializes_with_key(self):
        from rag.openai_embedding_service import OpenAIEmbeddingService
        with patch("rag.openai_embedding_service.OpenAI"):
            service = OpenAIEmbeddingService()
            assert service is not None


# ---------------------------------------------------------------------------
# embed_query
# ---------------------------------------------------------------------------

class TestEmbedQuery:
    def _make_service(self, mock_client):
        from rag.openai_embedding_service import OpenAIEmbeddingService
        with patch("rag.openai_embedding_service.OpenAI", return_value=mock_client):
            return OpenAIEmbeddingService()

    def test_returns_float32_array(self):
        vec = [0.1] * 3072
        mock_client = MagicMock()
        mock_client.embeddings.create.return_value = _make_embedding_response([vec])

        service = self._make_service(mock_client)
        result = service.embed_query("test query")

        assert isinstance(result, np.ndarray)
        assert result.dtype == np.float32

    def test_returns_correct_shape(self):
        vec = [0.1] * 3072
        mock_client = MagicMock()
        mock_client.embeddings.create.return_value = _make_embedding_response([vec])

        service = self._make_service(mock_client)
        result = service.embed_query("test query")

        assert result.shape == (3072,)

    def test_result_is_normalized(self):
        # Create a non-normalized vector — service should L2-normalize it
        raw = np.ones(3072, dtype=np.float32)
        mock_client = MagicMock()
        mock_client.embeddings.create.return_value = _make_embedding_response([raw.tolist()])

        service = self._make_service(mock_client)
        result = service.embed_query("test query")

        norm = float(np.linalg.norm(result))
        assert abs(norm - 1.0) < 1e-5

    def test_raises_on_empty_text(self):
        mock_client = MagicMock()
        service = self._make_service(mock_client)

        with pytest.raises(ValueError, match="non-empty"):
            service.embed_query("")

    def test_raises_on_whitespace_text(self):
        mock_client = MagicMock()
        service = self._make_service(mock_client)

        with pytest.raises(ValueError, match="non-empty"):
            service.embed_query("   ")

    def test_calls_correct_model(self):
        vec = [0.1] * 3072
        mock_client = MagicMock()
        mock_client.embeddings.create.return_value = _make_embedding_response([vec])

        service = self._make_service(mock_client)
        service.embed_query("test query")

        call_kwargs = mock_client.embeddings.create.call_args
        assert call_kwargs.kwargs["model"] == "text-embedding-3-large"


# ---------------------------------------------------------------------------
# embed_batch
# ---------------------------------------------------------------------------

class TestEmbedBatch:
    def _make_service(self, mock_client):
        from rag.openai_embedding_service import OpenAIEmbeddingService
        with patch("rag.openai_embedding_service.OpenAI", return_value=mock_client):
            return OpenAIEmbeddingService()

    def test_empty_list_returns_empty(self):
        mock_client = MagicMock()
        service = self._make_service(mock_client)
        result = service.embed_batch([])
        assert result == []
        mock_client.embeddings.create.assert_not_called()

    def test_returns_list_of_arrays(self):
        n = 3
        vecs = [[0.1] * 3072 for _ in range(n)]
        mock_client = MagicMock()
        mock_client.embeddings.create.return_value = _make_embedding_response(vecs)

        service = self._make_service(mock_client)
        result = service.embed_batch(["text a", "text b", "text c"])

        assert len(result) == n
        assert all(isinstance(r, np.ndarray) for r in result)
        assert all(r.shape == (3072,) for r in result)

    def test_all_results_normalized(self):
        n = 4
        vecs = [np.random.rand(3072).tolist() for _ in range(n)]
        mock_client = MagicMock()
        mock_client.embeddings.create.return_value = _make_embedding_response(vecs)

        service = self._make_service(mock_client)
        results = service.embed_batch(["t"] * n)

        for r in results:
            norm = float(np.linalg.norm(r))
            assert abs(norm - 1.0) < 1e-5

    def test_batches_large_inputs(self):
        """More than _BATCH_SIZE texts should trigger multiple API calls."""
        from rag.openai_embedding_service import _BATCH_SIZE

        n = _BATCH_SIZE + 10
        vecs_per_call_a = [[0.1] * 3072 for _ in range(_BATCH_SIZE)]
        vecs_per_call_b = [[0.1] * 3072 for _ in range(10)]

        mock_client = MagicMock()
        mock_client.embeddings.create.side_effect = [
            _make_embedding_response(vecs_per_call_a),
            _make_embedding_response(vecs_per_call_b),
        ]

        service = self._make_service(mock_client)
        result = service.embed_batch(["x"] * n)

        assert len(result) == n
        assert mock_client.embeddings.create.call_count == 2


# ---------------------------------------------------------------------------
# Singleton
# ---------------------------------------------------------------------------

class TestSingleton:
    def test_get_embedding_service_returns_same_instance(self):
        from rag.openai_embedding_service import get_embedding_service
        with patch("rag.openai_embedding_service.OpenAI"):
            s1 = get_embedding_service()
            s2 = get_embedding_service()
            assert s1 is s2

    def test_singleton_reset_by_fixture(self):
        import rag.openai_embedding_service as svc
        assert svc._embedding_service is None
