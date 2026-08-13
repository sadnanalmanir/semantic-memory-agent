# Ontology (AGSMO) — library guide

This document describes how **semantic-memory-agent** uses the
**Agent Semantic Memory Ontology (AGSMO)**. The ontology is maintained in a
separate project; this library **vendors** a copy for offline use.

| Item | Value |
|------|--------|
| **Name** | Agent Semantic Memory Ontology (AGSMO) |
| **Namespace IRI** | `https://w3id.org/agsmo/ns#` |
| **Version IRI** | `https://w3id.org/agsmo/ns/0.2#` |
| **Ontology version** | **0.2.0** (independent of this library’s package version **0.1.0**) |
| **Prefix** | `agsmo` |
| **Alignment** | [W3C PROV-O](https://www.w3.org/TR/prov-o/) |
| **Vendored file (package / wheel)** | [`src/semantic_memory_agent/ontology/agsmo.ttl`](../src/semantic_memory_agent/ontology/agsmo.ttl) |
| **Repo mirror (docs)** | [`ontology/agsmo.ttl`](../ontology/agsmo.ttl) |
| **Canonical repository** | [github.com/sadnanalmanir/agsmo](https://github.com/sadnanalmanir/agsmo) |
| **HTML docs (WIDOCO/LODE)** | [sadnanalmanir.github.io/agsmo](https://sadnanalmanir.github.io/agsmo/) |
| **License (ontology)** | MIT (see AGSMO repo) |

**Naming:** **AGSMO** is not **[ASMO](https://ocdo.github.io/asmo/)** (Atomistic Simulation Methods Ontology). Do not abbreviate this work as ASMO.

### Library vs ontology project

| Concern | Where it lives |
|---------|----------------|
| OWL vocabulary, term annotations, version IRI | [agsmo](https://github.com/sadnanalmanir/agsmo) (`ontology/agsmo.ttl`) |
| Progressive examples, SPARQL tutorial queries | `agsmo/examples/` |
| Mermaid diagrams | `agsmo/examples/diagrams/` |
| SHACL shapes (instance validation) | `agsmo/shapes/agsmo-shapes.ttl` |
| Bad vs good anti-patterns | `agsmo/examples/anti-patterns/` |
| Python write/read API that emits AGSMO instance data | **This library** (`SemanticMemory`) |
| Copy used at runtime | Packaged: `semantic_memory_agent/ontology/agsmo.ttl` (wheel); mirror at repo `ontology/` |

Python constants:

- `semantic_memory_agent.ONTOLOGY_NS` → `"https://w3id.org/agsmo/ns#"`
- `semantic_memory_agent.MEM` → RDFLib `Namespace` for AGSMO (historical name; SPARQL prefix is **`agsmo:`**)

The graph binds both `agsmo` and `mem` as prefixes for the same namespace; prefer **`agsmo:`** in new SPARQL and documentation.

---

## 1. Design principles (as used here)

1. **Offline load** — RDFLib parses vendored Turtle; `owl:imports` of PROV-O is declarative (not auto-fetched).
2. **Small vocabulary** — few classes; extend via AGSMO version bumps, then re-vendor.
3. **Plans are goal trees** — no `agsmo:Plan` class ([design-decisions.md](./design-decisions.md) D4): root `agsmo:Goal` + ordered `agsmo:SubGoal` (`agsmo:stepIndex`).
4. **Explainability** — `agsmo:rationale` on actions; outcomes + PROV dual-typing support “why?”.
5. **Status as strings** — API stores `agsmo:status` as `xsd:string`: `active` | `completed` | `failed` | `abandoned`. Ontology individuals (`agsmo:statusActive`, …) document the controlled set; they are not required as types on every goal.
6. **Dual edges (AGSMO 0.2)** — every object link is written **both directions**. RDFLib does not materialize `owl:inverseOf`.

---

## 2. Class hierarchy

```
agsmo:MemoryEntity
├── agsmo:Goal
│   └── agsmo:SubGoal
├── agsmo:Constraint
├── agsmo:Action          ⊑ prov:Activity
├── agsmo:Outcome         ⊑ prov:Entity
└── agsmo:Episode

agsmo:Agent               ⊑ prov:Agent   (disjoint with MemoryEntity)

agsmo:GoalStatus          ⊑ skos:Concept
  ├── agsmo:statusActive
  ├── agsmo:statusCompleted
  ├── agsmo:statusFailed
  └── agsmo:statusAbandoned
```

| Class | Role in the library |
|-------|---------------------|
| `agsmo:MemoryEntity` | Abstract root for graph-stored memory items |
| `agsmo:Goal` | Objective; root of a multi-step plan when it has subgoals |
| `agsmo:SubGoal` | Child goal; ordered with `agsmo:stepIndex` in plans |
| `agsmo:Constraint` | Rule/limit, usually on the root plan goal |
| `agsmo:Action` | What was done; library also types as `prov:Activity` |
| `agsmo:Outcome` | Result of an action; library also types as `prov:Entity` |
| `agsmo:Episode` | Session / coherent work window |
| `agsmo:Agent` | Who acted; library dual-types with `prov:Agent` where relevant |
| `agsmo:GoalStatus` | Documented status concepts (documentation individuals) |

---

## 3. Properties

### Object properties (dual edges — library always writes both)

| Forward | Inverse | Domain → Range (forward) | Library writes |
|---------|---------|--------------------------|----------------|
| `hasSubGoal` | `subGoalOf` | Goal → Goal | Parent link in `add_goal` |
| `hasConstraint` | `constrains` | Goal → Constraint | `add_constraint` |
| `achievedBy` | `achieves` | Goal → Action | `add_action(goal_id=…)` |
| `hasOutcome` | `outcomeOf` | Action → Outcome | `add_outcome` |
| `performedBy` | `performs` | Action → Agent | `add_action` |
| `partOfEpisode` | `includes` | Goal/Action → Episode | `_link_episode` |

`performedBy` is also `rdfs:subPropertyOf prov:wasAssociatedWith`.

### Datatype properties

| Property | Domain | Range | Notes |
|----------|--------|-------|-------|
| `agsmo:description` | MemoryEntity ∪ Agent | `xsd:string` | Human text |
| `agsmo:timestamp` | MemoryEntity ∪ Agent | `xsd:dateTime` | UTC (library writes ISO-8601) |
| `agsmo:status` | Goal | `xsd:string` | `active` \| `completed` \| `failed` \| `abandoned` |
| `agsmo:success` | Outcome | `xsd:boolean` | |
| `agsmo:stepIndex` | Goal | `xsd:integer` | Functional; plan order (0-based) |
| `agsmo:rationale` | Action | `xsd:string` | Why the action was chosen |

### PROV-O assertions written by the library

In addition to AGSMO types, `SemanticMemory` typically asserts:

```text
Agent   a agsmo:Agent , prov:Agent .
Action  a agsmo:Action , prov:Activity ;  prov:wasAssociatedWith Agent .
Outcome a agsmo:Outcome , prov:Entity ;   prov:wasGeneratedBy Action .
```

Term-level definitions, `skos:example`, and `vann:example` snippets live in the OWL file and in the [AGSMO HTML docs](https://sadnanalmanir.github.io/agsmo/).

---

## 4. Multi-step plan shape

```
agsmo:Goal  (root plan)
  agsmo:description, agsmo:status, agsmo:timestamp
  agsmo:hasConstraint → agsmo:Constraint*
  agsmo:hasSubGoal → agsmo:SubGoal  (agsmo:stepIndex = 0)
       agsmo:achievedBy → agsmo:Action → agsmo:hasOutcome → agsmo:Outcome
  agsmo:hasSubGoal → agsmo:SubGoal  (agsmo:stepIndex = 1)
       ...
```

Python API that writes this shape: [planning.md](./planning.md).

Worked instance graphs and diagrams (canonical repo, not vendored here):

| Resource | Location in AGSMO |
|----------|-------------------|
| Progressive examples 01–05 | `examples/0N_*.ttl` |
| Full literature-review graph | `examples/04_literature_review_full.ttl` |
| Tutorial SPARQL | `examples/queries.sparql` |
| Mermaid diagrams | `examples/diagrams/` |
| Anti-patterns (bad vs good) | `examples/anti-patterns/` |

---

## 5. SPARQL

Always declare the formal namespace:

```sparql
PREFIX agsmo: <https://w3id.org/agsmo/ns#>
PREFIX prov:  <http://www.w3.org/ns/prov#>

SELECT ?desc WHERE {
  ?g a agsmo:Goal ;
     agsmo:description ?desc ;
     agsmo:status "active" .
}
```

The agent tool `sparql_query` accepts SELECT-style queries only (see [architecture.md](./architecture.md) safety notes). More tutorial queries: [agsmo/examples/queries.sparql](https://github.com/sadnanalmanir/agsmo/blob/main/examples/queries.sparql).

---

## 6. Namespace migration

| Historical namespace | Status |
|----------------------|--------|
| `http://example.org/agent-memory#` | Pre-formal (v0.1 era) — regenerate stores |
| `https://w3id.org/semantic-memory-agent/ns#` | Intermediate formal name (superseded) — regenerate or rewrite IRIs |
| **`https://w3id.org/agsmo/ns#`** | **Current** (library 0.1.0+) |

| Old modelling habit | Current |
|---------------------|---------|
| Rationale only on `rdfs:comment` | Prefer `agsmo:rationale` (library still *reads* legacy `rdfs:comment`) |

Gitignored `data/*.ttl` demo stores are disposable: delete and re-run demos after a namespace change.

---

## 7. Versioning

| Artifact | Versioning |
|----------|------------|
| AGSMO ontology | `owl:versionInfo` / `owl:versionIRI` in `agsmo.ttl` (currently **0.2.0** / `…/ns/0.2#`) |
| This library package | `pyproject.toml` / `__version__` (currently **0.1.0**; dual-edge writes track AGSMO 0.2) |

| Ontology change | Expected impact |
|-----------------|-----------------|
| New optional class/property | AGSMO minor; re-vendor; library may ignore until APIs use it |
| Rename / remove / change domain meaning | AGSMO major; library release with migration notes |
| Annotation-only edits | Patch; re-vendor when convenient |

**How to refresh the vendored copy** (from a sibling checkout of AGSMO):

```bash
cp ../agsmo/ontology/agsmo.ttl src/semantic_memory_agent/ontology/agsmo.ttl
cp src/semantic_memory_agent/ontology/agsmo.ttl ontology/agsmo.ttl
# then run: pytest tests/test_resources.py tests/test_ontology.py -q
```

---

## 8. Validation

### In this library

```bash
# Parse + structural tests (classes, properties, PROV, namespace)
pytest tests/test_ontology.py -q
```

```bash
python -c "
from rdflib import Graph
from rdflib.namespace import OWL, RDF
g = Graph()
g.parse('ontology/agsmo.ttl', format='turtle')
print('triples', len(g))
print('ontology', list(g.subjects(RDF.type, OWL.Ontology)))
"
```

### In the AGSMO project (richer)

| Check | Location |
|-------|----------|
| SHACL node shapes (first cut) | [`shapes/agsmo-shapes.ttl`](https://github.com/sadnanalmanir/agsmo/blob/main/shapes/agsmo-shapes.ttl) |
| Example + SPARQL story tests | `agsmo/tests/` |
| Anti-pattern pairs | `agsmo/examples/anti-patterns/` |

This library does **not** bundle SHACL or run pyshacl in CI; treat AGSMO’s shapes as the contract for “good” instance graphs when you need structural validation.

Optional: open `ontology/agsmo.ttl` in [Protégé](https://protege.stanford.edu/).

---

## 9. Permanent identifiers (w3id)

| IRI | Role |
|-----|------|
| `https://w3id.org/agsmo/ns#` | Namespace |
| `https://w3id.org/agsmo/ns/0.1#` | Version IRI |

Redirects are claimed via [perma-id/w3id.org](https://github.com/perma-id/w3id.org) (see AGSMO docs). Until redirects resolve, the IRIs remain valid as URI namespaces; the **authoritative document** for this library is the vendored Turtle file, and the **canonical source** is the AGSMO repository.

---

## Related

| Doc | Role |
|-----|------|
| [architecture.md](./architecture.md) | System layers and data model |
| [planning.md](./planning.md) | How plans are written as goal trees |
| [design-decisions.md](./design-decisions.md) | D4 plan-as-goal-tree; D11 AGSMO split |
| [roadmap.md](./roadmap.md) | When to deepen hybrid memory / multi-user |
| [AGSMO README](https://github.com/sadnanalmanir/agsmo) | Ontology project entry point |
