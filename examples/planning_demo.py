#!/usr/bin/env python3
"""Offline multi-step planning demo — no LLM API key required.

Shows M5: create_plan → ordered subgoals + constraints → advance steps →
provenance / roll-up when the plan completes.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rich.console import Console
from rich.panel import Panel

from semantic_memory_agent.memory.semantic_memory import SemanticMemory
from semantic_memory_agent.planning import PlanSpec, run_scripted_plan

console = Console()


def run_planning_demo() -> None:
    ontology = ROOT / "ontology" / "agsmo.ttl"
    store = ROOT / "data" / "plan_demo_memory.ttl"
    if store.exists():
        store.unlink()

    mem = SemanticMemory(ontology_path=ontology, store_path=store)
    console.print(Panel.fit("[bold]Semantic Memory Agent — Multi-Step Planning Demo[/]"))

    spec = PlanSpec(
        description="Ship a minimal semantic-memory library release",
        constraints=[
            "Stay offline-capable (no paid APIs in CI)",
            "Keep public API small and documented",
        ],
        subgoals=[
            "Write core memory API and tests",
            "Add planning helpers and tool schemas",
            "Publish offline demos and README milestones",
        ],
    )

    def executor(subgoal: dict, constraints: list[str]) -> tuple[str, str, bool]:
        desc = subgoal["description"]
        action = f"Worked on: {desc}"
        outcome = f"Finished: {desc}"
        # Constraints shape the rationale inside advance_plan_step when none given;
        # here we still return explicit action/outcome text.
        console.print(f"\n[cyan]→ Step[/] [{subgoal['id']}] {desc}")
        if constraints:
            console.print(f"  [dim]constraints: {'; '.join(constraints)}[/]")
        return action, outcome, True

    result = run_scripted_plan(mem, spec, executor)
    console.print(f"\n[green]✓[/] Plan goal id: {result.goal_id}")
    console.print(f"[green]✓[/] Steps executed: {len(result.steps)}")
    console.print(f"[green]✓[/] Plan success: {result.success}")

    final = result.final_plan
    assert final is not None
    console.print(
        f"\n[bold]Progress:[/] {final['completed']}/{final['total']} "
        f"({final['percent']}%) status={final['status']}"
    )
    for sg in final["subgoals"]:
        console.print(f"  • [{sg['status']}] {sg['description']} ({sg['id']})")

    # Provenance: explain first action
    first_action = result.steps[0]["action_id"]
    console.print("\n[bold]Why first action?[/]")
    console.print(mem.explain_action(first_action), markup=False)

    console.print("\n[bold]Root goal explain:[/]")
    console.print(mem.explain_goal(result.goal_id), markup=False)

    console.print("\n" + mem.memory_summary())
    path = mem.save()
    console.print(f"\n[bold]Persisted to[/] {path} ({mem.triple_count()} triples)")
    console.print(
        "\n[dim]Try interactive planning with an API key:[/] "
        "python -m semantic_memory_agent.cli chat"
    )


if __name__ == "__main__":
    run_planning_demo()
