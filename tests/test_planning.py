"""Tests for multi-step planning (M5): plans, progress, roll-up, scripted runner."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from semantic_memory_agent.agent.tools import run_memory_tool
from semantic_memory_agent.memory.semantic_memory import SemanticMemory
from semantic_memory_agent.planning import PlanSpec, run_scripted_plan

ROOT = Path(__file__).resolve().parents[1]
ONTOLOGY = ROOT / "ontology" / "agsmo.ttl"


@pytest.fixture
def mem(tmp_path: Path) -> SemanticMemory:
    return SemanticMemory(ontology_path=ONTOLOGY, store_path=tmp_path / "p.ttl")


def test_create_plan_ordered_subgoals(mem: SemanticMemory) -> None:
    plan = mem.create_plan(
        "Launch feature",
        ["Design API", "Implement", "Write tests"],
        constraints=["No new dependencies"],
    )
    assert plan["goal_id"]
    assert len(plan["subgoals"]) == 3
    assert plan["subgoals"][0]["description"] == "Design API"
    assert plan["subgoals"][0]["step_index"] == 0
    assert plan["subgoals"][2]["step_index"] == 2
    assert "No new dependencies" in plan["constraints"]

    progress = mem.get_plan_progress(plan["goal_id"])
    assert progress is not None
    assert progress["total"] == 3
    assert progress["completed"] == 0
    assert progress["next_subgoal"]["description"] == "Design API"
    assert progress["constraints"] == ["No new dependencies"]


def test_advance_and_roll_up(mem: SemanticMemory) -> None:
    plan = mem.create_plan(
        "Two-step job",
        ["Step A", "Step B"],
        constraints=["Stay offline"],
    )
    gid = plan["goal_id"]

    r1 = mem.advance_plan_step(
        gid,
        action_description="Did A",
        outcome_description="A ok",
        success=True,
    )
    assert r1["subgoal"]["description"] == "Step A"
    assert "Stay offline" in (r1.get("constraints_applied") or [])
    # Rationale auto-includes constraints when not provided
    explain = mem.explain_action(r1["action_id"])
    assert "Stay offline" in explain

    mid = mem.get_plan_progress(gid)
    assert mid is not None
    assert mid["completed"] == 1
    assert mid["next_subgoal"]["description"] == "Step B"
    assert mid["status"] == "active"

    r2 = mem.advance_plan_step(
        gid,
        action_description="Did B",
        outcome_description="B ok",
        success=True,
    )
    assert r2["subgoal"]["description"] == "Step B"
    final = mem.get_plan_progress(gid)
    assert final is not None
    assert final["completed"] == 2
    assert final["status"] == "completed"
    assert final["next_subgoal"] is None
    assert final["all_subgoals_done"] is True


def test_failure_roll_up(mem: SemanticMemory) -> None:
    plan = mem.create_plan("Fragile", ["Ok step", "Bad step"])
    gid = plan["goal_id"]
    mem.advance_plan_step(
        gid, action_description="ok", outcome_description="ok", success=True
    )
    mem.advance_plan_step(
        gid, action_description="boom", outcome_description="failed", success=False
    )
    final = mem.get_plan_progress(gid)
    assert final is not None
    assert final["status"] == "failed"
    assert final["failed"] == 1
    assert final["completed"] == 1


def test_constraints_inherited(mem: SemanticMemory) -> None:
    plan = mem.create_plan(
        "Parent",
        ["Child only"],
        constraints=["Prefer local tools", "Document decisions"],
    )
    child_id = plan["subgoals"][0]["id"]
    inherited = mem.constraints_for(child_id)
    assert "Prefer local tools" in inherited
    assert "Document decisions" in inherited


def test_scripted_plan_runner(mem: SemanticMemory) -> None:
    spec = PlanSpec(
        description="Scripted release",
        subgoals=["Build", "Test", "Document"],
        constraints=["Offline CI"],
    )

    def executor(sub: dict, constraints: list[str]) -> tuple[str, str, bool]:
        assert "Offline CI" in constraints
        return f"do {sub['description']}", f"done {sub['description']}", True

    result = run_scripted_plan(mem, spec, executor)
    assert result.success
    assert len(result.steps) == 3
    assert result.final_plan is not None
    assert result.final_plan["status"] == "completed"


def test_create_plan_validation(mem: SemanticMemory) -> None:
    with pytest.raises(ValueError):
        mem.create_plan("Empty steps", [])
    with pytest.raises(ValueError):
        mem.create_plan("  ", ["x"])


def test_tools_create_plan_and_progress(mem: SemanticMemory) -> None:
    eid = mem.start_episode("tool test episode")
    raw = run_memory_tool(
        mem,
        "create_plan",
        {
            "description": "Tool plan",
            "subgoals": ["One", "Two"],
            "constraints": ["Be brief"],
        },
        episode_id=eid,
    )
    plan = json.loads(raw)
    assert plan["goal_id"]
    progress = json.loads(
        run_memory_tool(mem, "plan_progress", {"goal_id": plan["goal_id"]})
    )
    assert progress["total"] == 2
    nxt = json.loads(run_memory_tool(mem, "next_open_step", {"goal_id": plan["goal_id"]}))
    assert nxt["next_subgoal"]["description"] == "One"

    done = json.loads(
        run_memory_tool(
            mem,
            "complete_subgoal",
            {"subgoal_id": nxt["next_subgoal"]["id"], "status": "completed"},
        )
    )
    assert done["subgoal_id"] == nxt["next_subgoal"]["id"]
    assert done["plan"]["completed"] == 1

    cons = json.loads(
        run_memory_tool(mem, "list_constraints", {"goal_id": nxt["next_subgoal"]["id"]})
    )
    assert "Be brief" in cons["constraints"]


def test_sparql_select_only_guard(mem: SemanticMemory) -> None:
    mem.add_goal("safe")
    bad = json.loads(
        run_memory_tool(
            mem,
            "sparql_query",
            {"query": "DELETE WHERE { ?s ?p ?o }"},
        )
    )
    assert "error" in bad

    ok = json.loads(
        run_memory_tool(
            mem,
            "sparql_query",
            {
                "query": """
                PREFIX agsmo: <https://w3id.org/agsmo/ns#>
                SELECT ?d WHERE { ?g a agsmo:Goal ; agsmo:description ?d }
                """
            },
        )
    )
    assert "rows" in ok
    assert ok["count"] >= 1


def test_memory_summary_includes_plans(mem: SemanticMemory) -> None:
    mem.create_plan("Summarize me", ["A", "B"], constraints=["C1"])
    summary = mem.memory_summary()
    assert "Active plans" in summary
    assert "Summarize me" in summary
