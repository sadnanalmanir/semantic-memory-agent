# Design decisions

This document records **what we chose and why** for the product path, multi-step planning, and AGSMO alignment.

> **Note:** Internal design milestones used interim labels (e.g. “0.2 planning”, “0.3 AGSMO”). The **first public package version is 0.1.0**.

Read decisions **in order**. Each builds on the previous. When learning the project, stop after each decision until it makes sense.

Format:

- **Context** — situation when the decision was made  
- **Decision** — what we chose  
- **Why** — rationale  
- **Alternatives considered** — what we rejected  
- **Consequences** — what becomes easier / harder  

---

## D1 — Product mode: library first

**Status:** Accepted  
**Date:** 2026-08-07  

### Context

The repo was a working single-user CLI + RDF memory MVP. The question was how to grow toward many users: polish an embeddable library, ship a hosted demo, or build multi-tenant SaaS first.

### Decision

**v1 is a library first.** Developers import `SemanticMemory` (and planning helpers) into their own apps. Hosted multi-user API is later, not the current milestone.

### Why

1. The core value is the **memory model**, not our hosting.  
2. A library can be correct, tested, and versioned without auth, billing, or ops.  
3. Multi-tenant infrastructure built on a half-finished planning model would be premature.  
4. Offline demos and pytest remain the source of truth.

### Alternatives considered

| Option | Rejected because |
|--------|------------------|
| Hosted demo first | Forces auth/isolation before planning quality is solid |
| SaaS-first | Highest ops cost; wrong failure mode for a research-grade graph API |

### Consequences

- Public API and docs matter more than deployment YAML.  
- Scale roadmap still exists, but **M5 planning** outranks HTTP multi-tenancy.  
- Success metric: stranger can `pip install` and use memory/planning in minutes.

---

## D2 — First implementation step: M5 planning reliability

**Status:** Accepted  
**Date:** 2026-08-07  

### Context

Scale roadmap listed many phases. We needed one concrete step after choosing library-first.

### Decision

Implement **M5: multi-step planning with constraints** before API packaging polish or multi-user HTTP.

### Why

1. README already listed M5 as the next milestone.  
2. Without reliable plan → act → record → roll-up, the agent’s memory is ornamental.  
3. Planning APIs deepen the **library** value immediately.  
4. Everything later (API, multi-tenant stores) can wrap the same plan methods.

### Alternatives considered

| Option | Rejected because |
|--------|------------------|
| Minimal multi-user API first | Scales access to a product that still under-delivers on planning |
| “Both lightly” | Risk of shallow planning *and* shallow API |

### Consequences

- v0.2.0 centered on planning APIs, tools, tests, demos.  
- Packaging/eval polish is the natural **Step 2**, not skipped forever.

---

## D3 — Keep planning in the memory layer (not only in the LLM prompt)

**Status:** Accepted  

### Context

Multi-step planning could have been “prompt the model harder” with existing `add_goal` calls only.

### Decision

Add **first-class methods on `SemanticMemory`**: `create_plan`, `get_plan_progress`, `next_open_subgoal`, `complete_subgoal`, `constraints_for`, `advance_plan_step`.

### Why

1. **Determinism:** apps and tests can plan without an LLM.  
2. **Invariants** (order, roll-up, inheritance) live in one place.  
3. The agent becomes a **client** of the same API as your Python code.  
4. Offline `plan-demo` can prove M5 without API keys or cost.

### Alternatives considered

| Option | Rejected because |
|--------|------------------|
| Prompt-only planning | Flaky; untestable; no shared structure for non-LLM apps |
| Separate `Planner` service class owning another store | Duplicates state; splits source of truth |

### Consequences

- Graph schema gained `agsmo:stepIndex`.  
- Agent tools are thin wrappers over memory methods.

---

## D4 — Plan is a root goal + ordered subgoals (not a new Plan class)

**Status:** Accepted  

### Context

We could introduce `agsmo:Plan` as its own OWL class related to goals.

### Decision

A plan **is** a root `Goal` with `hasSubGoal` children ordered by `agsmo:stepIndex`. No separate Plan type.

### Why

1. Fits the existing ontology (Goal / SubGoal already existed).  
2. Avoids dual concepts (“is this a plan or a goal?”).  
3. Progress, explain, and SPARQL stay uniform.  
4. Smaller conceptual load for library users.

### Alternatives considered

| Option | Rejected because |
|--------|------------------|
| New `agsmo:Plan` class | Extra indirection; migration of mental model |
| Linked list of steps only | Harder SPARQL; weaker “goal status” story |

### Consequences

- `get_plan_progress(goal_id)` works on any goal; `total == 0` means “not a multi-step plan.”  
- Actions usually attach to **subgoals**, not the root.

---

## D5 — Stable order via `agsmo:stepIndex`

**Status:** Accepted  

### Context

Subgoal order could be inferred from timestamps or URI order.

### Decision

Write explicit `agsmo:stepIndex` (xsd:integer, 0-based) when creating plan subgoals. Sort by it in `_ordered_subgoals`.

### Why

1. Timestamps can collide or reorder under bulk writes.  
2. Explicit order matches user intent (“do A then B then C”).  
3. Easy to show in progress payloads and tools.

### Alternatives considered

| Option | Rejected because |
|--------|------------------|
| Timestamp order only | Fragile |
| RDF list (`rdf:List`) | Awkward in RDFLib for this use case; harder queries |

### Consequences

- Ontology documents `agsmo:stepIndex`.  
- Subgoals created outside `create_plan` may lack index; sorter falls back safely.

---

## D6 — Constraints live on the root; children inherit for reading

**Status:** Accepted  

### Context

Each subgoal could copy constraints, or only the root could store them.

### Decision

Store constraints on the **root plan goal**. `constraints_for(goal_id)` walks parents and aggregates. Progress payloads expose root constraints. Scripted steps auto-mention them in rationale when none is provided.

### Why

1. One place to edit rules for the whole plan.  
2. Avoids stale copies on every subgoal.  
3. Inheritance matches how humans talk (“the plan must stay offline”).

### Alternatives considered

| Option | Rejected because |
|--------|------------------|
| Copy constraints onto every subgoal | Duplication; update hazards |
| Constraints only as prompt text | Not queryable; no provenance |

### Consequences

- `list_constraints` tool is meaningful for subgoal ids.  
- Graph may not show a direct `hasConstraint` on the child triple—inheritance is API-level.

---

## D7 — Parent status roll-up on `complete_subgoal`

**Status:** Accepted  

### Context

Users might forget to mark the parent completed when all children finish.

### Decision

`complete_subgoal(..., auto_complete_parent=True)` updates the parent when all children are terminal, using the roll-up rules in planning.md.

### Why

1. Matches user expectation of a “plan finishing.”  
2. Reduces agent tool mistakes (forgot root `complete_goal`).  
3. Keeps a single helper for both LLM tools and scripted runners.

### Alternatives considered

| Option | Rejected because |
|--------|------------------|
| Manual parent complete only | Easy to leave zombie active roots |
| Always auto-complete root when any child completes | Wrong while siblings still open |

### Consequences

- Prefer `complete_subgoal` over `complete_goal` for plan children.  
- `auto_complete_parent=False` remains for advanced control.

---

## D8 — Scripted planning path (`run_scripted_plan`) without LLM

**Status:** Accepted  

### Context

M5 must be demoable and testable offline.

### Decision

Add `PlanSpec`, `PlanRunResult`, and `run_scripted_plan(memory, spec, executor)` that loops `advance_plan_step` with a user callback.

### Why

1. CI and contributors need zero API key.  
2. Library consumers can embed deterministic workflows.  
3. Separates **graph correctness** from **LLM obedience**.

### Alternatives considered

| Option | Rejected because |
|--------|------------------|
| LLM-only demos | Cost, flaky CI, onboarding friction |
| Full workflow engine | Overkill for v0.2 |

### Consequences

- `examples/planning_demo.py` and `cli plan-demo` use this path.  
- Executor signature is deliberately small: `(subgoal, constraints) -> (action, outcome, success)`.

---

## D9 — Agent tools + protocol as thin adapters, not a second brain

**Status:** Accepted  

### Context

The interactive agent needs to exercise M5 with an LLM.

### Decision

1. Add tools that mirror memory planning APIs.  
2. Encode a **planning protocol** in the system prompt.  
3. Slightly raise `max_tool_rounds` (more steps per turn).  
4. Keep `run_memory_tool` as the only mutation path from the model.

### Why

1. One behavioral surface for tests (call tools without LLM).  
2. Prompt protocol teaches the model the same loop as docs.  
3. Avoid rebuilding planning logic inside `agent.py`.

### Alternatives considered

| Option | Rejected because |
|--------|------------------|
| Hard-coded agent state machine ignoring tools | Fights tool-calling UX; less flexible |
| Free-form SPARQL UPDATE for planning | Unsafe; hard to validate |

### Consequences

- LLM can still misbehave; scripted path is the hard guarantee.  
- SPARQL tool is SELECT-only with a row cap (safety).

---

## D10 — Version bump to 0.2.0 and document as a milestone

**Status:** Accepted  

### Context

M5 adds APIs and tools; importers should notice.

### Decision

Bump package version **0.1.0 → 0.2.0**, mark M5 complete in README, add CHANGELOG and this docs set.

### Why

Semantic versioning for a pre-1.0 library: minor bump for additive, meaningful features.

### Consequences

- `__version__` and `pyproject.toml` stay aligned.  
- Future breaking renames should aim for a clear pre-1.0 communication in CHANGELOG.

---

## D11 — Separate AGSMO ontology + library namespace realign (0.3.0)

**Status:** Accepted  
**Date:** 2026-08-07  

### Context

The formal vocabulary briefly lived only inside this library under names that collided or would not scale as a permanent w3id (and “ASMO” already names a materials-science ontology). The ontology matured into its own published project with WIDOCO docs, examples, and tests.

### Decision

1. **Canonical ontology** lives in [sadnanalmanir/agsmo](https://github.com/sadnanalmanir/agsmo).  
2. Namespace: **`https://w3id.org/agsmo/ns#`**, prefix **`agsmo:`**.  
3. This library **vendors** `ontology/agsmo.ttl` and uses that namespace in all instance data and SPARQL.  
4. Bump package **0.2.0 → 0.3.0** (breaking for stores written under the intermediate NS).

### Why

1. Ontology consumers are not only Python importers of this library.  
2. Clear name: **AGSMO** = Agent Semantic Memory Ontology.  
3. Independent release cadence for docs/SHACL vs library APIs.

### Alternatives considered

| Option | Rejected because |
|--------|------------------|
| Keep vocabulary only inside this repo | Harder permanent-id / docs site / external reuse |
| Keep prefix `mem:` forever | Diverges from preferred AGSMO prefix and public docs |

### Consequences

- Old Turtle under `example.org` or `semantic-memory-agent/ns#` must be regenerated or rewritten.  
- Ontology edits should land in **agsmo** first, then be re-copied here for a library release.

---

## Decision index (quick)

| ID | Title |
|----|-------|
| D1 | Library first |
| D2 | M5 before multi-user API |
| D3 | Planning lives on `SemanticMemory` |
| D4 | Plan = root goal + subgoals |
| D5 | Explicit `stepIndex` |
| D6 | Constraints on root + inheritance |
| D7 | Automatic parent roll-up |
| D8 | Scripted offline plan runner |
| D9 | Agent as tool adapter + protocol |
| D10 | 0.2.0 milestone packaging/docs |
| D11 | AGSMO separate + library 0.3.0 realign |

---

## How to use this doc while learning

1. Read **D1** only.  
2. Restate it in your own words (product implication).  
3. Only then open D2, and so on.  

The interactive walkthrough with the maintainer follows the same order.

## Related

| Doc | Role |
|-----|------|
| [architecture.md](./architecture.md) | Technical shape of accepted decisions |
| [planning.md](./planning.md) | M5 consequences in API form |
| [roadmap.md](./roadmap.md) | What remains deferred |
