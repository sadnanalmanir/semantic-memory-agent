"""Semantic Memory Agent — RDF/OWL long-term memory for agents."""

from semantic_memory_agent.memory.semantic_memory import MEM, ONTOLOGY_NS, SemanticMemory
from semantic_memory_agent.planning import PlanRunResult, PlanSpec, run_scripted_plan
from semantic_memory_agent.resources import OntologyNotFoundError, default_ontology_path

__version__ = "0.1.0"
__all__ = [
    "SemanticMemory",
    "MEM",
    "ONTOLOGY_NS",
    "PlanSpec",
    "PlanRunResult",
    "run_scripted_plan",
    "default_ontology_path",
    "OntologyNotFoundError",
    "__version__",
]
