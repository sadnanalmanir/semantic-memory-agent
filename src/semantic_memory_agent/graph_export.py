"""Export SemanticMemory / RDF graphs as Graph Document 1.0 JSON.

Contract: semantic-memory-viewer ``docs/CONTRACT.md`` (schemaVersion ``1.0``).
The viewer loads this JSON for React Flow; it does not depend on Python.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import OWL, PROV, RDF, RDFS, XSD

from semantic_memory_agent.memory.semantic_memory import MEM, ONTOLOGY_NS

GRAPH_DOCUMENT_SCHEMA_VERSION = "1.0"
AGSMO_ONTOLOGY_VERSION = "0.2.0"
AGSMO_PROFILE = "agsmo-0.2"

# Instance node types (ABox). TBox classes / GoalStatus individuals are skipped.
_NODE_TYPES: tuple[URIRef, ...] = (
    MEM.Agent,
    MEM.Goal,
    MEM.SubGoal,
    MEM.Action,
    MEM.Outcome,
    MEM.Constraint,
    MEM.Episode,
)

# Primary predicate → inverse (AGSMO 0.2 dual-edge contract)
_PRIMARY_TO_INVERSE: dict[URIRef, URIRef] = {
    MEM.hasSubGoal: MEM.subGoalOf,
    MEM.hasConstraint: MEM.constrains,
    MEM.achievedBy: MEM.achieves,
    MEM.hasOutcome: MEM.outcomeOf,
    MEM.performedBy: MEM.performs,
    MEM.partOfEpisode: MEM.includes,
}
_INVERSE_TO_PRIMARY: dict[URIRef, URIRef] = {v: k for k, v in _PRIMARY_TO_INVERSE.items()}

_PROV_PREDICATES: frozenset[URIRef] = frozenset(
    {
        PROV.wasAssociatedWith,
        PROV.wasGeneratedBy,
    }
)

_KIND_ORDER = (
    "SubGoal",
    "Goal",
    "Action",
    "Outcome",
    "Constraint",
    "Agent",
    "Episode",
)


def _now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def uri_to_id(uri: URIRef) -> str:
    """Stable document id: prefer ``agsmo:…`` CURIE under the AGSMO namespace."""
    s = str(uri)
    if s.startswith(ONTOLOGY_NS):
        return "agsmo:" + s[len(ONTOLOGY_NS) :]
    if "#" in s:
        return s.rsplit("#", 1)[-1]
    return s.rsplit("/", 1)[-1]


def _local_name(uri: URIRef) -> str:
    s = str(uri)
    if "#" in s:
        return s.rsplit("#", 1)[-1]
    return s.rsplit("/", 1)[-1]


def _literal_value(obj: Any) -> Any:
    if not isinstance(obj, Literal):
        return str(obj)
    if obj.datatype in (XSD.integer, XSD.int, XSD.long):
        try:
            return int(obj)
        except (TypeError, ValueError):
            return str(obj)
    if obj.datatype == XSD.boolean:
        return bool(obj)
    if obj.datatype in (XSD.double, XSD.float, XSD.decimal):
        try:
            return float(obj)
        except (TypeError, ValueError):
            return str(obj)
    return str(obj)


def _is_tbox_noise(graph: Graph, subject: URIRef) -> bool:
    """Skip ontology vocabulary terms (classes, properties) as instance nodes."""
    types = set(graph.objects(subject, RDF.type))
    tbox = {OWL.Class, OWL.ObjectProperty, OWL.DatatypeProperty, OWL.Ontology, OWL.AnnotationProperty}
    if types & tbox:
        return True
    if (subject, RDF.type, MEM.GoalStatus) in graph:
        return True
    return False


def _instance_subjects(graph: Graph) -> set[URIRef]:
    found: set[URIRef] = set()
    for ntype in _NODE_TYPES:
        for s in graph.subjects(RDF.type, ntype):
            if isinstance(s, URIRef) and not _is_tbox_noise(graph, s):
                found.add(s)
    return found


def _kinds_for(graph: Graph, subject: URIRef) -> list[str]:
    names: list[str] = []
    for t in graph.objects(subject, RDF.type):
        if not isinstance(t, URIRef):
            continue
        if str(t).startswith(ONTOLOGY_NS):
            names.append(_local_name(t))
        elif t in (PROV.Agent, PROV.Activity, PROV.Entity):
            # Optional dual-types — omit from kinds to keep viewer styles simple
            continue
    # Stable preferred order, then any extras
    ordered = [k for k in _KIND_ORDER if k in names]
    for n in names:
        if n not in ordered:
            ordered.append(n)
    return ordered or ["Entity"]


def _emphasis(kinds: list[str], summary: dict[str, Any]) -> str | None:
    status = summary.get("status")
    if status in {"active", "failed", "completed", "abandoned"}:
        if status == "abandoned":
            return "failed"
        return status  # type: ignore[return-value]
    if "success" in summary:
        return "completed" if summary["success"] else "failed"
    if "SubGoal" in kinds or "Goal" in kinds:
        return "normal"
    return None


def _build_node(graph: Graph, subject: URIRef) -> dict[str, Any]:
    kinds = _kinds_for(graph, subject)
    attributes: dict[str, Any] = {}
    summary: dict[str, Any] = {}

    datatype_map = {
        MEM.description: "description",
        MEM.status: "status",
        MEM.timestamp: "timestamp",
        MEM.rationale: "rationale",
        MEM.success: "success",
        MEM.stepIndex: "stepIndex",
    }
    for pred, key in datatype_map.items():
        for obj in graph.objects(subject, pred):
            if isinstance(obj, Literal):
                val = _literal_value(obj)
                attributes[key] = val
                if key in {"status", "timestamp", "rationale", "success", "stepIndex"}:
                    summary[key] = val
            break

    label = str(attributes.get("description") or _local_name(subject))
    node: dict[str, Any] = {
        "id": uri_to_id(subject),
        "kinds": kinds,
        "label": label,
    }
    if summary:
        node["summary"] = summary
    if attributes:
        node["attributes"] = attributes

    ui: dict[str, Any] = {}
    emp = _emphasis(kinds, summary)
    if emp:
        ui["emphasis"] = emp
    # groupId: first episode via partOfEpisode
    for ep in graph.objects(subject, MEM.partOfEpisode):
        if isinstance(ep, URIRef):
            ui["groupId"] = uri_to_id(ep)
            break
    if ui:
        node["ui"] = ui
    return node


def _predicate_meta(pred: URIRef) -> tuple[str, str | None, str | None]:
    """Return (short_name, role, inverseOf_short)."""
    name = _local_name(pred)
    if pred in _PRIMARY_TO_INVERSE:
        return name, "primary", _local_name(_PRIMARY_TO_INVERSE[pred])
    if pred in _INVERSE_TO_PRIMARY:
        return name, "inverse", _local_name(_INVERSE_TO_PRIMARY[pred])
    if pred in _PROV_PREDICATES:
        return name, "prov", None
    return name, None, None


def _build_edges(graph: Graph, subjects: set[URIRef]) -> list[dict[str, Any]]:
    edges: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()

    predicates = list(_PRIMARY_TO_INVERSE.keys()) + list(_INVERSE_TO_PRIMARY.keys()) + list(
        _PROV_PREDICATES
    )

    for pred in predicates:
        short, role, inv = _predicate_meta(pred)
        for s, _, o in graph.triples((None, pred, None)):
            if not isinstance(s, URIRef) or not isinstance(o, URIRef):
                continue
            if s not in subjects or o not in subjects:
                continue
            src, tgt = uri_to_id(s), uri_to_id(o)
            key = (src, short, tgt)
            if key in seen:
                continue
            seen.add(key)
            edge: dict[str, Any] = {
                "id": f"e-{short}-{src}-{tgt}".replace("/", "_").replace(":", "_"),
                "source": src,
                "target": tgt,
                "predicate": short,
                "label": short,
            }
            if role:
                edge["role"] = role
            if inv:
                edge["inverseOf"] = inv
            edges.append(edge)
    return edges


def _build_groups(graph: Graph, subjects: set[URIRef]) -> list[dict[str, Any]]:
    groups: list[dict[str, Any]] = []
    for ep in graph.subjects(RDF.type, MEM.Episode):
        if not isinstance(ep, URIRef) or ep not in subjects:
            continue
        members: list[str] = []
        for m in graph.objects(ep, MEM.includes):
            if isinstance(m, URIRef) and m in subjects:
                members.append(uri_to_id(m))
        if not members:
            for m in graph.subjects(MEM.partOfEpisode, ep):
                if isinstance(m, URIRef) and m in subjects:
                    members.append(uri_to_id(m))
        # unique stable order
        members = sorted(set(members))
        label = None
        for obj in graph.objects(ep, MEM.description):
            label = str(obj)
            break
        groups.append(
            {
                "id": uri_to_id(ep),
                "label": label or uri_to_id(ep),
                "kind": "Episode",
                "memberIds": members,
            }
        )
    return groups


def graph_to_document(
    graph: Graph,
    *,
    title: str | None = None,
    source: str | None = None,
    exported_at: str | None = None,
) -> dict[str, Any]:
    """Build a Graph Document 1.0 dict from an RDFLib graph (instance + ontology OK)."""
    subjects = _instance_subjects(graph)
    nodes = [_build_node(graph, s) for s in sorted(subjects, key=lambda u: uri_to_id(u))]
    edges = _build_edges(graph, subjects)
    groups = _build_groups(graph, subjects)

    doc: dict[str, Any] = {
        "schemaVersion": GRAPH_DOCUMENT_SCHEMA_VERSION,
        "ontology": {
            "namespace": ONTOLOGY_NS,
            "ontologyVersion": AGSMO_ONTOLOGY_VERSION,
            "profile": AGSMO_PROFILE,
        },
        "meta": {
            "exportedAt": exported_at or _now_iso(),
        },
        "nodes": nodes,
        "edges": edges,
    }
    if title:
        doc["meta"]["title"] = title
    if source:
        doc["meta"]["source"] = source
    if groups:
        doc["groups"] = groups
    return doc


def write_graph_document(doc: dict[str, Any], path: str | Path) -> Path:
    """Write Graph Document JSON to ``path`` (UTF-8, indented)."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return target
