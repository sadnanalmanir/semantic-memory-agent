"""Optional [agent] extra is not required for core imports."""

from __future__ import annotations

import semantic_memory_agent
from semantic_memory_agent import SemanticMemory, run_scripted_plan
from semantic_memory_agent.agent.agent import _load_agent_deps


def test_core_public_exports() -> None:
    assert semantic_memory_agent.__version__
    assert SemanticMemory is not None
    assert run_scripted_plan is not None


def test_load_agent_deps_when_installed() -> None:
    """In [dev] environments openai is present; helper should succeed."""
    _load_agent_deps()  # no raise when agent deps installed
