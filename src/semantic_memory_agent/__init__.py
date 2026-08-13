"""Semantic Memory Agent — RDF/OWL long-term memory for agents."""

from semantic_memory_agent.memory.semantic_memory import (
    GOAL_STATUSES,
    MEM,
    ONTOLOGY_NS,
    SemanticMemory,
)
from semantic_memory_agent.planning import PlanRunResult, PlanSpec, run_scripted_plan

__version__ = "0.1.0"
__all__ = [
    "SemanticMemory",
    "MEM",
    "ONTOLOGY_NS",
    "GOAL_STATUSES",
    "PlanSpec",
    "PlanRunResult",
    "run_scripted_plan",
    "__version__",
]
