"""Semantic Memory Agent — RDF/OWL long-term memory for agents."""

from semantic_memory_agent.graph_export import (
    GRAPH_DOCUMENT_SCHEMA_VERSION,
    graph_to_document,
    write_graph_document,
)
from semantic_memory_agent.memory.semantic_memory import MEM, ONTOLOGY_NS, SemanticMemory
from semantic_memory_agent.planning import PlanRunResult, PlanSpec, run_scripted_plan

__version__ = "0.1.0"
__all__ = [
    "SemanticMemory",
    "MEM",
    "ONTOLOGY_NS",
    "PlanSpec",
    "PlanRunResult",
    "run_scripted_plan",
    "graph_to_document",
    "write_graph_document",
    "GRAPH_DOCUMENT_SCHEMA_VERSION",
    "__version__",
]
