# PM-OS State — nobellm

**Active initiative:** rag-modernization
**Last session:** 2026-02-27 — closed perf-stabilization, opened rag-modernization, wrote brief + ADR
**Status:** Phase 0 complete — ready to start Phase 1 (indexing pipeline)
**Next action:** Resolve open questions (see brief), then start Phase 1: contextual enrichment + new index build

**Open questions before Phase 1:**
- Reranker: Cohere Rerank v3 (API, free tier) vs. local cross-encoder `ms-marco-MiniLM-L-6-v2`?
- Contextual enrichment LLM: Claude Haiku (~$0.22 one-time) vs. Claude Sonnet (~$1 one-time)?
- Embedding model: `text-embedding-3-large` (3072D, ~$0.18) vs. `text-embedding-3-small` (1536D, ~$0.02)?

**What's done:**
- perf-stabilization: merged to main, all 9 frontend tests passing
- archive/v1-perf-stabilization branch created from main
- PM artifacts for rag-modernization: brief.md + ADR-001 written
- No code changes yet — Phase 0 is PM artifacts only

**Previous initiative (closed):**
- perf-stabilization: merged, tests pass, deploy blocked on Fly.io 401 auth issue
- Deploy blocker not resolved — will attempt fresh deploy after Phase 1-2 with new stack
