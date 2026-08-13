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
    """Interactive agent chat (requires XAI_API_KEY and ``[agent]`` extra)."""
    try:
        from semantic_memory_agent.agent.agent import MemoryAgent
    except ImportError as exc:
        raise SystemExit(
            "Chat requires the agent extra: pip install 'semantic-memory-agent[agent]'\n"
            f"({exc})"
        ) from exc

    root = _project_root()
    store = Path(args.store) if args.store else root / "data" / "memory.ttl"
    ontology = root / "ontology" / "agsmo.ttl"
    memory = SemanticMemory(ontology_path=ontology, store_path=store)
    try:
        agent = MemoryAgent(memory, episode_description="cli chat session")
    except ImportError as exc:
        raise SystemExit(str(exc)) from exc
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

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
