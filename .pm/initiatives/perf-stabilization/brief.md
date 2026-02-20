# Initiative Brief: Performance Stabilization

**Status:** Approved  
**Created:** 2026-02-19  
**Last updated:** 2026-02-19  
**Slug:** perf-stabilization

---

## The problem

NobelLM fails approximately 50% of queries due to Modal embedding service 
timeouts. The backend cold-starts take 20-30 seconds and the existing timeout 
thresholds don't account for this, causing requests to fail before Modal is 
warm. Users hit errors on what should be a working product.

---

## Why this, why now

This is a 9-month-old portfolio project being dusted off and shown to people.
A 50% error rate is not a showable product. The fix is largely already built 
on a feature branch — this initiative is about landing it properly, verifying 
it actually works in production, and closing the loop.

---

## Who it's for

Anyone Joe shares nobellm.com with — interviewers, collaborators, people 
curious about the project. The user is technically literate but not necessarily 
familiar with the stack. They will notice errors and slow loads. They will not 
tolerate a coin-flip on whether their query works.

---

## What success looks like

| Metric | Target | How measured |
|--------|--------|--------------|
| Query error rate | < 5% | Production audit logs over 48 hours |
| Cold start first query | < 35 seconds | Manual timing, 5 consecutive tests |
| Subsequent queries | < 10 seconds | Manual timing after warmup |
| Health check failures | 0 | Fly.io dashboard, 48 hour window |

---

## Scope

### In scope
- Merge and deploy `feature/performance-stabilization` (phases 1 and 2 complete)
- Verify production error rate hits target metrics
- Phase 3 polish: Nobel facts during loading, doc cleanup, CLAUDE.md patterns
- Commit PM-OS scaffold to nobellm repo

### Out of scope
- Any changes to the RAG pipeline, embedding model, or LLM
- New features or UI changes beyond loading states already built
- Cost optimization beyond current min_machines = 0 approach
- The future RAG + LLM combination work — that is a separate initiative

### Open questions
- Is the feature branch rebased and clean against main, or will there be conflicts?
- What is the actual current production error rate — is it still 50% or has anything changed in 9 months?

---

## Constraints

- Python 3.11.x required — 3.13 breaks the stack. Do not upgrade runtime.
- Never hardcode model names, dimensions, or index paths — always use `get_model_config()`
- Never modify `.env` directly — use `backend/env.production.template`
- Min machines = 0 on Fly.io stays. We accept cold starts; we fix the UX around them.
- No new dependencies without explicit approval

---

## Tradeoffs already decided

- **Accept cold starts over paying for warm containers.** Cost stays at ~$10-20/month. 
  The warmup endpoint and frontend loading states are the mitigation, not hot instances.
- **Proactive warmup on page load over reactive retry.** Frontend calls `/api/warmup` 
  on mount so Modal is waking before the user submits their first query.
- **Dynamic timeouts over a single global timeout.** 20s for factual queries, 
  45s for thematic. Already implemented in the feature branch.

---

## Escalation conditions

Stop and surface a question if:
- Merging the feature branch produces conflicts in `main.py`, `routes.py`, or `App.tsx`
- Production error rate after deploy is not improving toward target
- Any change would touch the Qdrant index, embedding dimensions, or model config
- Fly.io deploy fails health checks after switching to `/healthz`

---

## Rough phases

1. **Land the existing work** — commit PM-OS files, merge feature branch, deploy to production, verify metrics
2. **Phase 3 polish** — Nobel facts component, archive old docs, update CLAUDE.md patterns
3. **Declare done** — run `/pm:retro`, write ADR, mark initiative shipped

---

## GTM / rollout notes

No announcement needed. This is a portfolio project. Success is Joe being able 
to share nobellm.com without apologizing for it. Share the link once production 
metrics confirm the target error rate for 48 hours.

---

## Related ADRs

_None yet — first initiative._

---

## Approval

- [x] Brief reviewed and approved by PM
- [ ] Architect agent has read this brief
- [ ] Designer agent has read this brief
