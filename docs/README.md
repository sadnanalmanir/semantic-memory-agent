# Documentation

Technical documentation for **semantic-memory-agent**: long-term agent memory as an RDF/OWL knowledge graph, multi-step planning, and optional LLM tool use.

The root [README](../README.md) covers install, demos, and a short API sample. This directory covers design, vocabulary, planning, decisions, and roadmap.

## Document map

| Document | Audience | Contents |
|----------|----------|----------|
| [architecture.md](./architecture.md) | Integrators, reviewers | Layers, packages, data model, runtime flows, limits |
| [planning.md](./planning.md) | Application developers | Multi-step planning API, tools, roll-up rules, agent protocol |
| [ontology.md](./ontology.md) | Ontology / KG users | AGSMO 0.1.0 as used here; vendoring; migration; SHACL/examples pointers |
| [design-decisions.md](./design-decisions.md) | Maintainers, design review | Numbered decisions (context, choice, trade-offs) |
| [roadmap.md](./roadmap.md) | Product / planning | Phased path from library to multi-user scale |

## Suggested reading order

1. **[architecture.md](./architecture.md)** — how the system is layered  
2. **[planning.md](./planning.md)** — how multi-step work is modeled and automated  
3. **[ontology.md](./ontology.md)** — formal vocabulary and namespace  
4. **[design-decisions.md](./design-decisions.md)** — why (read in order: D1 → Dn)  
5. **[roadmap.md](./roadmap.md)** — what is intentionally deferred  

| Role | Start here |
|------|------------|
| New contributor | architecture → planning |
| Embedding the library in an app | planning + architecture (boundaries) |
| Ontology / SPARQL work | ontology (+ [agsmo](https://github.com/sadnanalmanir/agsmo)) |
| Design review | design-decisions (sequential) |
| Product / scale planning | roadmap |

## Project references

| Resource | Location |
|----------|----------|
| Install & demos | [../README.md](../README.md) |
| Vendored ontology | [../ontology/agsmo.ttl](../ontology/agsmo.ttl) |
| Canonical AGSMO | [github.com/sadnanalmanir/agsmo](https://github.com/sadnanalmanir/agsmo) |
| AGSMO docs site | [sadnanalmanir.github.io/agsmo](https://sadnanalmanir.github.io/agsmo/) |
| Changelog | [../CHANGELOG.md](../CHANGELOG.md) |
| License | [../LICENSE](../LICENSE) (MIT) |
| CodeMeta | [../codemeta.json](../codemeta.json) |
| Public Python API | `SemanticMemory`, `PlanSpec`, `PlanRunResult`, `run_scripted_plan` |

## Conventions

1. **Behavior is documented here** — not only in code comments.  
2. **Decisions record trade-offs** — what we rejected and why.  
3. **Library-first** — this is an embeddable package; hosted multi-tenant product is roadmap only.  
4. **Offline truth** — memory and planning are fully usable without an LLM API key.  
5. **Vocabulary name** — **AGSMO** (Agent Semantic Memory Ontology). Not ASMO (materials science).
