"""Tests for SemanticMemory (RDF graph ops, SPARQL, persistence, explain)."""

from __future__ import annotations

from pathlib import Path

import pytest

from semantic_memory_agent.memory.semantic_memory import SemanticMemory

ROOT = Path(__file__).resolve().parents[1]
ONTOLOGY = ROOT / "ontology" / "agsmo.ttl"


@pytest.fixture
def mem(tmp_path: Path) -> SemanticMemory:
    store = tmp_path / "memory.ttl"
    return SemanticMemory(ontology_path=ONTOLOGY, store_path=store)


def test_add_goal_and_active_list(mem: SemanticMemory) -> None:
    gid = mem.add_goal("Ship MVP", constraints=["No paid APIs in CI"])
    active = mem.get_active_goals()
    assert any(g["id"] == gid for g in active)
    assert any("Ship MVP" in g["description"] for g in active)


def test_subgoal_and_get_goal(mem: SemanticMemory) -> None:
    parent = mem.add_goal("Write paper")
    child = mem.add_goal("Draft intro", parent_goal_id=parent)
    detail = mem.get_goal(parent)
    assert detail is not None
    assert detail["description"] == "Write paper"
    assert any(s["id"] == child for s in detail["subgoals"])
    assert "No paid" not in " ".join(detail["constraints"])  # no constraint on parent
    parent2 = mem.add_goal("With rule", constraints=["cite sources"])
    d2 = mem.get_goal(parent2)
    assert d2 is not None
    assert "cite sources" in d2["constraints"]


def test_action_outcome_and_status(mem: SemanticMemory) -> None:
    gid = mem.add_goal("Run experiments")
    aid = mem.add_action(
        "Trained baseline model",
        goal_id=gid,
        rationale="Need a baseline before ablations",
    )
    oid = mem.add_outcome("Baseline F1=0.72", action_id=aid, success=True)
    assert oid
    mem.set_goal_status(gid, "completed")
    detail = mem.get_goal(gid)
    assert detail is not None
    assert detail["status"] == "completed"
    assert any(a["id"] == aid for a in detail["actions"])


def test_sparql_query(mem: SemanticMemory) -> None:
    mem.add_goal("A")
    mem.add_goal("B")
    rows = mem.query(
        """
        PREFIX agsmo: <https://w3id.org/agsmo/ns#>
        SELECT ?d WHERE {
          ?g a agsmo:Goal ; agsmo:description ?d .
        }
        """
    )
    descs = {r["d"] for r in rows}
    assert "A" in descs and "B" in descs


def test_explain_action(mem: SemanticMemory) -> None:
    gid = mem.add_goal("Refactor module")
    aid = mem.add_action(
        "Extract helper function",
        goal_id=gid,
        rationale="Reduce duplication in parsers",
    )
    text = mem.explain_action(aid)
    assert "Extract helper function" in text
    assert "Reduce duplication" in text
    assert "Refactor module" in text


def test_persistence_roundtrip(tmp_path: Path) -> None:
    store = tmp_path / "mem.ttl"
    m1 = SemanticMemory(ontology_path=ONTOLOGY, store_path=store)
    gid = m1.add_goal("Survive restart")
    aid = m1.add_action("Wrote checkpoint", goal_id=gid, rationale="persist state")
    m1.save()

    m2 = SemanticMemory(ontology_path=ONTOLOGY, store_path=store)
    active = m2.get_active_goals()
    assert any(g["id"] == gid for g in active)
    assert "Wrote checkpoint" in m2.explain_action(aid)


def test_episode_link(mem: SemanticMemory) -> None:
    eid = mem.start_episode("test episode")
    gid = mem.add_goal("Episodic goal", episode_id=eid)
    assert gid
    # Smoke: triple count grows
    assert mem.triple_count() > 10


def test_agsmo_dual_edges(mem: SemanticMemory) -> None:
    """Library writes both directions of every AGSMO 0.2 inverse pair."""
    from rdflib.namespace import PROV, RDF

    from semantic_memory_agent.memory.semantic_memory import MEM

    eid = mem.start_episode("dual-edge episode")
    parent = mem.add_goal("Root plan", constraints=["Stay offline"], episode_id=eid)
    child = mem.add_goal("Step 0", parent_goal_id=parent, episode_id=eid)
    aid = mem.add_action("Did step", goal_id=child, episode_id=eid, rationale="why")
    oid = mem.add_outcome("ok", action_id=aid, success=True)

    p_uri = MEM[f"goal/{parent}"]
    c_uri = MEM[f"goal/{child}"]
    a_uri = MEM[f"action/{aid}"]
    o_uri = MEM[f"outcome/{oid}"]
    e_uri = MEM[f"episode/{eid}"]
    agent = MEM["agent/default-agent"]

    assert (p_uri, MEM.hasSubGoal, c_uri) in mem.graph
    assert (c_uri, MEM.subGoalOf, p_uri) in mem.graph
    cons = list(mem.graph.objects(p_uri, MEM.hasConstraint))
    assert cons and (cons[0], MEM.constrains, p_uri) in mem.graph
    assert (c_uri, MEM.achievedBy, a_uri) in mem.graph
    assert (a_uri, MEM.achieves, c_uri) in mem.graph
    assert (a_uri, MEM.hasOutcome, o_uri) in mem.graph
    assert (o_uri, MEM.outcomeOf, a_uri) in mem.graph
    assert (a_uri, MEM.performedBy, agent) in mem.graph
    assert (agent, MEM.performs, a_uri) in mem.graph
    assert (c_uri, MEM.partOfEpisode, e_uri) in mem.graph
    assert (e_uri, MEM.includes, c_uri) in mem.graph
    assert (agent, RDF.type, PROV.Agent) in mem.graph
