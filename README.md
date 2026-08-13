# Semantic Memory Agent

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![Version](https://img.shields.io/badge/version-0.1.0-green.svg)](CHANGELOG.md)

Long-term **agent memory as an RDF/OWL knowledge graph**: goals, actions, outcomes, and constraints you can query with SPARQL and explain with provenance.

Most agents retain chat transcripts or embeddings. This library adds a third layer—**structured semantic memory**—so planning and “why did you do X?” are grounded in a graph, not only model recall.

| Capability | Detail |
|------------|--------|
| Structured memory | Goals, subgoals, constraints, actions, outcomes as RDF resources |
| Multi-step planning | Ordered goal trees with progress, roll-up, and constraints |
| Provenance | PROV-O alignment; rationales on actions |
| Dual-edge AGSMO | Instance graphs write both directions of every inverse pair |
| Persistence | Turtle store across sessions |
| Optional agent | Tool-calling loop (SpaceXAI / xAI); offline demos without an API key |

**Ontology:** [AGSMO](https://github.com/sadnanalmanir/agsmo) (Agent Semantic Memory Ontology) — `https://w3id.org/agsmo/ns#`  
Not [ASMO](https://ocdo.github.io/asmo/) (materials science).

## Documentation

| Document | Description |
|----------|-------------|
| **[docs/README.md](docs/README.md)** | Documentation index |
| [docs/architecture.md](docs/architecture.md) | Layers, packages, data model, limits |
| [docs/planning.md](docs/planning.md) | Multi-step planning API and agent protocol |
| [docs/ontology.md](docs/ontology.md) | AGSMO vocabulary as used by this library |
| [docs/design-decisions.md](docs/design-decisions.md) | Design decisions and trade-offs |
| [docs/roadmap.md](docs/roadmap.md) | Product roadmap (library → scale) |
| [CHANGELOG.md](CHANGELOG.md) | Release history |

## Requirements

- Python **3.11+**
- Runtime: RDFLib, OpenAI SDK (agent), python-dotenv, Rich

The memory layer is pure RDFLib and runs **offline**. LLM features need `XAI_API_KEY` ([console.x.ai](https://console.x.ai)).

## Install

```bash
git clone https://github.com/sadnanalmanir/semantic-memory-agent.git
cd semantic-memory-agent
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

## Quick start

### Offline demos (no API key)

```bash
python examples/demo.py
python examples/planning_demo.py
# or
python -m semantic_memory_agent.cli demo
python -m semantic_memory_agent.cli plan-demo
```

### Tests

```bash
pytest -q
```

### Export for the graph viewer

Produce [Graph Document 1.0](https://github.com/sadnanalmanir/semantic-memory-viewer/blob/main/docs/CONTRACT.md) JSON for [semantic-memory-viewer](https://github.com/sadnanalmanir/semantic-memory-viewer):

```bash
python -m semantic_memory_agent.cli export-graph --store data/memory.ttl -o data/memory.graph.json
```

```python
from semantic_memory_agent import SemanticMemory

mem = SemanticMemory(ontology_path="ontology/agsmo.ttl", store_path="data/memory.ttl")
mem.save_graph_document("data/memory.graph.json", title="My session")
```

Then open the JSON in the viewer (Open JSON).

### Interactive agent

```bash
cp .env.example .env   # set XAI_API_KEY=...
python -m semantic_memory_agent.cli chat
```

Chat helpers: `memory`, `plan <goal_id>`, `why <action_id>`. Default store: `data/memory.ttl`.

## Core API

```python
from semantic_memory_agent import SemanticMemory

mem = SemanticMemory(
    ontology_path="ontology/agsmo.ttl",
    store_path="data/memory.ttl",
)

goal = mem.add_goal("Ship the MVP", constraints=["Prefer local tools"])
sub = mem.add_goal("Write SemanticMemory class", parent_goal_id=goal)
act = mem.add_action(
    "Implemented RDFLib store",
    goal_id=sub,
    rationale="RDF gives queryable structure over plain logs",
)
mem.add_outcome("Class + tests green", action_id=act, success=True)
mem.set_goal_status(sub, "completed")

print(mem.get_active_goals())
print(mem.explain_action(act))
print(mem.query("""
  PREFIX agsmo: <https://w3id.org/agsmo/ns#>
  SELECT ?d WHERE {
    ?g a agsmo:Goal ; agsmo:description ?d ; agsmo:status "active" .
  }
"""))
mem.save()
```

### Multi-step plans

```python
from semantic_memory_agent import SemanticMemory, PlanSpec, run_scripted_plan

mem = SemanticMemory(ontology_path="ontology/agsmo.ttl", store_path="data/memory.ttl")

plan = mem.create_plan(
    "Ship the MVP",
    subgoals=["Design API", "Implement core", "Write tests"],
    constraints=["Prefer local tools", "Keep the public API small"],
)
print(mem.get_plan_progress(plan["goal_id"]))

result = run_scripted_plan(
    mem,
    PlanSpec(
        description="Release checklist",
        subgoals=["Tag version", "Update changelog"],
        constraints=["Offline CI"],
    ),
    executor=lambda sub, cons: (f"do {sub['description']}", "ok", True),
)
assert result.success
```

Full planning reference: [docs/planning.md](docs/planning.md).

## Project layout

```
semantic-memory-agent/
├── README.md                 # Install & quick start
├── CHANGELOG.md
├── LICENSE                   # MIT
├── codemeta.json
├── pyproject.toml
├── ontology/agsmo.ttl        # Vendored AGSMO (canonical: sadnanalmanir/agsmo)
├── docs/                     # Architecture, planning, ontology, decisions, roadmap
├── src/semantic_memory_agent/
│   ├── memory/               # SemanticMemory (graph API)
│   ├── planning.py           # Scripted multi-step runner
│   ├── agent/                # Optional LLM tool loop
│   └── cli.py
├── examples/
├── tests/
└── data/                     # Runtime Turtle stores (gitignored)
```

## Status

| Area | Status |
|------|--------|
| Memory API (goals, actions, outcomes, SPARQL, explain) | Stable for 0.1.x use |
| Multi-step planning with constraints | Included |
| AGSMO dual-edge instance writes | Included (vendored AGSMO 0.2) |
| Offline demos & tests | Included |
| Hybrid vector + RDF memory | Planned ([roadmap](docs/roadmap.md)) |
| Multi-user HTTP API | Planned ([roadmap](docs/roadmap.md)) |

Guiding principle: **library-first** and planning correctness before multi-tenant infrastructure.

## Ontology (AGSMO)

| Item | Value |
|------|--------|
| Name | Agent Semantic Memory Ontology (AGSMO) |
| Namespace | `https://w3id.org/agsmo/ns#` |
| Vendored ontology version | 0.2.0 (dual-edge writer contract) |
| Prefix | `agsmo` |
| Vendored file | [`ontology/agsmo.ttl`](ontology/agsmo.ttl) |
| Canonical project | [sadnanalmanir/agsmo](https://github.com/sadnanalmanir/agsmo) |
| Docs site | [sadnanalmanir.github.io/agsmo](https://sadnanalmanir.github.io/agsmo/) |

Python exports: `ONTOLOGY_NS`, `MEM` (namespace alias). Details: [docs/ontology.md](docs/ontology.md).

## License & citation

- **License:** [MIT](LICENSE)
- **CodeMeta:** [`codemeta.json`](codemeta.json)

```bibtex
@software{semantic_memory_agent_2026,
  author = {Al Manir, Sadnan},
  title  = {Semantic Memory Agent},
  year   = {2026},
  version = {0.1.0},
  url    = {https://github.com/sadnanalmanir/semantic-memory-agent}
}
```

## Related

- [AGSMO](https://github.com/sadnanalmanir/agsmo) — ontology, SHACL, tutorials, WIDOCO/LODE documentation
