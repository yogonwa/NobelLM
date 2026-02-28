# Initiative Brief: RAG Modernization
**ID:** rag-modernization
**Date:** 2026-02-27
**Status:** Active — Phase 0 complete

---

## Problem

NobelLM v1 (built ~2024) accumulated operational debt:
- **Modal cold starts** caused ~50% query failures in production
- **Dual retrieval backends** (FAISS dev + Qdrant prod) doubled complexity and testing surface
- **GPT-3.5-turbo** synthesis was mediocre for nuanced literary queries
- **Intent classifier** (keyword-based routing) was brittle and unnecessary scaffolding

The architecture worked for an MVP but is not the stack we'd choose today.

---

## Goal

Rebuild the technology layer — not the product, not the data, not the frontend.

**What survives:** scraper, corpus data, FastAPI structure, React frontend, Qdrant as backend, test patterns, PM discipline.

**What gets rebuilt:** embedding service, retrieval pipeline, synthesis LLM, query routing.

---

## Success Metrics

| Metric | Target |
|--------|--------|
| Query success rate | > 98% (no Modal cold starts) |
| First query latency (warm) | < 5 seconds |
| First query latency (cold Fly.io) | < 10 seconds |
| Retrieval quality (manual eval) | 8/10 queries return relevant chunks |
| Thematic synthesis quality | Subjectively better than v1 |
| Monthly infra cost | < $20 |

---

## Stack Decisions

| Layer | Old | New |
|-------|-----|-----|
| Embedding | BGE-Large 1024D via Modal | OpenAI `text-embedding-3-large` (3072D) |
| Retrieval | FAISS (dev) + Qdrant (prod) | Qdrant only — hybrid: dense + BM25 sparse + RRF |
| Chunk quality | Raw chunks | Contextual enrichment via Claude Haiku pre-index |
| Reranking | None | Cohere Rerank v3 (free tier: 100 calls/month) |
| Query routing | Keyword intent classifier | RLM-inspired: Claude reads Laureate Index per query |
| Synthesis LLM | GPT-3.5-turbo | Claude Sonnet 4.6 |

---

## Phases

### Phase 0: Archive + Plan ✅ COMPLETE
- Closed perf-stabilization, opened rag-modernization
- archive/v1-perf-stabilization branch created
- Brief and ADR-001 written

### Phase 1: New Indexing Pipeline
**Goal:** Rebuild corpus index with modern stack.

Key work:
1. `scripts/contextual_enrichment.py` — run chunks through Claude Haiku, prepend context
2. `scripts/build_qdrant_hybrid_index.py` — embed with OpenAI, store dense + sparse in Qdrant
3. `rag/openai_embedding_service.py` — replaces `rag/modal_embedding_service.py`
4. Delete old Qdrant collection, create `nobellm_openai_v2`
5. Tests for new embedding service

Deletes: `rag/modal_embedding_service.py`, `rag/dual_process_retriever.py`, FAISS retriever

### Phase 2: New Query Pipeline
**Goal:** Hybrid retrieval + reranking + RLM navigation + Claude synthesis.

Key work:
1. `rag/query_engine_v2.py` — hybrid Qdrant + Cohere rerank + Claude Sonnet synthesis
2. `rag/reranker.py` — Cohere Rerank v3 wrapper
3. `rag/laureate_navigator.py` — Claude reads Laureate Index, selects relevant authors
4. `scripts/build_laureate_index.py` — 150-token summaries per laureate
5. Update `backend/app/routes.py` — point to new engine
6. Delete intent classifier, query router, thematic retriever, prompt builder
7. **Document quality baseline:** 20 representative queries, scored before/after RLM layer

Deletes: `rag/intent_classifier.py`, `rag/query_router.py`, `rag/thematic_retriever.py`, `rag/prompt_builder.py`

### Phase 3: Deploy + Baseline Validation
**Goal:** Get modern RAG live, measure real production quality.

Key work:
1. Review frontend warmup (still valid for Fly.io cold starts)
2. Update API response format if needed
3. Deploy backend + frontend to Fly.io
4. Run 20-query validation, document results

### Phase 4: RLM Navigation Showcase (Future Initiative)
**Goal:** Standalone initiative after Phase 3 is live and measured.
- Blog post: "We built modern RAG, then added LLM navigation. Here's what changed."
- Don't start until Phase 3 is live and baseline is documented.

---

## Cost Model

### One-time (indexing)
| Step | Volume | Cost |
|------|--------|------|
| Contextual enrichment (Claude Haiku) | ~880K tokens | ~$0.22 |
| Re-embedding (OpenAI text-embedding-3-large) | ~880K tokens | ~$0.11 |
| **Total one-time** | | **< $0.50** |

### Per query
| Step | Cost |
|------|------|
| Query embedding (OpenAI) | ~$0.0001 |
| Laureate Index navigation (Claude Sonnet) | ~$0.06 |
| Qdrant retrieval | Free |
| Reranking (Cohere free tier) | $0 (up to 100/month) |
| Claude Sonnet synthesis | ~$0.005–$0.01 |
| **Total per query** | **~$0.07** |

### Monthly
- Fly.io: ~$10–15
- OpenAI embeddings: ~$1
- Cohere reranking: $0
- **Total: ~$12–16/month** (within $20 target)

---

## Open Questions (Resolve Before Phase 1)

1. **Reranker:** Cohere Rerank v3 API vs. local `cross-encoder/ms-marco-MiniLM-L-6-v2`?
   - Plan leans Cohere (trivial to start, free tier covers volume)

2. **Enrichment LLM:** Claude Haiku vs. Claude Sonnet for contextual prefixes?
   - Plan leans Haiku ($0.22 one-time; quality adequate for 50–100 token context)

3. **Embedding dimensions:** `text-embedding-3-large` (3072D) vs. `text-embedding-3-small` (1536D)?
   - Plan leans large (literary prose density; one-time cost difference is trivial at $0.07)

---

## Learning Objectives

1. Contextual retrieval — Anthropic's pattern for self-describing chunks
2. Hybrid search — dense + sparse vectors; why BM25 still matters
3. Reranking — two-stage retrieval; cross-encoder vs. bi-encoder
4. Claude API — Anthropic SDK, structured prompting for synthesis
5. RLM-inspired navigation — LLM as router, not keyword classifier
6. PM discipline — briefs and ADRs before coding; success metrics upfront
7. Architecture decisions — when to simplify vs. rebuild

---

## Files Not Touched

- `scraper/` — untouched
- `data/nobel_literature.json` — untouched
- `data/chunks_literature_labeled_bge-large.jsonl` — source for re-embedding
- `frontend/src/components/` — mostly untouched
- `backend/app/config.py`, `deps.py`, `main.py` — light updates only
