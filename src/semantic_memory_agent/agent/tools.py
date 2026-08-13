"""Tool definitions and dispatcher for semantic memory operations."""

from __future__ import annotations

import json
from typing import Any

from semantic_memory_agent.memory.semantic_memory import SemanticMemory

# OpenAI-compatible tool schemas the LLM can call.
MEMORY_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "create_plan",
            "description": (
                "Decompose a high-level objective into an ordered multi-step plan: "
                "one root goal, ordered subgoals, and optional constraints. "
                "Use this whenever the user asks for work that takes more than one step."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "description": {
                        "type": "string",
                        "description": "High-level goal / plan objective",
                    },
                    "subgoals": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Ordered list of concrete sub-steps",
                    },
                    "constraints": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Rules the plan must respect (budget, tools, style, etc.)",
                    },
                },
                "required": ["description", "subgoals"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "plan_progress",
            "description": (
                "Get multi-step plan progress: subgoal statuses, percent complete, "
                "next open subgoal, and root constraints."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "goal_id": {
                        "type": "string",
                        "description": "Root plan goal id returned by create_plan",
                    },
                },
                "required": ["goal_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "next_open_step",
            "description": (
                "Return the next active subgoal for a plan (first incomplete step in order)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "goal_id": {"type": "string", "description": "Root plan goal id"},
                },
                "required": ["goal_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "complete_subgoal",
            "description": (
                "Mark a subgoal completed/failed/abandoned. Automatically rolls up the "
                "parent plan when all subgoals are terminal."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "subgoal_id": {"type": "string"},
                    "status": {
                        "type": "string",
                        "enum": ["completed", "failed", "abandoned", "active"],
                    },
                },
                "required": ["subgoal_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_constraints",
            "description": (
                "List constraints for a goal, including those inherited from a parent plan."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "goal_id": {"type": "string"},
                },
                "required": ["goal_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "add_goal",
            "description": (
                "Store a single goal (or subgoal) in long-term semantic memory. "
                "Prefer create_plan for multi-step work."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "description": {
                        "type": "string",
                        "description": "What the agent wants to achieve",
                    },
                    "parent_goal_id": {
                        "type": "string",
                        "description": "Optional parent goal id for subgoals",
                    },
                    "constraints": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Rules or limits that apply to this goal",
                    },
                },
                "required": ["description"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_active_goals",
            "description": "List goals currently marked active in semantic memory.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "record_action",
            "description": (
                "Record an action taken, optionally linked to a goal/subgoal, with rationale. "
                "Rationale should mention relevant constraints when applicable."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "description": {"type": "string"},
                    "goal_id": {
                        "type": "string",
                        "description": "Prefer the current subgoal id, not only the root plan",
                    },
                    "rationale": {
                        "type": "string",
                        "description": "Why this action was chosen (for explainability)",
                    },
                },
                "required": ["description"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "record_outcome",
            "description": "Record the outcome of a previously logged action.",
            "parameters": {
                "type": "object",
                "properties": {
                    "action_id": {"type": "string"},
                    "description": {"type": "string"},
                    "success": {"type": "boolean"},
                },
                "required": ["action_id", "description"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "complete_goal",
            "description": (
                "Mark a goal as completed, failed, or abandoned. "
                "For subgoals in a plan, prefer complete_subgoal so the parent can roll up."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "goal_id": {"type": "string"},
                    "status": {
                        "type": "string",
                        "enum": ["completed", "failed", "abandoned", "active"],
                    },
                },
                "required": ["goal_id", "status"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "explain",
            "description": (
                "Explain a past decision: why an action was taken or status of a goal, "
                "using provenance in the knowledge graph."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "action_id": {"type": "string"},
                    "goal_id": {"type": "string"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "sparql_query",
            "description": (
                "Run a SPARQL SELECT query against semantic memory. "
                "SELECT only; keep results small."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "SPARQL SELECT query (use PREFIX agsmo: <https://w3id.org/agsmo/ns#>)",
                    }
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "memory_summary",
            "description": "Get a compact text summary of active goals, plans, and recent actions.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]


def _guard_sparql_select(query: str) -> str | None:
    """Return an error message if the query looks unsafe; else None."""
    stripped = query.strip()
    # Strip leading comments
    lines = [
        ln
        for ln in stripped.splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    ]
    body = "\n".join(lines).lstrip()
    upper = body.upper()
    if not (upper.startswith("PREFIX") or upper.startswith("SELECT") or upper.startswith("BASE")):
        return "Only SPARQL SELECT queries are allowed."
    # Disallow update/load forms
    forbidden = (
        " INSERT ",
        " DELETE ",
        " LOAD ",
        " CLEAR ",
        " DROP ",
        " CREATE ",
        " COPY ",
        " MOVE ",
        " ADD ",
        " WITH ",
    )
    padded = f" {upper} "
    for token in forbidden:
        if token in padded:
            return f"Disallowed SPARQL operation ({token.strip()}). SELECT only."
    if "SELECT" not in upper:
        return "Only SPARQL SELECT queries are allowed."
    return None


def run_memory_tool(
    memory: SemanticMemory,
    name: str,
    arguments: dict[str, Any],
    *,
    episode_id: str | None = None,
) -> str:
    """Execute a memory tool and return a JSON or text result string."""
    try:
        if name == "create_plan":
            plan = memory.create_plan(
                arguments["description"],
                list(arguments.get("subgoals") or []),
                constraints=arguments.get("constraints"),
                episode_id=episode_id,
            )
            return json.dumps(plan, indent=2)

        if name == "plan_progress":
            progress = memory.get_plan_progress(arguments["goal_id"])
            if progress is None:
                return json.dumps({"error": f"No goal/plan: {arguments['goal_id']}"})
            return json.dumps(progress, indent=2)

        if name == "next_open_step":
            step = memory.next_open_subgoal(arguments["goal_id"])
            if step is None:
                return json.dumps(
                    {"next_subgoal": None, "message": "No open subgoal (plan missing or finished)"}
                )
            return json.dumps({"next_subgoal": step}, indent=2)

        if name == "complete_subgoal":
            result = memory.complete_subgoal(
                arguments["subgoal_id"],
                status=arguments.get("status") or "completed",
            )
            return json.dumps(result, indent=2)

        if name == "list_constraints":
            return json.dumps(
                {
                    "goal_id": arguments["goal_id"],
                    "constraints": memory.constraints_for(arguments["goal_id"]),
                },
                indent=2,
            )

        if name == "add_goal":
            gid = memory.add_goal(
                arguments["description"],
                parent_goal_id=arguments.get("parent_goal_id"),
                constraints=arguments.get("constraints"),
                episode_id=episode_id,
            )
            return json.dumps({"goal_id": gid, "status": "active"})

        if name == "list_active_goals":
            # Root plans only — subgoals appear under plan_progress / next_open_step
            return json.dumps(memory.get_active_goals(roots_only=True), indent=2)

        if name == "record_action":
            aid = memory.add_action(
                arguments["description"],
                goal_id=arguments.get("goal_id"),
                rationale=arguments.get("rationale"),
                episode_id=episode_id,
            )
            return json.dumps({"action_id": aid})

        if name == "record_outcome":
            oid = memory.add_outcome(
                arguments["description"],
                action_id=arguments["action_id"],
                success=bool(arguments.get("success", True)),
            )
            return json.dumps({"outcome_id": oid})

        if name == "complete_goal":
            memory.set_goal_status(arguments["goal_id"], arguments["status"])
            return json.dumps(
                {"goal_id": arguments["goal_id"], "status": arguments["status"]}
            )

        if name == "explain":
            if arguments.get("action_id"):
                return memory.explain_action(arguments["action_id"])
            if arguments.get("goal_id"):
                return memory.explain_goal(arguments["goal_id"])
            return "Provide action_id or goal_id."

        if name == "sparql_query":
            err = _guard_sparql_select(arguments["query"])
            if err:
                return json.dumps({"error": err})
            rows = memory.query(arguments["query"])
            # Cap result size so tools cannot blow the context window
            cap = 50
            truncated = len(rows) > cap
            payload: dict[str, Any] = {"rows": rows[:cap], "count": len(rows)}
            if truncated:
                payload["truncated"] = True
                payload["message"] = f"Showing first {cap} of {len(rows)} rows"
            return json.dumps(payload, indent=2)

        if name == "memory_summary":
            return memory.memory_summary()

        return json.dumps({"error": f"Unknown tool: {name}"})
    except Exception as exc:  # noqa: BLE001 — surface tool errors to the model
        return json.dumps({"error": str(exc)})
