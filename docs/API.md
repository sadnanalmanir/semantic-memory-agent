# Public API freeze notes (0.1.x)

**Status:** guidance for integrators of **semantic-memory-agent 0.1.x**  
**Scope:** what you can rely on without surprise breaks before **0.2.0**

This is not a legal guarantee. Pre-1.0 packages may still refine APIs; we prefer **additive** changes and document breaks in [CHANGELOG.md](../CHANGELOG.md).

---

## Install profiles

| Extra | Install | Use when |
|-------|---------|----------|
| **(core)** | `pip install semantic-memory-agent` | Memory + planning only (`rdflib`) |
| **`[agent]`** | `pip install 'semantic-memory-agent[agent]'` | SpaceXAI / xAI tool-calling agent + CLI chat + Rich demos |
| **`[dev]`** | `pip install -e '.[dev]'` | Tests, lint, full local development |

Core imports must not require OpenAI:

```python
from semantic_memory_agent import SemanticMemory, PlanSpec, run_scripted_plan
```

Agent code is lazy-imported:

```python
from semantic_memory_agent.agent.agent import MemoryAgent  # needs [agent]
```

---

## Stable public surface (0.1.x)

Import from the **package root** (`semantic_memory_agent`) when listed below.

### Constants

| Name | Role |
|------|------|
| `__version__` | Package version string |
| `ONTOLOGY_NS` | AGSMO namespace IRI (`https://w3id.org/agsmo/ns#`) |
| `MEM` | RDFLib `Namespace` for AGSMO terms |

### Types / callables

| Name | Role |
|------|------|
| `SemanticMemory` | Primary graph memory API |
| `PlanSpec` | Declarative multi-step plan for scripted runs |
| `PlanRunResult` | Result of `run_scripted_plan` |
| `run_scripted_plan` | Offline plan executor (no LLM) |

### `SemanticMemory` — intended stable methods

| Area | Methods |
|------|---------|
| Lifecycle | `__init__(ontology_path=None, store_path=None, agent_id=...)`, `save`, `load`, `triple_count` |
| Episodes | `start_episode` |
| Write | `add_goal`, `add_constraint`, `add_action`, `add_outcome`, `set_goal_status` |
| Planning | `create_plan`, `get_plan_progress`, `next_open_subgoal`, `complete_subgoal`, `constraints_for`, `advance_plan_step` |
| Read | `query`, `get_active_goals`, `get_goal`, `recent_actions`, `explain_action`, `explain_goal`, `memory_summary` |

### Agent tools (JSON names)

Stable **tool names** for the LLM dispatcher (see `agent/tools.py`):

`create_plan`, `plan_progress`, `next_open_step`, `complete_subgoal`, `list_constraints`, `add_goal`, `list_active_goals`, `record_action`, `record_outcome`, `complete_goal`, `explain`, `sparql_query`, `memory_summary`

### CLI commands

`demo`, `plan-demo`, `chat`, `summary`  
(Additional commands may appear in minor releases.)

---

## Compatibility promises (best effort for 0.1.x)

1. **Do not rename or remove** root exports listed above without a CHANGELOG “Breaking” note and preferably a deprecation window.  
2. **Do not change** AGSMO namespace IRI without a major/minor bump and migration notes.  
3. **Additive** methods, optional kwargs with defaults, and new tool names are allowed in 0.1.x.  
4. **Graph instance data** remains AGSMO dual-edge oriented (writers emit both directions where inverses exist).  
5. **`SemanticMemory.query`** remains unrestricted SPARQL SELECT at the library API; the **agent tool** remains SELECT-only with a row cap.

---

## Not frozen (may change without major ceremony)

- Private methods (`_*`) and module layout under `memory/`, `agent/` internal helpers  
- Exact text of `explain_*` / `memory_summary` strings  
- Agent system prompt wording and `max_tool_rounds` default  
- Default model id / base URL for xAI  
- Turtle serialization formatting  
- Performance of full-graph save  

---

## Expected behaviour notes

| Topic | 0.1.x expectation |
|-------|-------------------|
| Default ontology | Path to vendored `agsmo.ttl` when available; prefer explicit `ontology_path` in apps |
| Unknown ids | Prefer `ValueError` on writes that reference missing goals/actions (see open hardening PRs) |
| Active goals | Prefer root goals for “what’s open?”; use plan APIs for subgoal steps |
| Viewer export | Graph Document 1.0 via export helpers when that feature is merged |

---

## Related docs

- [architecture.md](./architecture.md) — layers and limits  
- [planning.md](./planning.md) — plan APIs in depth  
- [ontology.md](./ontology.md) — AGSMO usage  
- [roadmap.md](./roadmap.md) — post-0.1 product path  
