# Multi-step planning (M5)

**Status:** Implemented; vocabulary = AGSMO (dual-edge instance writes as of library 0.1.0)  
**Goal:** Agents (and applications) can decompose work into ordered subgoals, respect constraints, track progress, record actions/outcomes, and roll up plan status — all grounded in the RDF graph.

## 1. Problem M5 solves

Before M5, the library could store individual goals, subgoals, actions, and outcomes, but it did not provide a **first-class planning workflow**:

- No single API to create an ordered multi-step plan  
- No reliable “what is the next open step?”  
- No automatic parent completion when children finish  
- No scripted (non-LLM) way to walk a plan for tests and offline demos  
- Agent tools/prompts did not enforce a plan → act → record loop  

M5 closes that gap **without** requiring a separate plan ontology class or an LLM.

## 2. Concepts

| Term | Meaning in this library |
|------|-------------------------|
| **Plan** | A root `Goal` that has ordered subgoals |
| **Subgoal / step** | A `SubGoal` with `agsmo:stepIndex` (0-based order) |
| **Constraint** | A rule on the root (or goal); listed for children via inheritance |
| **Open step** | First subgoal in order with `status == "active"` |
| **Terminal status** | `completed`, `failed`, or `abandoned` |
| **Roll-up** | Updating the root plan status when all subgoals are terminal |

### Roll-up rules

When every subgoal is terminal:

| Condition | Root status |
|-----------|-------------|
| All subgoals `completed` | `completed` |
| Any subgoal `failed` | `failed` |
| Otherwise (e.g. all `abandoned`) | `abandoned` |

While any subgoal is still `active`, the root stays whatever it was (normally `active`).

## 3. Graph write path for one successful step

```
create_plan(description, [s0, s1, ...], constraints=[...])
        │
        ▼
next_open_subgoal  ──►  subgoal s0
        │
        ▼
add_action(..., goal_id=s0, rationale=...)
add_outcome(..., action_id=..., success=True)
complete_subgoal(s0)  ──►  maybe roll up root
```

`advance_plan_step(...)` packages action + outcome + complete into one call for scripted executors.

## 4. Python API

Import:

```python
from semantic_memory_agent import (
    SemanticMemory,
    PlanSpec,
    PlanRunResult,
    run_scripted_plan,
)
```

### 4.1 `SemanticMemory.create_plan`

```python
plan = mem.create_plan(
    description: str,
    subgoals: list[str],
    *,
    constraints: list[str] | None = None,
    episode_id: str | None = None,
    goal_id: str | None = None,
) -> dict
```

**Returns** (shape):

```python
{
  "goal_id": str,
  "description": str,
  "status": "active",
  "constraints": list[str],
  "subgoals": [
    {"id": str, "description": str, "status": "active", "step_index": int},
    ...
  ],
}
```

**Invariants:**

- `description` must be non-empty  
- at least one non-empty subgoal string  
- subgoals receive sequential `step_index` starting at 0  
- constraints are attached to the **root** goal  

### 4.2 `get_plan_progress`

```python
mem.get_plan_progress(goal_id: str) -> dict | None
```

**Returns** `None` if the id is unknown; otherwise:

```python
{
  "goal_id": str,
  "description": str,
  "status": str,
  "constraints": list[str],
  "subgoals": [ {"id", "description", "status", "step_index"}, ... ],
  "completed": int,
  "failed": int,
  "total": int,
  "percent": int,              # 0–100 based on completed/total
  "next_subgoal": dict | None,
  "all_subgoals_done": bool,
}
```

### 4.3 `next_open_subgoal`

Convenience wrapper: first active subgoal in plan order, or `None`.

### 4.4 `complete_subgoal`

```python
mem.complete_subgoal(
    subgoal_id: str,
    *,
    status: str = "completed",  # completed|failed|abandoned|active
    auto_complete_parent: bool = True,
) -> dict
```

Returns subgoal id, status, parent id, parent status after roll-up, and refreshed `plan` progress.

### 4.5 `constraints_for`

Returns constraints on the goal **plus** ancestors (parent plan constraints apply to children).

### 4.6 `advance_plan_step`

Scripted single step against the **next open** subgoal:

```python
mem.advance_plan_step(
    plan_goal_id: str,
    *,
    action_description: str,
    outcome_description: str,
    rationale: str | None = None,  # default mentions constraints if any
    success: bool = True,
    episode_id: str | None = None,
    complete_on_success: bool = True,
) -> dict
```

If `rationale` is omitted and the plan has constraints, rationale becomes:

`Respecting plan constraints: …`

### 4.7 Scripted runner (`planning.py`)

```python
spec = PlanSpec(
    description="Ship MVP",
    subgoals=["Design", "Build", "Test"],
    constraints=["Offline CI"],
)

def executor(subgoal: dict, constraints: list[str]) -> tuple[str, str, bool]:
    # return (action_description, outcome_description, success)
    return f"do {subgoal['description']}", "ok", True

result: PlanRunResult = run_scripted_plan(mem, spec, executor)
assert result.success
```

`PlanRunResult` fields: `goal_id`, `steps`, `final_plan`, `success`.

## 5. Agent tools (LLM)

Defined in `agent/tools.py` as OpenAI-compatible function tools.

| Tool | Maps to | When to use |
|------|---------|-------------|
| `create_plan` | `create_plan` | Multi-step user request |
| `plan_progress` | `get_plan_progress` | Inspect plan state |
| `next_open_step` | `next_open_subgoal` | What to work on next |
| `complete_subgoal` | `complete_subgoal` | Finish a step (prefer over raw `complete_goal` for plan children) |
| `list_constraints` | `constraints_for` | Before acting under rules |
| `add_goal` | `add_goal` | Single-step goals only |
| `record_action` / `record_outcome` | action/outcome APIs | Every meaningful step |
| `complete_goal` | `set_goal_status` | Direct status set (no roll-up helper) |
| `explain` | `explain_action` / `explain_goal` | “Why?” questions |
| `sparql_query` | guarded SELECT | Inspection only |
| `memory_summary` | `memory_summary` | Compact context |

### Planning protocol (system prompt)

The agent is instructed to:

1. **Plan first** for multi-step work (`create_plan`)  
2. **Check state** (`plan_progress` / `next_open_step` / `list_constraints`)  
3. **Act + record** on the **current subgoal id**, with rationale  
4. **`complete_subgoal`** so parents roll up  
5. **Explain from the graph**, not invented history  

This is soft enforcement (prompt + tools). Hard enforcement would be a non-LLM state machine; scripted planning already provides that path for tests.

## 5b. Ontology

Plans are written using the formal **AGSMO** vocabulary  
(`https://w3id.org/agsmo/ns#`, prefix `agsmo:`). See [ontology.md](./ontology.md).

There is no separate `agsmo:Plan` class: a plan is a root `agsmo:Goal` with ordered
`agsmo:SubGoal` children (`agsmo:stepIndex`) and optional `agsmo:Constraint`s.

## 6. CLI

| Command | API key? | Purpose |
|---------|----------|---------|
| `python -m semantic_memory_agent.cli demo` | No | Basic memory offline demo |
| `python -m semantic_memory_agent.cli plan-demo` | No | Multi-step planning demo |
| `python -m semantic_memory_agent.cli chat` | Yes | Interactive LLM agent |
| `python -m semantic_memory_agent.cli summary` | No | Print store summary |

In `chat`:

- `memory` — text summary (includes active plans)  
- `plan <goal_id>` — JSON progress  
- `why <action_id>` — provenance text  

## 7. Explainability

| Call | Answers |
|------|---------|
| `explain_action(action_id)` | What, when, rationale, goals, outcomes |
| `explain_goal(goal_id)` | Status, constraints, subgoals, nested actions for plans, plan percent |

Root goals often have **no direct actions**; actions hang off subgoals. `explain_goal` walks children so plan-level “what happened?” still works.

## 8. Example: end-to-end offline

```python
from pathlib import Path
from semantic_memory_agent import SemanticMemory, PlanSpec, run_scripted_plan

mem = SemanticMemory(
    ontology_path=Path("ontology/agsmo.ttl"),
    store_path=Path("data/memory.ttl"),
)

result = run_scripted_plan(
    mem,
    PlanSpec(
        description="Literature pass",
        subgoals=["Search papers", "Write notes"],
        constraints=["Prefer peer-reviewed sources"],
    ),
    executor=lambda sub, cons: (
        f"Executed {sub['description']}",
        f"Completed {sub['description']}",
        True,
    ),
)

print(result.goal_id, result.success)
print(mem.explain_goal(result.goal_id))
print(mem.memory_summary())
```

## 9. Testing checklist (M5)

Covered in `tests/test_planning.py`:

- [x] Ordered subgoals + `step_index`  
- [x] Progress + next open step  
- [x] Successful advance + parent `completed`  
- [x] Failure roll-up to parent `failed`  
- [x] Constraint inheritance  
- [x] Scripted runner success  
- [x] Validation errors (empty plan / empty description)  
- [x] Tool wiring for plan tools  
- [x] SPARQL SELECT-only guard  
- [x] Memory summary includes active plans  

## 10. Non-goals (explicit)

M5 does **not**:

- Replace the LLM’s reasoning with a full classical planner (PDDL, etc.)  
- Guarantee the LLM always calls tools correctly (use scripted plans for hard guarantees)  
- Provide distributed/multi-tenant plan storage  
- Add vector retrieval over plan text (reserved for M6)  

## 11. Related

| Doc | Role |
|-----|------|
| [architecture.md](./architecture.md) | Layers and package map |
| [ontology.md](./ontology.md) | AGSMO vocabulary |
| [design-decisions.md](./design-decisions.md) | Especially D4–D9 |
| [roadmap.md](./roadmap.md) | Deferred multi-user / hybrid work |
