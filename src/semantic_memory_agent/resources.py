"""Packaged data files (AGSMO ontology, etc.)."""

from __future__ import annotations

from importlib import resources
from pathlib import Path


class OntologyNotFoundError(FileNotFoundError):
    """Raised when the vendored AGSMO ontology cannot be located."""


def default_ontology_path() -> Path:
    """Return a filesystem path to the vendored ``agsmo.ttl``.

    Resolution order:

    1. ``semantic_memory_agent/ontology/agsmo.ttl`` next to this package
       (wheels, sdists, and ``pip install -e .`` with src layout).
    2. Repository root ``ontology/agsmo.ttl`` (source tree convenience copy).

    Raises
    ------
    OntologyNotFoundError
        If no ontology file is found.
    """
    # 1) Package-adjacent (src/semantic_memory_agent/ontology/agsmo.ttl)
    packaged = Path(__file__).resolve().parent / "ontology" / "agsmo.ttl"
    if packaged.is_file():
        return packaged

    # 1b) importlib.resources (zipimport / some install layouts)
    try:
        traversable = resources.files("semantic_memory_agent").joinpath(
            "ontology", "agsmo.ttl"
        )
        with resources.as_file(traversable) as path:
            resolved = Path(path)
            if resolved.is_file():
                return resolved.resolve()
    except (FileNotFoundError, ModuleNotFoundError, TypeError, AttributeError, OSError):
        pass

    # 2) Dev checkout: walk up until <repo>/ontology/agsmo.ttl
    for parent in Path(__file__).resolve().parents:
        candidate = parent / "ontology" / "agsmo.ttl"
        if candidate.is_file():
            return candidate.resolve()

    raise OntologyNotFoundError(
        "Could not find vendored AGSMO ontology (agsmo.ttl). "
        "Expected package data at semantic_memory_agent/ontology/agsmo.ttl "
        "or repository path ontology/agsmo.ttl. "
        "Reinstall the package (pip install -e .) or pass ontology_path= explicitly."
    )


def require_ontology_file(path: str | Path) -> Path:
    """Return ``path`` if it is an existing file; else raise OntologyNotFoundError."""
    p = Path(path)
    if not p.is_file():
        raise OntologyNotFoundError(
            f"Ontology file not found: {p}. "
            "Pass a valid Turtle path or omit ontology_path to use the packaged AGSMO copy."
        )
    return p.resolve()
