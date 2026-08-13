"""CLI entry points: offline memory demo or interactive LLM agent."""

from __future__ import annotations

import argparse
from pathlib import Path

from semantic_memory_agent.memory.semantic_memory import SemanticMemory


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def cmd_demo(_args: argparse.Namespace) -> None:
    """Run the offline demo (no API key required)."""
    import runpy

    demo = _project_root() / "examples" / "demo.py"
    runpy.run_path(str(demo), run_name="__main__")


def cmd_plan_demo(_args: argparse.Namespace) -> None:
    """Run the multi-step planning demo (no API key required)."""
    import runpy

    demo = _project_root() / "examples" / "planning_demo.py"
    runpy.run_path(str(demo), run_name="__main__")


def cmd_chat(args: argparse.Namespace) -> None:
    """Interactive agent chat (requires XAI_API_KEY)."""
    from semantic_memory_agent.agent.agent import MemoryAgent

    root = _project_root()
    store = Path(args.store) if args.store else root / "data" / "memory.ttl"
    ontology = root / "ontology" / "agsmo.ttl"
    memory = SemanticMemory(ontology_path=ontology, store_path=store)
    agent = MemoryAgent(memory, episode_description="cli chat session")
    agent.chat_loop()


def cmd_summary(args: argparse.Namespace) -> None:
    root = _project_root()
    store = Path(args.store) if args.store else root / "data" / "memory.ttl"
    ontology = root / "ontology" / "agsmo.ttl"
    memory = SemanticMemory(ontology_path=ontology, store_path=store if store.exists() else None)
    if store.exists() and memory.store_path is None:
        memory.load(store)
    print(memory.memory_summary())
    print(f"\nTriples: {memory.triple_count()}")
    if store.exists():
        print(f"Store: {store}")


def cmd_export_graph(args: argparse.Namespace) -> None:
    """Export Graph Document 1.0 JSON for semantic-memory-viewer."""
    root = _project_root()
    store = Path(args.store) if args.store else root / "data" / "memory.ttl"
    ontology = root / "ontology" / "agsmo.ttl"
    out = Path(args.output)
    memory = SemanticMemory(
        ontology_path=ontology,
        store_path=store if store.exists() else None,
    )
    if store.exists() and memory.store_path is None:
        memory.load(store)
    path = memory.save_graph_document(
        out,
        title=args.title,
        source=str(store) if store.exists() else None,
    )
    print(f"Wrote Graph Document 1.0 → {path}")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="semantic-memory-agent",
        description="Agents with RDF/OWL semantic long-term memory",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_demo = sub.add_parser("demo", help="Offline memory demo (no API key)")
    p_demo.set_defaults(func=cmd_demo)

    p_plan = sub.add_parser(
        "plan-demo",
        help="Offline multi-step planning demo with constraints (no API key)",
    )
    p_plan.set_defaults(func=cmd_plan_demo)

    p_chat = sub.add_parser("chat", help="Interactive agent (needs XAI_API_KEY)")
    p_chat.add_argument(
        "--store",
        default=None,
        help="Path to Turtle memory store (default: data/memory.ttl)",
    )
    p_chat.set_defaults(func=cmd_chat)

    p_sum = sub.add_parser("summary", help="Print memory summary from store")
    p_sum.add_argument("--store", default=None)
    p_sum.set_defaults(func=cmd_summary)

    p_export = sub.add_parser(
        "export-graph",
        help="Export Graph Document 1.0 JSON for semantic-memory-viewer",
    )
    p_export.add_argument(
        "--store",
        default=None,
        help="Path to Turtle memory store (default: data/memory.ttl)",
    )
    p_export.add_argument(
        "-o",
        "--output",
        default="data/memory.graph.json",
        help="Output JSON path (default: data/memory.graph.json)",
    )
    p_export.add_argument("--title", default=None, help="Optional document title")
    p_export.set_defaults(func=cmd_export_graph)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
