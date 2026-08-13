"""ReAct-style agent that reads and writes semantic (RDF) memory.

Requires optional extra: ``pip install 'semantic-memory-agent[agent]'``
(openai, python-dotenv, rich).
"""

from __future__ import annotations

import json
import os
from typing import TYPE_CHECKING, Any

from semantic_memory_agent.agent.tools import MEMORY_TOOLS, run_memory_tool
from semantic_memory_agent.memory.semantic_memory import SemanticMemory

if TYPE_CHECKING:
    from openai import OpenAI

DEFAULT_MODEL = os.getenv("XAI_MODEL", "grok-4.5")
DEFAULT_BASE_URL = os.getenv("XAI_BASE_URL", "https://api.x.ai/v1")

_AGENT_EXTRA_HINT = (
    "LLM agent dependencies are not installed. "
    "Install with: pip install 'semantic-memory-agent[agent]'"
)

SYSTEM_PROMPT = """You are a planning agent with long-term semantic memory stored as an RDF knowledge graph.

## Planning protocol (follow every multi-step request)

1. **Plan first** — If the user wants something that takes more than one step, call `create_plan`
   with an ordered `subgoals` list and any `constraints` (budget, tools, style, deadlines).
2. **Check state** — Before acting, call `plan_progress` or `next_open_step` (and `list_constraints`
   when constraints matter). Prefer the *current subgoal id* for actions, not only the root plan id.
3. **Act + record** — For each step you take:
   - `record_action` with a clear rationale (mention constraints when they shaped the choice)
   - `record_outcome` after the step
   - `complete_subgoal` when that step is done (parent plan rolls up automatically)
4. **Explain from the graph** — Answer "why" with `explain` (action_id or goal_id), not free invention.
5. **Single-step work** — Use `add_goal` only for simple one-off goals; still record action/outcome.

## Memory discipline

- Prefer structured memory tools over inventing history.
- Use `memory_summary` or `list_active_goals` when unsure what is open.
- SPARQL is SELECT-only and for inspection; prefer dedicated tools for writes.
- Be concise. State what you stored (plan id, subgoal ids) so the user can ask "why" later.
"""


def _load_agent_deps() -> None:
    """Import optional agent stack; raise a clear error if missing."""
    try:
        import dotenv  # noqa: F401
        import openai  # noqa: F401
    except ImportError as exc:
        raise ImportError(_AGENT_EXTRA_HINT) from exc


def make_client() -> OpenAI:
    _load_agent_deps()
    from dotenv import load_dotenv
    from openai import OpenAI

    load_dotenv()
    api_key = os.getenv("XAI_API_KEY")
    if not api_key or api_key == "your-key-here":
        raise SystemExit(
            "Set XAI_API_KEY in the environment or a .env file "
            "(see .env.example). Get a key at https://console.x.ai"
        )
    return OpenAI(api_key=api_key, base_url=DEFAULT_BASE_URL)


class MemoryAgent:
    """Tool-calling agent loop bound to a SemanticMemory instance."""

    def __init__(
        self,
        memory: SemanticMemory,
        *,
        client: OpenAI | None = None,
        model: str = DEFAULT_MODEL,
        max_tool_rounds: int = 12,
        episode_description: str = "interactive session",
    ) -> None:
        self.memory = memory
        self.client = client or make_client()
        self.model = model
        self.max_tool_rounds = max_tool_rounds
        self.episode_id = memory.start_episode(episode_description)
        self.messages: list[dict[str, Any]] = [
            {
                "role": "system",
                "content": SYSTEM_PROMPT + "\n\n" + memory.memory_summary(),
            }
        ]

    def _refresh_system_memory(self) -> None:
        """Keep system prompt memory summary roughly current."""
        if self.messages and self.messages[0].get("role") == "system":
            self.messages[0]["content"] = SYSTEM_PROMPT + "\n\n" + self.memory.memory_summary()

    def run(self, user_message: str) -> str:
        """Process one user turn (may involve multiple tool calls)."""
        self._refresh_system_memory()
        self.messages.append({"role": "user", "content": user_message})

        for _ in range(self.max_tool_rounds):
            response = self.client.chat.completions.create(
                model=self.model,
                messages=self.messages,
                tools=MEMORY_TOOLS,
                tool_choice="auto",
            )
            msg = response.choices[0].message
            assistant_msg: dict[str, Any] = {
                "role": "assistant",
                "content": msg.content or "",
            }
            if msg.tool_calls:
                assistant_msg["tool_calls"] = [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments or "{}",
                        },
                    }
                    for tc in msg.tool_calls
                ]
            self.messages.append(assistant_msg)

            if not msg.tool_calls:
                return msg.content or ""

            for tc in msg.tool_calls:
                name = tc.function.name
                try:
                    args = json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {}
                result = run_memory_tool(
                    self.memory, name, args, episode_id=self.episode_id
                )
                self.messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": result,
                    }
                )

        return "Stopped: max tool rounds reached. Check memory for partial progress."

    def chat_loop(self) -> None:
        """Simple REPL for interactive use."""
        try:
            from rich.console import Console
        except ImportError as exc:
            raise ImportError(_AGENT_EXTRA_HINT) from exc

        console = Console()
        console.print(
            "[bold green]Semantic Memory Agent[/] — type 'quit' to exit, "
            "'memory' for summary, 'why <action_id>' for provenance, "
            "'plan <goal_id>' for plan progress.\n"
        )
        while True:
            try:
                user = console.input("[bold cyan]you>[/] ").strip()
            except (EOFError, KeyboardInterrupt):
                console.print("\nBye.")
                break
            if not user:
                continue
            if user.lower() in {"quit", "exit", "q"}:
                console.print("Bye.")
                break
            if user.lower() == "memory":
                console.print(self.memory.memory_summary())
                continue
            if user.lower().startswith("why "):
                aid = user[4:].strip()
                console.print(self.memory.explain_action(aid), markup=False)
                continue
            if user.lower().startswith("plan "):
                gid = user[5:].strip()
                progress = self.memory.get_plan_progress(gid)
                if progress is None:
                    console.print(f"No plan/goal '{gid}'")
                else:
                    console.print_json(data=progress)
                continue
            reply = self.run(user)
            console.print(f"[bold magenta]agent>[/] {reply}\n")
