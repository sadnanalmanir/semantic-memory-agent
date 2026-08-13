"""Graph Document 1.0 export for semantic-memory-viewer."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from semantic_memory_agent import (
    GRAPH_DOCUMENT_SCHEMA_VERSION,
    SemanticMemory,
    graph_to_document,
)
from semantic_memory_agent.graph_export import uri_to_id
from semantic_memory_agent.memory.semantic_memory import MEM

ROOT = Path(__file__).resolve().parents[1]
ONTOLOGY = ROOT / "ontology" / "agsmo.ttl"


@pytest.fixture
def mem(tmp_path: Path) -> SemanticMemory:
    return SemanticMemory(ontology_path=ONTOLOGY, store_path=tmp_path / "m.ttl")


def test_export_schema_and_dual_edges(mem: SemanticMemory) -> None:
    eid = mem.start_episode("export episode")
    root = mem.add_goal("Root plan", constraints=["Stay offline"], episode_id=eid)
    step = mem.add_goal("Step zero", parent_goal_id=root, episode_id=eid)
    # stepIndex is set by create_plan; set manually for add_goal path
    from rdflib import Literal
    from rdflib.namespace import XSD

    mem.graph.add(
        (MEM[f"goal/{step}"], MEM.stepIndex, Literal(0, datatype=XSD.integer))
    )
    aid = mem.add_action("Did work", goal_id=step, episode_id=eid, rationale="because")
    mem.add_outcome("ok", action_id=aid, success=True)

    doc = mem.export_graph_document(title="Test export", source="test")
    assert doc["schemaVersion"] == GRAPH_DOCUMENT_SCHEMA_VERSION
    assert doc["schemaVersion"] == "1.0"
    assert doc["ontology"]["namespace"].endswith("agsmo/ns#")
    assert doc["ontology"]["profile"] == "agsmo-0.2"
    assert doc["meta"]["title"] == "Test export"
    assert "exportedAt" in doc["meta"]

    kinds = {n["id"]: n["kinds"] for n in doc["nodes"]}
    assert any("Goal" in k and "SubGoal" not in k for k in kinds.values()) or any(
        n["kinds"] == ["Goal"] for n in doc["nodes"]
    )
    sub = next(n for n in doc["nodes"] if "SubGoal" in n["kinds"])
    assert sub["summary"]["stepIndex"] == 0
    action = next(n for n in doc["nodes"] if "Action" in n["kinds"])
    assert "because" in (action.get("summary") or {}).get("rationale", "")
    assert action["attributes"]["rationale"] == "because"

    preds = {(e["predicate"], e.get("role")) for e in doc["edges"]}
    assert ("hasSubGoal", "primary") in preds
    assert ("subGoalOf", "inverse") in preds
    assert ("hasConstraint", "primary") in preds
    assert ("constrains", "inverse") in preds
    assert ("achievedBy", "primary") in preds
    assert ("achieves", "inverse") in preds
    assert ("hasOutcome", "primary") in preds
    assert ("outcomeOf", "inverse") in preds
    assert ("performedBy", "primary") in preds
    assert ("performs", "inverse") in preds
    assert ("partOfEpisode", "primary") in preds
    assert ("includes", "inverse") in preds

    # All edge endpoints are node ids
    node_ids = {n["id"] for n in doc["nodes"]}
    for e in doc["edges"]:
        assert e["source"] in node_ids
        assert e["target"] in node_ids

    groups = doc.get("groups") or []
    assert groups
    assert groups[0]["kind"] == "Episode"
    assert any(uri_to_id(MEM[f"goal/{root}"]) in groups[0]["memberIds"] for _ in [0])


def test_save_graph_document_roundtrip(mem: SemanticMemory, tmp_path: Path) -> None:
    mem.create_plan("Ship", ["Design", "Build"], constraints=["Offline"])
    out = tmp_path / "plan.graph.json"
    path = mem.save_graph_document(out, title="Plan")
    assert path == out
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["schemaVersion"] == "1.0"
    assert len(data["nodes"]) >= 3
    # re-parse via helper
    again = graph_to_document(mem.graph, title="x")
    assert len(again["edges"]) == len(data["edges"])


def test_create_plan_export_has_ordered_subgoals(mem: SemanticMemory) -> None:
    plan = mem.create_plan("P", ["A", "B", "C"])
    doc = mem.export_graph_document()
    steps = [
        n
        for n in doc["nodes"]
        if "SubGoal" in n["kinds"] and n.get("summary", {}).get("stepIndex") is not None
    ]
    idxs = sorted(n["summary"]["stepIndex"] for n in steps)
    assert idxs == [0, 1, 2]
    assert any(plan["goal_id"] in n["id"] for n in doc["nodes"])
    primary_subs = [
        e
        for e in doc["edges"]
        if e["predicate"] == "hasSubGoal" and e.get("role") == "primary"
    ]
    assert len(primary_subs) == 3
