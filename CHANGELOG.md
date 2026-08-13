# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html)
while pre-1.0 (0.x may still refine APIs; prefer additive changes).

## Unreleased

### Changed

- **`get_active_goals(roots_only=True)`** by default — only root `Goal`s (not plan `SubGoal`s).
  Pass `roots_only=False` for the previous all-active behaviour.
- `memory_summary` / agent `list_active_goals` use root goals only

### Added

- **Strict ID checks** on write APIs:
  - Unknown goal / action / episode → `ValueError`
  - Duplicate goal / action / outcome id → `ValueError`
  - Invalid status string → `ValueError`
- Public constant `GOAL_STATUSES`

## [0.1.0] — 2026-08-08

First public release.

### Added

- **`SemanticMemory`** — RDF/OWL long-term memory (RDFLib): goals, subgoals, constraints, actions, outcomes, episodes
- **AGSMO 0.2** vocabulary vendored as [`ontology/agsmo.ttl`](ontology/agsmo.ttl)  
  Namespace `https://w3id.org/agsmo/ns#` (prefix `agsmo:`)
- **Dual-edge writes** for all AGSMO object links with inverses  
  (`hasSubGoal`/`subGoalOf`, `hasConstraint`/`constrains`, `achievedBy`/`achieves`,  
  `hasOutcome`/`outcomeOf`, `performedBy`/`performs`, `partOfEpisode`/`includes`)
- **PROV-O** dual-typing on agents, actions, and outcomes
- **Multi-step planning** — `create_plan`, progress, next open step, constraint inheritance, parent roll-up, `advance_plan_step`
- **Scripted planning** — `PlanSpec`, `PlanRunResult`, `run_scripted_plan` (no LLM required)
- **Explainability** — `explain_action`, `explain_goal`, `memory_summary`, SPARQL `query`
- **Optional tool-calling agent** — SpaceXAI / xAI via OpenAI-compatible client
- **CLI** — `demo`, `plan-demo`, `chat`, `summary`
- **Offline examples** — `examples/demo.py`, `examples/planning_demo.py`
- **Documentation** — architecture, planning, ontology guide, design decisions, roadmap
- **Tests** — memory, planning, tools, ontology structure
- **MIT** license and [CodeMeta](codemeta.json) 3.1 metadata

### Security

- Agent `sparql_query` tool: SELECT-only guard and result row cap

[0.1.0]: https://github.com/sadnanalmanir/semantic-memory-agent/releases/tag/v0.1.0
