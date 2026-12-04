# PM-OS State — nobellm

**Active initiative:** rag-modernization
**Last session:** 2026-02-28 — Phase 1 code complete, ready to run enrichment
**Status:** Phase 1 in-progress — code written, enrichment + index build not yet run
**Next action:** Run `scripts/contextual_enrichment.py` (needs ANTHROPIC_API_KEY), then `scripts/build_qdrant_hybrid_index.py`

**Phase 1 stack decisions (confirmed 2026-02-28):**
- Reranker: ✅ Cohere Rerank v3 (local cross-encoder is fallback if free tier exceeded)
- Contextual enrichment LLM: ✅ Claude Haiku (~$0.22 one-time)
- Embedding model: ✅ `text-embedding-3-large` (3072D, ~$0.18 one-time)
- Sparse vectors: ✅ BM25 via rank-bm25 (fastembed not compatible with Python 3.13/onnxruntime)

**Phase 1 — What's done (2026-02-28):**
- Branch: feature/rag-phase1-indexing
- `rag/model_config.py` — added `openai-3-large` config (3072D, qdrant_collection=nobellm_openai_v2)
- `rag/openai_embedding_service.py` — new service replacing modal_embedding_service.py
- `scripts/contextual_enrichment.py` — resume-safe, Claude Haiku enrichment, dry-run tested
- `scripts/build_qdrant_hybrid_index.py` — dense + BM25 sparse, creates nobellm_openai_v2
- `tests/unit/test_openai_embedding_service.py` — 14 tests, all passing
- requirements.txt updated: anthropic, rank-bm25 added
- Dependencies installed in local conda env

**Phase 1 — Still to do:**
- Run contextual enrichment (~$0.22, writes data/chunks_enriched.jsonl)
- Run index build script (~$0.18, writes nobellm_openai_v2 to Qdrant)
- Then Phase 2: query pipeline (hybrid retrieval + Cohere reranking + Claude Sonnet)

**What's done (earlier):**
- perf-stabilization: merged to main, all 9 frontend tests passing
- archive/v1-perf-stabilization branch created from main
- PM artifacts for rag-modernization: brief.md + ADR-001 written
- Corpus re-scraped (2026-02-28): +2025 laureate (Krasznahorkai), +14 recovered PDF lectures; 122 laureates total

**Previous initiative (closed):**
- perf-stabilization: merged, tests pass, deploy blocked on Fly.io 401 auth issue
- Deploy blocker not resolved — will attempt fresh deploy after Phase 1-2 with new stack
