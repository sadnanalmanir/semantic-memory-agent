# Roadmap

How this project can grow from a **local library** to something usable by many people — **in order**, without boiling the ocean.

This is a product/engineering roadmap, not a commitment to multi-region SaaS on a fixed date.

## Current stage (as of library v0.1.0)

| Dimension | State |
|-----------|--------|
| Product form | Python library + CLI |
| Users | Single process / single store file |
| Memory | RDFLib in-memory + Turtle persistence |
| Planning | M5 multi-step plans with constraints |
| Ontology | **AGSMO** published ([agsmo](https://github.com/sadnanalmanir/agsmo)); vendored here |
| Agent | Optional LLM tool loop (xAI / SpaceXAI) |
| Auth / multi-tenant | None |
| Target | Developers embedding the library; local demos |

**Honest ceiling:** excellent for demos, research, and embedding in *your* app. Not yet a multi-user internet product.

## Guiding principle

> Scale **product correctness and isolation** before scale **infrastructure**.

Do not start with Kubernetes, graph clusters, or multi-region. Start with a library people trust, then a thin multi-user surface, then a real store.

## Phased path

### Phase 0 — Product core (mostly done)

- [x] M1–M4 memory, tools, persistence, explain  
- [x] M5 multi-step planning with constraints  
- [x] M5.1 Formal AGSMO ontology (separate repo + docs site; library uses `agsmo:` NS)  
- [x] M5.2 Public library packaging (MIT, CodeMeta, GitHub **0.1.0**)  
- [x] M5.3 Library polish (API freeze notes, optional `[agent]` extra)  
- [ ] Optional M6 hybrid memory (vector + RDF) when retrieval quality demands it  

**Exit criteria:** Clear public API; offline tests green; docs a stranger can follow.

### Phase 1 — Shareable surface (tens of users)

Only after Phase 0 polish is “good enough”:

- HTTP API wrapping `SemanticMemory` + optional agent  
- Per-user or per-session store paths (files still OK)  
- Basic API keys  
- One small deploy for a private/public demo  

**Exit criteria:** ~10 real users each get isolated memory without SSH to your laptop.

### Phase 2 — Hundreds concurrent

- Replace single Turtle file with a real graph store or DB-backed persistence  
- Async API + background workers for long agent runs  
- Rate limits and token budgets (LLM cost is the real bill)  
- Named graphs / tenant id on data  
- Observability (logs, errors, spend)  

**Exit criteria:** Load test without corrupt stores or unbounded cost.

### Phase 3 — Thousands

- Multi-tenant auth (orgs, keys, roles)  
- Backups, retention, export/delete  
- Abuse controls (tool misuse, SPARQL DoS already partially mitigated)  
- Eval harness in CI for agent regressions  
- Horizontal API workers; sized graph backend  

### Phase 4 — Millions (only with proven demand)

- Sharding / multi-region as needed  
- Aggressive caching of summaries and hot goals  
- Model tiering (cheap models for routine memory ops)  
- Formal SLOs and compliance if B2B  

Most projects never need Phase 4. Phase 2–3 with retention is already a serious outcome.

## What we deliberately did *not* do yet

| Deferred | Reason |
|----------|--------|
| FastAPI multi-user | Library-first + M5 first (D1, D2) |
| Oxigraph/GraphDB | Premature until concurrency demands it |
| Vector store (M6) | Planning structure before hybrid retrieval |
| Billing / OAuth | No hosted product yet |
| Auto-sync AGSMO from upstream CI | Manual vendored copy is enough for 0.1.x |

## Library vs hosted: two scale stories

| Mode | “Users” means | Scale work is mostly… |
|------|----------------|------------------------|
| Library | Apps / developers | API stability, docs, performance of graph ops |
| Hosted | End users of *your* service | Auth, isolation, LLM cost, ops |

This repo currently optimizes for **library** scale of adoption. Hosted scale reuses the same memory/planning core.

## Suggested next engineering step

**M5.3 — Library polish** (still Phase 0):

1. Public API freeze notes (what importers can rely on in 0.3.x)  
2. Lightweight eval cases for planning (beyond unit tests)  
3. Optional: pin / document how to refresh vendored `ontology/agsmo.ttl` from [agsmo](https://github.com/sadnanalmanir/agsmo)  
4. Keep CHANGELOG accurate  

Then, if product intent shifts to “let strangers click a demo,” begin Phase 1 API.

## Related

| Doc | Role |
|-----|------|
| [design-decisions.md](./design-decisions.md) | D1, D2 (library-first, M5 first) |
| [architecture.md](./architecture.md) | Current technical limits |
