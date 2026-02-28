# ADR-001: Stack Modernization for RAG Pipeline
**Date:** 2026-02-27
**Status:** Accepted
**Initiative:** rag-modernization

---

## Context

NobelLM v1 was designed in ~2024 with the practices of that era. The production system accumulated
operational debt that made it unreliable:

- **Modal cold starts**: Modal's serverless embedding service caused ~50% query failures in production.
  The service would time out during its warmup phase, and queries arriving during cold start returned
  errors instead of results.

- **Dual retrieval backends**: FAISS for local development, Qdrant for production. This doubled
  the testing surface area, required platform-specific workarounds (Mac Intel FAISS subprocess),
  and meant development tests validated a different code path than production.

- **GPT-3.5-turbo synthesis**: Adequate for factual queries but produced flat, unsatisfying responses
  for the thematic literary synthesis that is NobelLM's core value proposition.

- **Intent classifier**: A keyword-based router that categorized queries into types (factual/thematic/
  generative/metadata) and dispatched them to separate retrieval configs and prompt templates. Added
  fragility and complexity that a better LLM renders unnecessary.

The technology landscape shifted meaningfully between 2024 and 2026. This ADR documents the decisions
made in light of those shifts.

---

## Decisions

### Decision 1: Replace Modal with OpenAI Embeddings API

**Old:** BGE-Large (1024D) via Modal serverless functions
**New:** OpenAI `text-embedding-3-large` (3072D) via synchronous API call

**Rationale:**
- Eliminates cold start problem entirely — OpenAI API is always warm
- No infrastructure to manage, no warmup logic in frontend needed (for embedding; Fly.io cold starts remain)
- `text-embedding-3-large` matches or exceeds BGE-Large quality for English literary text
- Higher dimensionality (3072D vs 1024D) provides richer semantic representation for prose
- One-time re-indexing cost: ~$0.11 for the entire corpus

**Rejected alternative:** Keep Modal with pre-warming logic. Rejected because the warmup complexity
belongs in the infrastructure layer, not the application layer, and Modal's reliability has been
demonstrably poor for this workload.

---

### Decision 2: Consolidate to Qdrant-Only Retrieval with Hybrid Search

**Old:** FAISS (local dev) + Qdrant Cloud (production)
**New:** Qdrant only, in all environments (hybrid: dense + BM25 sparse + RRF)

**Rationale:**
- Dual backends meant development and production tested different code paths
- FAISS has no native sparse/BM25 support — adding hybrid search would require a separate BM25 index
- Qdrant supports both dense and sparse vectors natively, enabling hybrid search without additional services
- Hybrid search (BM25 + dense + RRF) is now standard practice — it outperforms dense-only retrieval
  on queries with proper nouns, dates, and exact quotes, which are common in NobelLM
- Eliminates Mac Intel subprocess workaround (`NOBELLM_USE_FAISS_SUBPROCESS`)

**Reciprocal Rank Fusion formula:** `score = sum(1 / (rank_i + 60))` applied across dense and sparse rankings.

**Rejected alternative:** Keep FAISS for local dev, add sparse BM25 alongside it. Rejected because
this increases complexity in both paths rather than reducing it.

---

### Decision 3: Add Contextual Chunk Enrichment (One-Time, Pre-Index)

**Old:** Raw text chunks embedded as-is
**New:** Each chunk prefixed with 50–100 tokens of Claude-generated context before embedding

**Rationale:**
- Nobel lecture prose has low information density out of context: "These were years of violence"
  doesn't embed well without knowing it's Neruda writing in 1971 about Chile
- Anthropic's measured result: contextual retrieval reduces retrieval failure rate by 49%
- One-time cost: ~$0.22 for the entire corpus (Claude Haiku × ~880K tokens)
- Never repeated unless corpus changes

**Context template:**
```
[This passage is from {author}'s {year} Nobel {speech_type}. {brief_thematic_context}]

{original_chunk_text}
```

**Rejected alternative:** Query-side context expansion (HyDE). Rejected because it adds latency
to every query and doesn't improve the embedding quality of the stored chunks.

---

### Decision 4: Add Reranking (Cohere Rerank v3)

**Old:** No reranking — top-K chunks from retrieval go directly to LLM
**New:** Retrieve top 50 via hybrid search, rerank to top 10 via Cohere Rerank v3

**Rationale:**
- Dense + sparse retrieval still returns false positives; a cross-encoder reads the full (query, chunk)
  pair and provides categorically better relevance assessment
- Measured improvement: +33–40% retrieval accuracy for ~120ms additional latency
- Cohere Rerank v3 free tier: 100 calls/month — adequate for current traffic
- Reduces LLM context window consumption (10 chunks vs. 50 chunks sent to synthesis LLM)

**Rejected alternative:** Local cross-encoder (`ms-marco-MiniLM-L-6-v2`). Not rejected — this is a
valid fallback if Cohere free tier is exceeded. The local model is slightly less accurate but free
and portable. Revisit if traffic exceeds 100 queries/month.

---

### Decision 5: Replace Intent Classifier with RLM-Inspired Laureate Navigation

**Old:** Keyword intent classifier → per-intent retrieval configs and prompt templates (4 types)
**New:** Claude reads a static Laureate Index (125 entries × ~150 tokens ≈ 19K tokens total) and
        selects which laureates to retrieve from before running hybrid RAG

**Rationale:**
- GPT-3.5 needed scaffolding to route queries correctly; Claude Sonnet doesn't
- Keyword routing is brittle: "who won in 1954" fails if "won" doesn't match the classifier's patterns
- LLM navigation handles all query types (factual, thematic, generative) via a single, natural prompt
- "What connects García Márquez and Morrison" works because Claude reads the index and selects both;
  dense retrieval alone would return chunks without knowing which authors to prioritize
- Factual queries (year, prize motivation) can short-circuit: Claude answers directly from the index
  without a retrieval round-trip

**Laureate Index format:** 125 entries, one per laureate, ~150 tokens each:
```
Pablo Neruda (1971, Chile): Lyric poet of profound political and existential themes. Known for
sensory language, celebration of ordinary life, and treatment of love and exile. Key works:
Canto General, Twenty Love Poems. Nobel lecture: "Towards the Splendid City."
```

**Full navigation cost:** ~20K input tokens × $3/M = $0.06/query (Claude Sonnet). Acceptable given
the quality improvement and low volume (~100 queries/month = $6/month incremental).

**Deleted:** `rag/intent_classifier.py`, `rag/query_router.py`, `rag/thematic_retriever.py`,
`rag/prompt_builder.py` (4 files → 1 system prompt).

---

### Decision 6: Replace GPT-3.5-turbo with Claude Sonnet 4.6

**Old:** OpenAI GPT-3.5-turbo for all synthesis
**New:** Anthropic Claude Sonnet 4.6

**Rationale:**
- Literary synthesis — thematic analysis across time periods and cultures — is Claude's demonstrated
  strength vs. GPT-3.5-turbo
- Claude handles long context (laureate index + retrieved passages + query) more reliably
- Cost at current volume is negligible: ~$0.005–$0.01/query synthesis cost
- Consistency: using Claude for both navigation (laureate selection) and synthesis simplifies the
  system — one API client, one provider

**Rejected alternative:** GPT-4o. Claude Sonnet 4.6 is preferred for literary tasks and maintains
the Anthropic-native architecture of the new stack.

---

## Consequences

**Positive:**
- No more Modal cold starts — query reliability target rises from ~50% to >98%
- Single retrieval backend in all environments — development tests match production
- Contextual enrichment + hybrid search + reranking provides significantly better retrieval quality
- Simpler codebase: 4 routing/retrieval files deleted, 1 system prompt added
- Claude Sonnet 4.6 produces noticeably better literary synthesis

**Negative / Trade-offs:**
- Re-indexing required: old Qdrant collection (`nobellm_bge_large`) deleted, new collection
  (`nobellm_openai_v2`) built from scratch (~$0.33 one-time cost)
- Per-query cost increases from ~$0.01 (GPT-3.5 synthesis only) to ~$0.07 (Claude navigation + synthesis)
  At 100 queries/month this is $7/month vs. $1/month — still within $20 budget
- Cohere free tier cap: 100 reranked queries/month. Plan: fall back to local cross-encoder if exceeded
- Python version dependency unchanged: still requires Python 3.11.x

---

## Supersedes

- Implicit decision to use Modal for embeddings (never formally recorded)
- Implicit decision to maintain dual FAISS/Qdrant backends (never formally recorded)
- Intent classifier architecture (committed in commit history, ~2024)
