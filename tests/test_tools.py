"""Tests for memory tool dispatcher (agent-facing API)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from semantic_memory_agent.agent.tools import run_memory_tool
from semantic_memory_agent.memory.semantic_memory import SemanticMemory

ROOT = Path(__file__).resolve().parents[1]
ONTOLOGY = ROOT / "ontology" / "agsmo.ttl"


@pytest.fixture
def mem(tmp_path: Path) -> SemanticMemory:
    return SemanticMemory(ontology_path=ONTOLOGY, store_path=tmp_path / "t.ttl")


def test_tool_add_goal_and_list(mem: SemanticMemory) -> None:
    raw = run_memory_tool(mem, "add_goal", {"description": "Tool goal"})
    data = json.loads(raw)
    assert "goal_id" in data
    listed = json.loads(run_memory_tool(mem, "list_active_goals", {}))
    assert any(g["id"] == data["goal_id"] for g in listed)


def test_tool_action_outcome_explain(mem: SemanticMemory) -> None:
    g = json.loads(run_memory_tool(mem, "add_goal", {"description": "Do X"}))
    a = json.loads(
        run_memory_tool(
            mem,
            "record_action",
            {
                "description": "Did step 1",
                "goal_id": g["goal_id"],
                "rationale": "First step toward X",
            },
        )
    )
    run_memory_tool(
        mem,
        "record_outcome",
        {"action_id": a["action_id"], "description": "ok", "success": True},
    )
    explanation = run_memory_tool(mem, "explain", {"action_id": a["action_id"]})
    assert "Did step 1" in explanation
    assert "First step" in explanation
