# Architecture

**Version covered:** 0.1.0  
**Status:** Public library with multi-step planning and AGSMO dual-edge writes

## 1. Purpose

Agents usually remember either:

- **Chat transcripts** (unstructured, hard to query), or  
- **Embeddings** (similarity search without explicit goals, constraints, or provenance).

This project adds a third layer: **semantic memory** — a small knowledge graph where goals, subgoals, constraints, actions, and outcomes are first-class resources. The agent (or your application code) **writes** and **queries** that graph so planning and “why did you do X?” are grounded in stored structure, not only model recall.

## 2. High-level layers

```
┌─────────────────────────────────────────────────────────────┐
│  Surfaces                                                   │
│  CLI (demo | plan-demo | chat | summary)                    │
│  Your app (import SemanticMemory / run_scripted_plan)       │
└────────────────────────────┬────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────┐
│  Agent (optional)                                           │
│  MemoryAgent — LLM tool-calling loop (SpaceXAI / xAI)       │
│  tools.py — OpenAI-compatible tool schemas + dispatcher     │
└────────────────────────────┬────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────┐
│  Planning helpers (optional, no LLM)                        │
│  planning.py — PlanSpec, run_scripted_plan                  │
└────────────────────────────┬────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────┐
│  Core library (always offline-capable)                      │
│  SemanticMemory — RDF graph API (goals, plans, actions…)  │
│  RDFLib Graph + SPARQL SELECT                               │
│  ontology/agsmo.ttl                               │
└────────────────────────────┬────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────┐
│  Persistence                                                │
│  Turtle file (store_path), full-graph serialize on write    │
└─────────────────────────────────────────────────────────────┘
```

### Layer rules

| Layer | May depend on | Must not require |
|-------|----------------|------------------|
| `SemanticMemory` | RDFLib, ontology file | LLM, network, agent |
| `planning` | `SemanticMemory` | LLM, network |
| `agent` | memory + tools + OpenAI client | (needs API key only for `chat`) |
| CLI | all of the above | API key for offline commands |

This split is intentional: **the memory model is the product**; the agent is one consumer.

## 3. Package map

```
src/semantic_memory_agent/
├── __init__.py          # Public exports + version
├── memory/
│   └── semantic_memory.py   # Graph write/read/plan/explain/persist
├── planning.py          # Deterministic multi-step runner
├── agent/
│   ├── agent.py         # ReAct-style tool loop + system protocol
│   └── tools.py         # Tool JSON schemas + run_memory_tool()
└── cli.py               # demo | plan-demo | chat | summary
```

| Module | Responsibility |
|--------|----------------|
| `memory.semantic_memory` | Single source of truth for graph mutations and queries |
| `planning` | Library API for scripted plans without an LLM |
| `agent.tools` | Stable tool names/arguments the model (or tests) call |
| `agent.agent` | Conversation state, tool rounds, system planning protocol |
| `cli` | Thin entrypoints for humans |

## 4. Data model (conceptual)

Resources use the formal **Agent Semantic Memory Ontology (AGSMO)** namespace  
`https://w3id.org/agsmo/ns#` (`agsmo:`). Library guide: [ontology.md](./ontology.md).  
Canonical OWL, SHACL, and examples: [sadnanalmanir/agsmo](https://github.com/sadnanalmanir/agsmo).

| Class | Meaning |
|-------|---------|
| `agsmo:Goal` / `agsmo:SubGoal` | Desired outcomes; subgoals hang off parents via `agsmo:hasSubGoal` |
| `agsmo:Constraint` | Rules attached to goals (`agsmo:hasConstraint`) |
| `agsmo:Action` | Something done (also typed as `prov:Activity`) |
| `agsmo:Outcome` | Result of an action (`agsmo:hasOutcome`, `prov:wasGeneratedBy`) |
| `agsmo:Episode` | Session/coherent work window |
| `agsmo:Agent` | Who performed actions (`prov:Agent`) |

Important properties:

- `agsmo:status` — `active` | `completed` | `failed` | `abandoned`
- `agsmo:stepIndex` — order of a subgoal inside a multi-step plan (0-based)
- `agsmo:achievedBy` — goal → action
- `agsmo:rationale` on actions — human rationale (used by `explain_action`)
- `agsmo:partOfEpisode` — ties goals/actions to a session

OWL file: `ontology/agsmo.ttl`.

### Plan shape (M5)

A **plan** is not a separate OWL class. It is a **root goal** with:

1. Zero or more ordered **subgoals** (`agsmo:hasSubGoal` + `agsmo:stepIndex`)
2. Optional **constraints** on the root (inherited when working a subgoal)
3. **Actions/outcomes** typically linked to the **current subgoal**, not only the root

```
Goal (root plan)
├── Constraint*
├── SubGoal [stepIndex=0] ──► Action* ──► Outcome*
├── SubGoal [stepIndex=1] ──► Action* ──► Outcome*
└── SubGoal [stepIndex=2] ──► ...
```

When all subgoals are terminal, the root status **rolls up** (see planning.md).

## 5. Runtime flows

### 5.1 Offline memory demo

```
CLI demo → SemanticMemory writes → Turtle file → reload → summary
```

No LLM. Proves persistence, SPARQL, and explainability.

### 5.2 Offline multi-step planning

```
PlanSpec → create_plan → loop:
  next_open_subgoal → executor(subgoal, constraints)
  → advance_plan_step (action + outcome + complete_subgoal)
→ PlanRunResult
```

No LLM. Proves planning invariants and parent roll-up.

### 5.3 Interactive agent (LLM)

```
user message
  → refresh system prompt with memory_summary()
  → chat.completions (tools=MEMORY_TOOLS)
  → for each tool_call: run_memory_tool(memory, ...)
  → until assistant returns plain text (or max_tool_rounds)
```

The model is steered by a **planning protocol** in the system prompt (plan first, act on subgoals, record rationale, explain from graph).

## 6. Persistence model (current limits)

| Behavior | Detail |
|----------|--------|
| Format | Turtle (`.ttl`) |
| When | After most writes if `store_path` is set (`_maybe_save`) |
| Content | Full in-memory graph, including ontology triples loaded at init |
| Concurrency | **Not safe** for multi-process writers on one file |
| Multi-tenant | **Not built-in** — one store path ≈ one agent/user |

These limits are acceptable for a library MVP and single-user CLI. Scale roadmap documents what changes later.

## 7. Trust and safety boundaries (library scope)

| Concern | Current behavior |
|---------|------------------|
| SPARQL from tools | **SELECT only**; update verbs rejected; result rows capped |
| Arbitrary code | Tools only call `SemanticMemory` methods |
| LLM hallucinations about history | Mitigated by requiring tool use + explain from graph (soft; model can still ignore) |
| Secrets | API key via env / `.env`; never stored in the graph by this library |

## 8. Testing strategy

| Suite | Covers |
|-------|--------|
| `tests/test_semantic_memory.py` | Goals, actions, SPARQL, explain, persistence |
| `tests/test_tools.py` | Tool dispatcher smoke paths |
| `tests/test_planning.py` | Plans, roll-up, inheritance, scripted runner, SPARQL guard |
| `tests/test_ontology.py` | AGSMO parse, classes, PROV alignment, namespace |

Principle: **planning correctness must be testable without an API key.**

## 9. Versioning

- Package version: `pyproject.toml` and `semantic_memory_agent.__version__` (public **0.1.0**)
- Vocabulary: vendored **AGSMO** (`https://w3id.org/agsmo/ns#`, dual-edge writer contract); not materials-science ASMO
- Public surface intended for importers: see `__all__` in `__init__.py`

## 10. Graph Document export (viewer bridge)

`SemanticMemory.export_graph_document()` builds **Graph Document schemaVersion 1.0**
JSON for [semantic-memory-viewer](https://github.com/sadnanalmanir/semantic-memory-viewer)
(see that repo’s `docs/CONTRACT.md`). Implementation: `graph_export.py`.

- Instance nodes only (Agent, Goal, SubGoal, Action, Outcome, Constraint, Episode)
- Dual AGSMO edges with `role` `primary` / `inverse`
- Datatype properties in `summary` + open `attributes`
- Episode membership as `groups`

CLI: `export-graph`.

## 11. Related docs

| Doc | Role |
|-----|------|
| [planning.md](./planning.md) | Planning API and agent protocol |
| [ontology.md](./ontology.md) | AGSMO vocabulary in this library |
| [design-decisions.md](./design-decisions.md) | Design rationale |
| [roadmap.md](./roadmap.md) | Path beyond single-process library |
