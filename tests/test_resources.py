"""Packaged AGSMO ontology resolution and fail-fast loading."""

from __future__ import annotations

from pathlib import Path

import pytest

from semantic_memory_agent import OntologyNotFoundError, SemanticMemory, default_ontology_path
from semantic_memory_agent.resources import require_ontology_file

ROOT = Path(__file__).resolve().parents[1]
PKG_ONTOLOGY = (
    ROOT / "src" / "semantic_memory_agent" / "ontology" / "agsmo.ttl"
)
REPO_ONTOLOGY = ROOT / "ontology" / "agsmo.ttl"


def test_packaged_ontology_file_exists() -> None:
    assert PKG_ONTOLOGY.is_file(), "agsmo.ttl must ship under the Python package"
    assert REPO_ONTOLOGY.is_file(), "repo ontology/ mirror should exist for docs/browsing"
    # Keep installable copy and repo mirror in sync
    assert PKG_ONTOLOGY.read_bytes() == REPO_ONTOLOGY.read_bytes()


def test_default_ontology_path_resolves() -> None:
    path = default_ontology_path()
    assert path.is_file()
    assert path.name == "agsmo.ttl"
    # Prefer package-local path when present
    assert path == PKG_ONTOLOGY.resolve() or path == REPO_ONTOLOGY.resolve()


def test_semantic_memory_default_loads_without_explicit_path(tmp_path: Path) -> None:
    mem = SemanticMemory(store_path=tmp_path / "m.ttl")
    assert mem.ontology_path.is_file()
    # TBox loaded (AGSMO classes present)
    from rdflib.namespace import OWL, RDF

    from semantic_memory_agent import MEM

    assert (MEM.Goal, RDF.type, OWL.Class) in mem.graph


def test_missing_explicit_ontology_raises() -> None:
    with pytest.raises(OntologyNotFoundError, match="not found"):
        SemanticMemory(ontology_path="/nonexistent/agsmo.ttl")


def test_require_ontology_file_ok() -> None:
    p = require_ontology_file(PKG_ONTOLOGY)
    assert p.is_file()


def test_wheel_includes_ontology(tmp_path: Path) -> None:
    """Build a wheel and assert agsmo.ttl is inside the archive."""
    import subprocess
    import zipfile

    subprocess.run(
        ["python", "-m", "pip", "wheel", ".", "-w", str(tmp_path), "--no-deps"],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    wheels = list(tmp_path.glob("semantic_memory_agent-*.whl"))
    assert wheels, "wheel build produced no .whl"
    with zipfile.ZipFile(wheels[0]) as zf:
        names = zf.namelist()
    assert any(
        n.endswith("semantic_memory_agent/ontology/agsmo.ttl") for n in names
    ), names
