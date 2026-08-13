"""ID validation and get_active_goals(roots_only=...)."""

from __future__ import annotations

from pathlib import Path

import pytest

from semantic_memory_agent import GOAL_STATUSES, SemanticMemory

ROOT = Path(__file__).resolve().parents[1]
ONTOLOGY = ROOT / "ontology" / "agsmo.ttl"


@pytest.fixture
def mem(tmp_path: Path) -> SemanticMemory:
    return SemanticMemory(ontology_path=ONTOLOGY, store_path=tmp_path / "m.ttl")


def test_unknown_parent_goal_raises(mem: SemanticMemory) -> None:
    with pytest.raises(ValueError, match="Unknown goal id"):
        mem.add_goal("child", parent_goal_id="no-such-parent")


def test_unknown_action_outcome_raises(mem: SemanticMemory) -> None:
    with pytest.raises(ValueError, match="Unknown action id"):
        mem.add_outcome("x", action_id="missing-action")


def test_set_status_unknown_goal_raises(mem: SemanticMemory) -> None:
    with pytest.raises(ValueError, match="Unknown goal id"):
        mem.set_goal_status("ghost", "completed")


def test_invalid_status_raises(mem: SemanticMemory) -> None:
    gid = mem.add_goal("g")
    with pytest.raises(ValueError, match="Invalid goal status"):
        mem.set_goal_status(gid, "done")
    assert "active" in GOAL_STATUSES


def test_duplicate_goal_id_raises(mem: SemanticMemory) -> None:
    mem.add_goal("first", goal_id="fixed-id")
    with pytest.raises(ValueError, match="already exists"):
        mem.add_goal("second", goal_id="fixed-id")


def test_unknown_episode_raises(mem: SemanticMemory) -> None:
    with pytest.raises(ValueError, match="Unknown episode id"):
        mem.add_goal("g", episode_id="no-episode")


def test_action_requires_existing_goal(mem: SemanticMemory) -> None:
    with pytest.raises(ValueError, match="Unknown goal id"):
        mem.add_action("act", goal_id="missing")


def test_complete_subgoal_unknown_raises(mem: SemanticMemory) -> None:
    with pytest.raises(ValueError, match="Unknown goal id"):
        mem.complete_subgoal("nope")


def test_active_goals_roots_only_default(mem: SemanticMemory) -> None:
    plan = mem.create_plan("Root", ["Step A", "Step B"])
    active_roots = mem.get_active_goals()
    assert len(active_roots) == 1
    assert active_roots[0]["id"] == plan["goal_id"]

    active_all = mem.get_active_goals(roots_only=False)
    assert len(active_all) == 3  # root + 2 subgoals


def test_memory_summary_lists_root_plans(mem: SemanticMemory) -> None:
    mem.create_plan("Ship", ["Design", "Build"])
    text = mem.memory_summary()
    assert "Ship" in text
    assert "Active plans" in text
