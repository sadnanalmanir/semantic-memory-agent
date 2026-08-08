#!/usr/bin/env python3
"""Offline demo of SemanticMemory — no LLM API key required.

Shows: goals, subgoals, actions, outcomes, SPARQL, provenance, persistence.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Allow running as `python examples/demo.py` without install
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rich.console import Console
from rich.panel import Panel

from semantic_memory_agent.memory.semantic_memory import SemanticMemory

console = Console()


def run_offline_demo() -> None:
    ontology = ROOT / "ontology" / "agsmo.ttl"
    store = ROOT / "data" / "demo_memory.ttl"
    if store.exists():
        store.unlink()

    mem = SemanticMemory(ontology_path=ontology, store_path=store)
    episode = mem.start_episode("Offline demo: plan a research literature review")

    console.print(Panel.fit("[bold]Semantic Memory Agent — Offline Demo[/]"))

    # High-level goal with constraints
    goal_id = mem.add_goal(
        "Complete a literature review on agentic memory systems",
        constraints=[
            "Prefer peer-reviewed sources",
            "Finish within 2 hours of agent time",
        ],
        episode_id=episode,
    )
    console.print(f"\n[green]✓[/] Added goal: {goal_id}")

    # Decompose into subgoals
    sg1 = mem.add_goal(
        "Search recent papers on RDF memory for agents",
        parent_goal_id=goal_id,
        episode_id=episode,
    )
    sg2 = mem.add_goal(
        "Summarize key architectures and trade-offs",
        parent_goal_id=goal_id,
        episode_id=episode,
    )
    console.print(f"[green]✓[/] Subgoals: {sg1}, {sg2}")

    # Act on first subgoal
    a1 = mem.add_action(
        "Queried open indexes for 'semantic memory agents RDF'",
        goal_id=sg1,
        episode_id=episode,
        rationale="Need a seed set of papers before summarizing architectures",
    )
    mem.add_outcome(
        "Found 12 candidate papers; 5 highly relevant",
        action_id=a1,
        success=True,
    )
    mem.set_goal_status(sg1, "completed")
    console.print(f"[green]✓[/] Action {a1} + outcome; subgoal {sg1} completed")

    a2 = mem.add_action(
        "Drafted comparison table of vector vs RDF memory",
        goal_id=sg2,
        episode_id=episode,
        rationale="Trade-off table makes the literature review decision-ready",
    )
    mem.add_outcome("Draft table complete", action_id=a2, success=True)

    # Query active goals
    active = mem.get_active_goals()
    console.print("\n[bold]Active goals:[/]")
    for g in active:
        console.print(f"  • [{g['id']}] {g['description']} ({g['status']})")

    # SPARQL
    rows = mem.query(
        """
        PREFIX agsmo: <https://w3id.org/agsmo/ns#>
        SELECT ?desc ?success WHERE {
          ?o a agsmo:Outcome ;
             agsmo:description ?desc ;
             agsmo:success ?success .
        }
        """
    )
    console.print("\n[bold]SPARQL outcomes:[/]")
    for r in rows:
        console.print(f"  • {r['desc']} (success={r['success']})")

    # Explainability (markup=False so [status] brackets are not Rich tags)
    console.print("\n[bold]Why action?[/]")
    console.print(mem.explain_action(a1), markup=False)

    console.print("\n[bold]Goal progress:[/]")
    console.print(mem.explain_goal(goal_id), markup=False)

    path = mem.save()
    console.print(f"\n[bold]Persisted to[/] {path} ({mem.triple_count()} triples)")

    # Reload from disk — simulates a new session
    mem2 = SemanticMemory(ontology_path=ontology, store_path=path)
    console.print(
        f"[green]✓[/] Reloaded store: {len(mem2.get_active_goals())} active goals, "
        f"{mem2.triple_count()} triples"
    )
    console.print("\n" + mem2.memory_summary())
    console.print("\n[dim]Demo complete. Try: python -m semantic_memory_agent.cli chat[/]")


if __name__ == "__main__":
    run_offline_demo()
