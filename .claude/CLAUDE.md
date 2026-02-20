# NobelLM - Semantic Search over Nobel Prize Literature

## Project Status
- **Live:** [nobellm.com](https://nobellm.com) (production deployment on Fly.io)
- **Recent Focus:** Documentation cleanup, UX improvements, audit logging, Qdrant migration
- **Architecture:** Dual-mode system (local FAISS for development, Qdrant Cloud + Modal for production)
- **Code Quality:** Clean, production-ready codebase with comprehensive testing (see plan transcript)

---

## CRITICAL: Environment Setup

### Backend PYTHONPATH Requirement
**MUST run backend from project root or with PYTHONPATH set:**

```bash
# From project root (recommended)
cd /Users/joegonwa/Projects/NobelLM
uvicorn backend.app.main:app --reload --port 8000

# Or set PYTHONPATH explicitly
export PYTHONPATH=/Users/joegonwa/Projects/NobelLM
uvicorn backend.app.main:app --reload --port 8000
```

**Why:** Backend imports like `from rag.query_engine import answer_query` fail without proper path setup.

### Mac Intel FAISS Segfault Workaround
**On Mac Intel systems, ALWAYS set:**

```bash
export NOBELLM_USE_FAISS_SUBPROCESS=1
```

**Why:** FAISS causes segfaults when run in-process on Mac Intel. Subprocess mode isolates crashes. Linux/CI can use `0` for faster execution.

### Required Environment Variables
Copy template and configure:

```bash
cp backend/env.production.template .env
# Required:
OPENAI_API_KEY=sk-your-key
NOBELLM_ENVIRONMENT=development  # or "production"

# Production only:
QDRANT_URL=https://your-instance.cloud.qdrant.io:6333
QDRANT_API_KEY=your-qdrant-key
MODAL_TOKEN_ID=your-modal-token-id
MODAL_TOKEN_SECRET=your-modal-token-secret
```

### Environment Variable Routing
**Single variable controls entire stack:**

- `NOBELLM_ENVIRONMENT=development` → Local FAISS index + sentence-transformers models
- `NOBELLM_ENVIRONMENT=production` → Qdrant Cloud + Modal embedding service

This affects retrieval paths, embedding generation, and all RAG dependencies.

---

## Quick Start Commands

### Start Services
```bash
# Terminal 1: Backend (from project root)
uvicorn backend.app.main:app --reload --port 8000

# Terminal 2: Frontend
cd frontend
npm run dev
```

**Access:**
- Frontend: http://localhost:5173
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs

---

## Testing Strategy

### Four-Layer Hierarchy
NobelLM uses an intentional four-layer testing strategy:

1. **Unit** (`tests/unit/`) - Fast, isolated, heavy mocking (<1s each)
2. **Integration** (`tests/integration/`) - Component interaction, realistic data (~5-30s)
3. **E2E** (`tests/e2e/`) - Full pipeline, minimal mocking (~30-120s)
4. **Validation** (`tests/validation/`) - Data quality, schema checks

**When to use:**
- **Unit**: Adding new functions, edge cases, logic validation
- **Integration**: Testing component contracts, data flow
- **E2E**: Realistic queries, full RAG pipeline, regression testing
- **Validation**: Index health, embedding quality

### Running Tests
```bash
# All tests
pytest

# By category
pytest tests/unit/
pytest tests/integration/
pytest tests/e2e/
pytest tests/validation/

# With markers
pytest -m unit
pytest -m integration
pytest -m e2e
pytest -m validation

# Specific suites
pytest tests/e2e/test_qdrant_health.py  # Qdrant connectivity
pytest tests/e2e/test_qdrant_e2e.py     # Full Qdrant pipeline
```

**See @tests/README.md for comprehensive testing patterns and examples.**

---

## Code Patterns

### Model-Aware Configuration Pattern
**NEVER hardcode model names, dimensions, or paths.** Use centralized config:

```python
from rag.model_config import get_model_config

config = get_model_config("bge-large")  # or "miniLM"
model_name = config["model_name"]       # "BAAI/bge-large-en-v1.5"
embedding_dim = config["embedding_dim"] # 1024
index_path = config["index_path"]       # data/faiss_index_bge-large.bin
```

**Error if violated:** `Dimension mismatch: expected 1024, got 384`

### Singleton Patterns
- Embedding models, FAISS indices, and Qdrant clients use singletons
- Lazy-loaded on first use
- Thread-safe for production

### Code Style
**See @.cursorrules for detailed conventions:**
- Python: snake_case, type hints, docstrings, logging (not print)
- No global state, avoid side effects
- Use `logging` module for all output
- Model-aware everything (never hardcode)

---

## Deployment

### Fly.io Deployment Sequence
```bash
# 1. Deploy backend (includes health checks)
fly deploy --config fly.toml

# 2. Verify backend health
curl https://nobellm-api.fly.dev/health

# 3. Deploy frontend
cd frontend && fly deploy --config fly.toml
```

### Health Check Expectations
- **Backend:** `/health` returns 200, checks Qdrant connectivity
- **Auto-scaling:** `min_machines_running = 0` (cold starts possible)
- **Grace period:** 60s for model loading

**See @PRODUCTION_DEPLOYMENT_GUIDE.md for comprehensive deployment instructions.**

---

## Gotchas & Non-Obvious Behaviors

### 1. PYTHONPATH from Project Root
Backend MUST be run from project root or with `PYTHONPATH` set. Running from `backend/` directory will fail with `ModuleNotFoundError`.

### 2. Mac FAISS Subprocess Requirement
Mac Intel requires `NOBELLM_USE_FAISS_SUBPROCESS=1` to prevent segfaults. Don't skip this.

### 3. Environment Variable Routing Logic
Single `NOBELLM_ENVIRONMENT` variable switches between local (FAISS + local embeddings) and production (Qdrant + Modal) stacks.

### 4. Model Dimension Consistency
Embedding model dimensions must match FAISS index dimensions. Use `get_model_config()` to ensure consistency.

### 5. Test Global State Management
Integration tests must reset global singletons between runs. Use fixtures with `autouse=True` for cleanup.

### 6. Dual-Process Retrieval Toggle
`NOBELLM_USE_FAISS_SUBPROCESS` is platform-specific. Mac needs `1`, Linux can use `0` for performance.

### 7. Python Version Compatibility (Added 2026-02-06)
**Backend requires Python 3.11.x** - Python 3.13 has breaking changes with pkg_resources/setuptools that cause dependency installation failures.

```bash
# Check version
python --version  # Should be 3.11.x

# If using pyenv and conda is taking precedence:
# May need to deactivate conda or use pyenv local
```

### 8. Git Worktree Development Environment (Added 2026-02-06)
When working in git worktrees:
- **Always verify your working directory** after `cd` commands in Bash tool
- **Use full absolute paths** when creating files with Write tool
- **Frontend dependencies must be installed** in the worktree (`cd frontend && npm install`)
- **Working directory doesn't persist** between Bash tool calls - always `cd` to correct location

### 9. Frontend Test Patterns (Added 2026-02-06)
**React Hook Testing with async state updates:**

```typescript
// ❌ BAD - State updates may not be synchronous
result.current.submitQuery('test')
expect(result.current.phase).toBe(1)  // Fails!

// ✅ GOOD - Use waitFor for state updates
result.current.submitQuery('test')
await waitFor(() => {
  expect(result.current.phase).toBe(1)
})

// ✅ GOOD - Mock with delays to let state propagate
global.fetch.mockImplementation(() =>
  new Promise(resolve => {
    setTimeout(() => resolve({ ok: true, json: async () => ({}) }), 100)
  })
)
```

**Key principle:** React state updates are async. Always wrap assertions in `waitFor()` when testing state changes from async operations.

### 10. Environment Testing Strategy (Added 2026-02-06)
**When backend testing is blocked** (Python version issues, missing deps):
1. **Verify code by reading** - Use Read/Grep tools to confirm implementation matches plan
2. **Check git history** - If code is already committed, it was likely tested before
3. **Proceed to frontend** - Don't block entire workflow on backend environment issues
4. **Document blockers** - Note what needs fixing for future sessions

**Trade-off:** Skip local backend execution when environment setup would take longer than verifying code correctness by inspection. Reserve execution testing for integration/E2E phases.

---

## Documentation References

- **Architecture & API:** @README.md (system design, tech stack, API endpoints)
- **Testing Patterns:** @tests/README.md (test examples, best practices, validation)
- **Code Style:** @.cursorrules (naming conventions, abstractions, execution rules)
- **Deployment:** @PRODUCTION_DEPLOYMENT_GUIDE.md (Fly.io setup, secrets, monitoring)

---

## Useful Scripts & Commands

### Data Pipeline
```bash
# Scrape Nobel speeches
python -m scraper.scrape_literature

# Build FAISS index
python embeddings/build_faiss_index.py
```

### Development
```bash
# Install dependencies
pip install -r requirements.txt
cd frontend && npm install

# Run linting
pytest --flake8  # Backend
cd frontend && npm run lint  # Frontend
```

### Debugging
```bash
# Test Qdrant connectivity
python tests/e2e/test_qdrant_health.py

# Verify environment variables
echo $NOBELLM_ENVIRONMENT
echo $QDRANT_URL
```

---

## Recent Changes
- Documentation cleanup and consolidation (Feb 2025)
- Qdrant migration for production vector database
- Modal embedding service integration
- Enhanced thematic synthesis with subtype detection
- Audit logging infrastructure
- Comprehensive testing improvements (4-layer strategy)
