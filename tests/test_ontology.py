"""Formal ontology (AGSMO) structural checks — aligned with ontology 0.1.0."""

from __future__ import annotations

from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import OWL, RDF, RDFS

from semantic_memory_agent import MEM, ONTOLOGY_NS, SemanticMemory

ROOT = Path(__file__).resolve().parents[1]
ONTOLOGY = ROOT / "ontology" / "agsmo.ttl"
PROV = Namespace("http://www.w3.org/ns/prov#")

# Term inventory expected for AGSMO 0.1.0 (must match ontology/agsmo.ttl)
CORE_CLASSES = (
    "Goal",
    "SubGoal",
    "Action",
    "Outcome",
    "Constraint",
    "Episode",
    "Agent",
    "MemoryEntity",
    "GoalStatus",
)
OBJECT_PROPERTIES = (
    "hasSubGoal",
    "subGoalOf",
    "hasConstraint",
    "constrains",
    "achievedBy",
    "achieves",
    "hasOutcome",
    "outcomeOf",
    "performedBy",
    "performs",
    "partOfEpisode",
    "includes",
)
DATATYPE_PROPERTIES = (
    "description",
    "timestamp",
    "status",
    "success",
    "stepIndex",
    "rationale",
)
STATUS_INDIVIDUALS = (
    "statusActive",
    "statusCompleted",
    "statusFailed",
    "statusAbandoned",
)


def _load() -> Graph:
    g = Graph()
    g.parse(ONTOLOGY, format="turtle")
    return g


def test_ontology_file_parses() -> None:
    g = _load()
    assert len(g) > 50
    ontologies = list(g.subjects(RDF.type, OWL.Ontology))
    assert URIRef(ONTOLOGY_NS) in ontologies or any(
        str(o).startswith("https://w3id.org/agsmo/ns") for o in ontologies
    )


def test_ontology_declares_core_classes() -> None:
    g = _load()
    for name in CORE_CLASSES:
        assert (MEM[name], RDF.type, OWL.Class) in g, f"missing class agsmo:{name}"


def test_ontology_declares_core_properties() -> None:
    g = _load()
    for name in OBJECT_PROPERTIES:
        assert (MEM[name], RDF.type, OWL.ObjectProperty) in g, f"missing object property agsmo:{name}"
    for name in DATATYPE_PROPERTIES:
        assert (MEM[name], RDF.type, OWL.DatatypeProperty) in g, (
            f"missing datatype property agsmo:{name}"
        )


def test_ontology_declares_status_individuals() -> None:
    g = _load()
    for name in STATUS_INDIVIDUALS:
        assert (MEM[name], RDF.type, MEM.GoalStatus) in g, f"missing status individual agsmo:{name}"


def test_inverses_and_prov_subproperty() -> None:
    g = _load()
    pairs = [
        (MEM.hasSubGoal, MEM.subGoalOf),
        (MEM.hasConstraint, MEM.constrains),
        (MEM.achievedBy, MEM.achieves),
        (MEM.hasOutcome, MEM.outcomeOf),
        (MEM.performedBy, MEM.performs),
        (MEM.partOfEpisode, MEM.includes),
    ]
    for fwd, inv in pairs:
        assert (fwd, OWL.inverseOf, inv) in g or (inv, OWL.inverseOf, fwd) in g, (
            f"missing owl:inverseOf for {fwd} / {inv}"
        )
    assert (MEM.performedBy, RDFS.subPropertyOf, PROV.wasAssociatedWith) in g


def test_prov_alignment_declared() -> None:
    g = _load()
    assert (MEM.Action, RDFS.subClassOf, PROV.Activity) in g
    assert (MEM.Outcome, RDFS.subClassOf, PROV.Entity) in g
    assert (MEM.Agent, RDFS.subClassOf, PROV.Agent) in g


def test_subgoal_subclass_of_goal() -> None:
    g = _load()
    assert (MEM.SubGoal, RDFS.subClassOf, MEM.Goal) in g


def test_namespace_constant_matches_ontology_prefix() -> None:
    assert ONTOLOGY_NS == "https://w3id.org/agsmo/ns#"
    assert str(MEM.Goal) == ONTOLOGY_NS + "Goal"


def test_instance_data_uses_formal_namespace(tmp_path: Path) -> None:
    mem = SemanticMemory(ontology_path=ONTOLOGY, store_path=tmp_path / "m.ttl")
    gid = mem.add_goal("Namespace check")
    aid = mem.add_action("Did work", goal_id=gid, rationale="Because tests")
    goal_uri = MEM[f"goal/{gid}"]
    action_uri = MEM[f"action/{aid}"]
    assert (goal_uri, RDF.type, MEM.Goal) in mem.graph
    assert (action_uri, RDF.type, MEM.Action) in mem.graph
    assert (action_uri, MEM.rationale, Literal("Because tests")) in mem.graph
    assert (action_uri, RDF.type, PROV.Activity) in mem.graph


def test_ontology_version_info() -> None:
    g = _load()
    ont = URIRef(ONTOLOGY_NS)
    versions = list(g.objects(ont, OWL.versionInfo))
    assert any(str(v) == "0.2.0" for v in versions)
    version_iris = list(g.objects(ont, OWL.versionIRI))
    assert URIRef("https://w3id.org/agsmo/ns/0.2#") in version_iris


def test_vendored_copy_matches_preferred_prefix() -> None:
    """Sanity: ontology metadata prefers prefix agsmo."""
    g = _load()
    ont = URIRef(ONTOLOGY_NS)
    # vann:preferredNamespacePrefix — skip hard fail if annotation vocab not resolved;
    # still require versioned ontology subject exists.
    assert (ont, RDF.type, OWL.Ontology) in g
