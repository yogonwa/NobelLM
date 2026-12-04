"""
build_qdrant_hybrid_index.py

One-time script: builds the new Qdrant collection nobellm_openai_v2 with:
  - Dense vectors  : OpenAI text-embedding-3-large (3072D, cosine)
  - Sparse vectors : BM25 via rank-bm25 (for hybrid retrieval in Phase 2)

Pipeline
--------
1. Load enriched chunks from data/chunks_enriched.jsonl
2. Fit a BM25 vocabulary over all chunk texts
3. Create Qdrant collection nobellm_openai_v2
4. For each chunk (batched):
   a. Get dense embedding from OpenAI
   b. Compute BM25 sparse vector from fitted model
   c. Upload PointStruct to Qdrant with both vectors + full payload
5. Verify upload count
6. Optionally delete old collection nobellm_bge_large (asks for confirmation)

Usage
-----
    export OPENAI_API_KEY=sk-...
    export QDRANT_URL=https://...
    export QDRANT_API_KEY=...

    python scripts/build_qdrant_hybrid_index.py

    # Skip old collection deletion prompt
    python scripts/build_qdrant_hybrid_index.py --keep-old

    # Dry run: embed first 5 chunks, do not touch Qdrant
    python scripts/build_qdrant_hybrid_index.py --dry-run

Notes
-----
- BM25 sparse vectors use a fixed vocabulary built from all enriched texts.
  The vocabulary is saved to data/bm25_vocab.json so it can be reused at query time.
- Re-running from scratch will recreate the collection (drops existing data).
- The script is NOT resume-safe for partial uploads — restart from the beginning
  if interrupted.
"""

import argparse
import json
import logging
import os
import sys
import time
from pathlib import Path

import numpy as np
from rank_bm25 import BM25Okapi
from tqdm import tqdm
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    PointStruct,
    SparseVector,
    SparseVectorParams,
    VectorParams,
    VectorsConfig,
)

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).parent.parent
SOURCE_PATH = PROJECT_ROOT / "data" / "chunks_enriched.jsonl"
VOCAB_PATH = PROJECT_ROOT / "data" / "bm25_vocab.json"

NEW_COLLECTION = "nobellm_openai_v2"
OLD_COLLECTION = "nobellm_bge_large"
DENSE_DIM = 3072
OPENAI_MODEL = "text-embedding-3-large"

# Batch sizes
EMBED_BATCH = 50    # OpenAI embeddings per API call
UPLOAD_BATCH = 100  # Qdrant points per upsert call

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# BM25 helpers
# ---------------------------------------------------------------------------

def tokenize(text: str) -> list[str]:
    """Simple whitespace + lowercase tokenizer (matches query-time tokenization)."""
    return text.lower().split()


def fit_bm25(chunks: list[dict]) -> tuple[BM25Okapi, dict[str, int]]:
    """
    Fit a BM25 model on all enriched_text fields.
    Returns (bm25_model, vocab_map) where vocab_map is term → integer index.
    """
    corpus = [tokenize(c.get("enriched_text") or c.get("text", "")) for c in chunks]
    bm25 = BM25Okapi(corpus)

    # Build vocabulary: all unique terms → stable integer index
    vocab: dict[str, int] = {}
    for doc in corpus:
        for term in doc:
            if term not in vocab:
                vocab[term] = len(vocab)

    logger.info("BM25 vocabulary size: %d terms", len(vocab))
    return bm25, vocab


def get_sparse_vector(doc_tokens: list[str], bm25: BM25Okapi, vocab: dict[str, int]) -> SparseVector:
    """
    Compute a BM25 sparse vector for a single document.
    Returns Qdrant SparseVector (indices, values) — only non-zero terms.
    """
    # BM25Okapi.get_scores expects a query; to get document term weights we use
    # IDF-weighted TF directly. We'll use a workaround: score the doc against
    # itself by treating its unique tokens as the "query".
    unique_tokens = list(set(doc_tokens))
    if not unique_tokens:
        return SparseVector(indices=[], values=[])

    scores = bm25.get_scores(unique_tokens)  # shape: (num_docs,) — not what we want here

    # Instead, compute TF × IDF per term for this document
    tf: dict[str, float] = {}
    for token in doc_tokens:
        tf[token] = tf.get(token, 0) + 1
    total = len(doc_tokens)

    indices = []
    values = []
    for token, count in tf.items():
        if token in vocab:
            tf_score = count / total  # normalized TF
            # Use BM25's IDF (private attr, but reliable across rank-bm25 versions)
            idf = bm25.idf.get(token, 0.0)
            weight = tf_score * idf
            if weight > 0:
                indices.append(vocab[token])
                values.append(float(weight))

    return SparseVector(indices=indices, values=values)


# ---------------------------------------------------------------------------
# OpenAI helpers
# ---------------------------------------------------------------------------

def embed_batch_openai(client, texts: list[str]) -> list[np.ndarray]:
    """Embed a list of texts using OpenAI and return normalized numpy arrays."""
    response = client.embeddings.create(model=OPENAI_MODEL, input=texts)
    result = []
    for item in response.data:
        v = np.array(item.embedding, dtype=np.float32)
        norm = np.linalg.norm(v)
        result.append(v / norm if norm > 0 else v)
    return result


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(dry_run: bool = False, keep_old: bool = False) -> None:
    # --- Validate environment ---
    openai_key = os.getenv("OPENAI_API_KEY")
    qdrant_url = os.getenv("QDRANT_URL")
    qdrant_key = os.getenv("QDRANT_API_KEY")

    if not openai_key:
        logger.error("OPENAI_API_KEY is not set")
        sys.exit(1)
    if not dry_run and not qdrant_url:
        logger.error("QDRANT_URL is not set")
        sys.exit(1)

    # --- Load enriched chunks ---
    if not SOURCE_PATH.exists():
        logger.error("Enriched chunks file not found: %s", SOURCE_PATH)
        logger.error("Run scripts/contextual_enrichment.py first.")
        sys.exit(1)

    chunks: list[dict] = []
    with open(SOURCE_PATH, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                chunks.append(json.loads(line))
    logger.info("Loaded %d enriched chunks", len(chunks))

    # --- Fit BM25 ---
    logger.info("Fitting BM25 vocabulary...")
    bm25, vocab = fit_bm25(chunks)

    # Save vocabulary for query-time use
    with open(VOCAB_PATH, "w", encoding="utf-8") as f:
        json.dump(vocab, f, ensure_ascii=False)
    logger.info("BM25 vocabulary saved to %s", VOCAB_PATH)

    if dry_run:
        logger.info("Dry run — embedding first 5 chunks only, no Qdrant writes")
        from openai import OpenAI
        client = OpenAI(api_key=openai_key)
        sample = chunks[:5]
        texts = [c.get("enriched_text") or c.get("text", "") for c in sample]
        embeddings = embed_batch_openai(client, texts)
        for i, (chunk, emb) in enumerate(zip(sample, embeddings)):
            print(f"\n[{i}] {chunk.get('chunk_id')} | dense shape: {emb.shape}")
            tokens = tokenize(texts[i])
            sv = get_sparse_vector(tokens, bm25, vocab)
            print(f"     sparse nnz: {len(sv.indices)}")
        return

    # --- Set up clients ---
    from openai import OpenAI
    openai_client = OpenAI(api_key=openai_key)
    qdrant_client = QdrantClient(url=qdrant_url, api_key=qdrant_key)

    # --- Create collection ---
    existing = [c.name for c in qdrant_client.get_collections().collections]
    if NEW_COLLECTION in existing:
        logger.warning("Collection %s already exists — recreating it", NEW_COLLECTION)
        qdrant_client.delete_collection(NEW_COLLECTION)

    qdrant_client.create_collection(
        collection_name=NEW_COLLECTION,
        vectors_config=VectorsConfig(
            dense=VectorParams(size=DENSE_DIM, distance=Distance.COSINE),
        ),
        sparse_vectors_config={
            "sparse": SparseVectorParams(),
        },
    )
    logger.info("Created collection %s (dense=%dD + sparse BM25)", NEW_COLLECTION, DENSE_DIM)

    # --- Embed and upload ---
    points: list[PointStruct] = []
    failed = 0

    for batch_start in tqdm(range(0, len(chunks), EMBED_BATCH), desc="Embedding & uploading", unit="batch"):
        batch = chunks[batch_start : batch_start + EMBED_BATCH]
        texts = [c.get("enriched_text") or c.get("text", "") for c in batch]

        # Dense embeddings
        for attempt in range(3):
            try:
                embeddings = embed_batch_openai(openai_client, texts)
                break
            except Exception as e:
                if attempt < 2:
                    wait = 5 * (attempt + 1)
                    logger.warning("OpenAI error, retrying in %ds: %s", wait, e)
                    time.sleep(wait)
                else:
                    logger.error("OpenAI failed for batch at %d: %s", batch_start, e)
                    failed += len(batch)
                    embeddings = None

        if embeddings is None:
            continue

        for chunk, emb, text in zip(batch, embeddings, texts):
            tokens = tokenize(text)
            sparse_vec = get_sparse_vector(tokens, bm25, vocab)

            # Payload: all original chunk fields
            payload = {k: v for k, v in chunk.items() if k not in ("enriched_text", "context_prefix")}
            payload["enriched_text"] = chunk.get("enriched_text") or chunk.get("text", "")

            points.append(
                PointStruct(
                    id=hash(chunk["chunk_id"]) & 0x7FFFFFFF,  # stable positive int id
                    vector={
                        "dense": emb.tolist(),
                        "sparse": sparse_vec,
                    },
                    payload=payload,
                )
            )

        # Flush to Qdrant when we have enough
        if len(points) >= UPLOAD_BATCH:
            qdrant_client.upsert(collection_name=NEW_COLLECTION, points=points)
            logger.debug("Uploaded %d points", len(points))
            points = []

    # Flush remainder
    if points:
        qdrant_client.upsert(collection_name=NEW_COLLECTION, points=points)
        logger.debug("Uploaded final %d points", len(points))

    # --- Verify ---
    count = qdrant_client.count(collection_name=NEW_COLLECTION).count
    logger.info("Upload complete: %d points in %s", count, NEW_COLLECTION)
    if failed:
        logger.warning("%d chunks failed embedding and were skipped", failed)

    # --- Optionally delete old collection ---
    if not keep_old and OLD_COLLECTION in existing:
        answer = input(f"\nDelete old collection '{OLD_COLLECTION}'? [y/N] ").strip().lower()
        if answer == "y":
            qdrant_client.delete_collection(OLD_COLLECTION)
            logger.info("Deleted old collection %s", OLD_COLLECTION)
        else:
            logger.info("Kept old collection %s", OLD_COLLECTION)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build Qdrant hybrid index with OpenAI embeddings + BM25")
    parser.add_argument("--dry-run", action="store_true", help="Embed 5 chunks only, no Qdrant writes")
    parser.add_argument("--keep-old", action="store_true", help="Skip prompt to delete old collection")
    args = parser.parse_args()
    main(dry_run=args.dry_run, keep_old=args.keep_old)
