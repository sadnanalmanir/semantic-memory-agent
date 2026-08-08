"""Scripted multi-step planning helpers (no LLM required).

Library consumers can build deterministic plans in tests and offline demos,
or drive ``SemanticMemory.advance_plan_step`` from their own executors.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from semantic_memory_agent.memory.semantic_memory import SemanticMemory

StepExecutor = Callable[[dict[str, Any], list[str]], tuple[str, str, bool]]
"""(subgoal, constraints) -> (action_description, outcome_description, success)."""


@dataclass
class PlanSpec:
    """Declarative multi-step plan for offline / scripted execution."""

    description: str
    subgoals: list[str]
    constraints: list[str] = field(default_factory=list)


@dataclass
class PlanRunResult:
    goal_id: str
    steps: list[dict[str, Any]]
    final_plan: dict[str, Any] | None
    success: bool


def run_scripted_plan(
    memory: SemanticMemory,
    spec: PlanSpec,
    executor: StepExecutor,
    *,
    episode_id: str | None = None,
    stop_on_failure: bool = True,
) -> PlanRunResult:
    """Create a plan and walk each subgoal via ``advance_plan_step``.

    ``executor`` decides what action/outcome to record for the current subgoal.
    """
    if episode_id is None:
        episode_id = memory.start_episode(f"scripted plan: {spec.description}")

    plan = memory.create_plan(
        spec.description,
        spec.subgoals,
        constraints=spec.constraints or None,
        episode_id=episode_id,
    )
    goal_id = plan["goal_id"]
    steps: list[dict[str, Any]] = []

    while True:
        progress = memory.get_plan_progress(goal_id)
        if not progress or not progress.get("next_subgoal"):
            break

        sub = progress["next_subgoal"]
        constraints = progress.get("constraints") or []
        action_desc, outcome_desc, success = executor(sub, constraints)

        step = memory.advance_plan_step(
            goal_id,
            action_description=action_desc,
            outcome_description=outcome_desc,
            success=success,
            episode_id=episode_id,
        )
        steps.append(step)
        if not success and stop_on_failure:
            break
        if step.get("done"):
            break

    final = memory.get_plan_progress(goal_id)
    ok = bool(
        final
        and final.get("status") == "completed"
        and final.get("completed") == final.get("total")
    )
    return PlanRunResult(
        goal_id=goal_id,
        steps=steps,
        final_plan=final,
        success=ok,
    )
