"""RDF/OWL semantic memory backed by RDFLib.

Stores goals, actions, outcomes, constraints, and episodes as a knowledge
graph that agents can query with SPARQL and persist across sessions.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import OWL, PROV, RDF, RDFS, XSD

# Formal Agent Semantic Memory Ontology (AGSMO) — see ontology/agsmo.ttl
ONTOLOGY_NS = "https://w3id.org/agsmo/ns#"
MEM = Namespace(ONTOLOGY_NS)
DEFAULT_ONTOLOGY = (
    Path(__file__).resolve().parents[3] / "ontology" / "agsmo.ttl"
)

GOAL_STATUSES = frozenset({"active", "completed", "failed", "abandoned"})


def _now() -> datetime:
    return datetime.now(UTC)


def _iso(dt: datetime | None = None) -> str:
    return (dt or _now()).isoformat()


def _uri(kind: str, uid: str | None = None) -> URIRef:
    return MEM[f"{kind}/{uid or uuid4().hex}"]


class SemanticMemory:
    """Structured long-term memory for agents using an RDF triple store.

    Parameters
    ----------
    ontology_path:
        Path to the OWL/Turtle ontology (loaded once at init).
    store_path:
        Optional Turtle file for load/save persistence.
    agent_id:
        Identifier for the default agent entity in the graph.
    """

    def __init__(
        self,
        ontology_path: str | Path | None = None,
        store_path: str | Path | None = None,
        agent_id: str = "default-agent",
    ) -> None:
        self.ontology_path = Path(ontology_path or DEFAULT_ONTOLOGY)
        self.store_path = Path(store_path) if store_path else None
        self.agent_id = agent_id

        self.graph = Graph()
        self.graph.bind("agsmo", MEM)
        self.graph.bind("mem", MEM)  # alias for older examples
        self.graph.bind("prov", PROV)
        self.graph.bind("owl", OWL)
        self.graph.bind("rdfs", RDFS)

        if self.ontology_path.exists():
            self.graph.parse(self.ontology_path, format="turtle")

        if self.store_path and self.store_path.exists():
            self.graph.parse(self.store_path, format="turtle")

        self._ensure_agent(agent_id)

    # ------------------------------------------------------------------
    # Agent / episode helpers
    # ------------------------------------------------------------------

    def _ensure_agent(self, agent_id: str) -> URIRef:
        uri = MEM[f"agent/{agent_id}"]
        if (uri, RDF.type, MEM.Agent) not in self.graph:
            self.graph.add((uri, RDF.type, MEM.Agent))
            self.graph.add((uri, RDF.type, PROV.Agent))
            self.graph.add((uri, MEM.description, Literal(f"Agent {agent_id}")))
        return uri

    def _link_episode(self, member: URIRef, episode_id: str) -> None:
        """Assert partOfEpisode and inverse includes (AGSMO 0.2 dual edges)."""
        episode = _uri("episode", episode_id)
        self.graph.add((member, MEM.partOfEpisode, episode))
        self.graph.add((episode, MEM.includes, member))

    def start_episode(self, description: str, episode_id: str | None = None) -> str:
        """Create a new episode (coherent session of goals/actions)."""
        eid = episode_id or uuid4().hex[:12]
        uri = _uri("episode", eid)
        self.graph.add((uri, RDF.type, MEM.Episode))
        self.graph.add((uri, MEM.description, Literal(description)))
        self.graph.add((uri, MEM.timestamp, Literal(_iso(), datatype=XSD.dateTime)))
        self._maybe_save()
        return eid

    # ------------------------------------------------------------------
    # Write API
    # ------------------------------------------------------------------

    def add_goal(
        self,
        description: str,
        *,
        status: str = "active",
        parent_goal_id: str | None = None,
        goal_id: str | None = None,
        constraints: list[str] | None = None,
        episode_id: str | None = None,
    ) -> str:
        """Add a goal (or subgoal) and optional constraints. Returns goal id.

        Parent links use dual edges ``hasSubGoal`` / ``subGoalOf`` (AGSMO 0.2).

        Raises
        ------
        ValueError
            Invalid status, unknown parent/episode, or goal id already in use.
        """
        if status not in GOAL_STATUSES:
            raise ValueError(
                f"Invalid goal status {status!r}; expected one of {sorted(GOAL_STATUSES)}"
            )
        if parent_goal_id is not None:
            self._require_goal(parent_goal_id)
        if episode_id is not None:
            self._require_episode(episode_id)

        gid = goal_id or uuid4().hex[:12]
        uri = _uri("goal", gid)
        if self._goal_uri_exists(uri):
            raise ValueError(f"Goal id already exists: {gid!r}")
        kind = MEM.SubGoal if parent_goal_id else MEM.Goal

        self.graph.add((uri, RDF.type, kind))
        self.graph.add((uri, MEM.description, Literal(description)))
        self.graph.add((uri, MEM.status, Literal(status)))
        self.graph.add((uri, MEM.timestamp, Literal(_iso(), datatype=XSD.dateTime)))

        if parent_goal_id:
            parent = _uri("goal", parent_goal_id)
            self.graph.add((parent, MEM.hasSubGoal, uri))
            self.graph.add((uri, MEM.subGoalOf, parent))

        if episode_id:
            self._link_episode(uri, episode_id)

        for text in constraints or []:
            self.add_constraint(text, goal_id=gid)

        self._maybe_save()
        return gid

    def add_constraint(self, description: str, *, goal_id: str | None = None) -> str:
        """Add a constraint; optionally attach it to a goal (dual hasConstraint/constrains)."""
        if goal_id is not None:
            self._require_goal(goal_id)
        cid = uuid4().hex[:12]
        uri = _uri("constraint", cid)
        self.graph.add((uri, RDF.type, MEM.Constraint))
        self.graph.add((uri, MEM.description, Literal(description)))
        self.graph.add((uri, MEM.timestamp, Literal(_iso(), datatype=XSD.dateTime)))
        if goal_id:
            goal = _uri("goal", goal_id)
            self.graph.add((goal, MEM.hasConstraint, uri))
            self.graph.add((uri, MEM.constrains, goal))
        self._maybe_save()
        return cid

    def add_action(
        self,
        description: str,
        *,
        goal_id: str | None = None,
        episode_id: str | None = None,
        agent_id: str | None = None,
        action_id: str | None = None,
        rationale: str | None = None,
    ) -> str:
        """Record an action performed by the agent. Returns action id.

        Writes dual edges: performedBy/performs, achievedBy/achieves,
        partOfEpisode/includes (AGSMO 0.2).

        Raises
        ------
        ValueError
            Unknown goal/episode, or action id already in use.
        """
        if goal_id is not None:
            self._require_goal(goal_id)
        if episode_id is not None:
            self._require_episode(episode_id)

        aid = action_id or uuid4().hex[:12]
        uri = _uri("action", aid)
        if self._action_uri_exists(uri):
            raise ValueError(f"Action id already exists: {aid!r}")
        agent = self._ensure_agent(agent_id or self.agent_id)

        self.graph.add((uri, RDF.type, MEM.Action))
        self.graph.add((uri, MEM.description, Literal(description)))
        self.graph.add((uri, MEM.timestamp, Literal(_iso(), datatype=XSD.dateTime)))
        self.graph.add((uri, MEM.performedBy, agent))
        self.graph.add((agent, MEM.performs, uri))
        # PROV-O activity link for provenance
        self.graph.add((uri, RDF.type, PROV.Activity))
        self.graph.add((uri, PROV.wasAssociatedWith, agent))

        if rationale:
            # Formal agsmo:rationale (explainability); avoid stuffing into description
            self.graph.add((uri, MEM.rationale, Literal(rationale)))

        if goal_id:
            goal = _uri("goal", goal_id)
            self.graph.add((goal, MEM.achievedBy, uri))
            self.graph.add((uri, MEM.achieves, goal))

        if episode_id:
            self._link_episode(uri, episode_id)

        self._maybe_save()
        return aid

    def add_outcome(
        self,
        description: str,
        *,
        action_id: str,
        success: bool = True,
        outcome_id: str | None = None,
    ) -> str:
        """Record the outcome of an action. Returns outcome id.

        Writes dual edges ``hasOutcome`` / ``outcomeOf`` (AGSMO 0.2).

        Raises
        ------
        ValueError
            Unknown ``action_id`` or outcome id already in use.
        """
        self._require_action(action_id)
        oid = outcome_id or uuid4().hex[:12]
        uri = _uri("outcome", oid)
        if (uri, RDF.type, MEM.Outcome) in self.graph:
            raise ValueError(f"Outcome id already exists: {oid!r}")
        action = _uri("action", action_id)

        self.graph.add((uri, RDF.type, MEM.Outcome))
        self.graph.add((uri, MEM.description, Literal(description)))
        self.graph.add((uri, MEM.success, Literal(success, datatype=XSD.boolean)))
        self.graph.add((uri, MEM.timestamp, Literal(_iso(), datatype=XSD.dateTime)))
        self.graph.add((action, MEM.hasOutcome, uri))
        self.graph.add((uri, MEM.outcomeOf, action))
        # PROV: outcome entity generated by activity
        self.graph.add((uri, RDF.type, PROV.Entity))
        self.graph.add((uri, PROV.wasGeneratedBy, action))

        self._maybe_save()
        return oid

    def set_goal_status(self, goal_id: str, status: str) -> None:
        """Update goal status (active, completed, failed, abandoned).

        Raises
        ------
        ValueError
            Unknown goal id or invalid status string.
        """
        if status not in GOAL_STATUSES:
            raise ValueError(
                f"Invalid goal status {status!r}; expected one of {sorted(GOAL_STATUSES)}"
            )
        uri = self._require_goal(goal_id)
        # Remove previous status literals
        for _, _, old in list(self.graph.triples((uri, MEM.status, None))):
            self.graph.remove((uri, MEM.status, old))
        self.graph.add((uri, MEM.status, Literal(status)))
        self._maybe_save()

    # ------------------------------------------------------------------
    # Multi-step planning
    # ------------------------------------------------------------------

    def create_plan(
        self,
        description: str,
        subgoals: list[str],
        *,
        constraints: list[str] | None = None,
        episode_id: str | None = None,
        goal_id: str | None = None,
    ) -> dict[str, Any]:
        """Create a root goal with ordered subgoals for multi-step planning.

        Returns a plan dict with parent goal id, subgoal ids (in order),
        and constraints. Subgoals get ``agsmo:stepIndex`` for stable ordering.
        """
        if not description or not description.strip():
            raise ValueError("Plan description must be non-empty")
        cleaned = [s.strip() for s in subgoals if s and str(s).strip()]
        if not cleaned:
            raise ValueError("Plan requires at least one subgoal")

        parent_id = self.add_goal(
            description.strip(),
            constraints=constraints,
            episode_id=episode_id,
            goal_id=goal_id,
        )
        sub_ids: list[str] = []
        for index, step in enumerate(cleaned):
            sid = self.add_goal(
                step,
                parent_goal_id=parent_id,
                episode_id=episode_id,
            )
            uri = _uri("goal", sid)
            self.graph.add(
                (uri, MEM.stepIndex, Literal(index, datatype=XSD.integer))
            )
            sub_ids.append(sid)

        self._maybe_save()
        return {
            "goal_id": parent_id,
            "description": description.strip(),
            "status": "active",
            "constraints": list(constraints or []),
            "subgoals": [
                {"id": sid, "description": cleaned[i], "status": "active", "step_index": i}
                for i, sid in enumerate(sub_ids)
            ],
        }

    def get_plan_progress(self, goal_id: str) -> dict[str, Any] | None:
        """Return progress for a plan (root goal): subgoals, counts, next step.

        Constraints on the root goal are included so agents can respect them
        while working any subgoal.
        """
        goal = self.get_goal(goal_id)
        if goal is None:
            return None

        ordered = self._ordered_subgoals(goal_id)
        total = len(ordered)
        completed = sum(1 for s in ordered if s["status"] == "completed")
        failed = sum(1 for s in ordered if s["status"] == "failed")
        next_sg = next((s for s in ordered if s["status"] == "active"), None)
        percent = int(round(100 * completed / total)) if total else 0
        all_done = total > 0 and all(
            s["status"] in {"completed", "failed", "abandoned"} for s in ordered
        )

        return {
            "goal_id": goal_id,
            "description": goal["description"],
            "status": goal["status"],
            "constraints": goal["constraints"],
            "subgoals": ordered,
            "completed": completed,
            "failed": failed,
            "total": total,
            "percent": percent,
            "next_subgoal": next_sg,
            "all_subgoals_done": all_done,
        }

    def next_open_subgoal(self, goal_id: str) -> dict[str, Any] | None:
        """Return the first active subgoal in plan order, or None."""
        progress = self.get_plan_progress(goal_id)
        if not progress:
            return None
        return progress.get("next_subgoal")

    def complete_subgoal(
        self,
        subgoal_id: str,
        *,
        status: str = "completed",
        auto_complete_parent: bool = True,
    ) -> dict[str, Any]:
        """Mark a subgoal done and optionally roll up the parent plan status.

        When every subgoal is terminal (completed/failed/abandoned):
        - all completed → parent ``completed``
        - any failed → parent ``failed``
        - otherwise (e.g. all abandoned) → parent ``abandoned``

        Raises
        ------
        ValueError
            Unknown subgoal id or invalid status.
        """
        if status not in GOAL_STATUSES:
            raise ValueError(
                f"Invalid status {status!r}; expected one of {sorted(GOAL_STATUSES)}"
            )
        self._require_goal(subgoal_id)
        self.set_goal_status(subgoal_id, status)
        result: dict[str, Any] = {
            "subgoal_id": subgoal_id,
            "status": status,
            "parent_goal_id": None,
            "parent_status": None,
            "plan": None,
        }

        parent_id = self._parent_goal_id(subgoal_id)
        if not parent_id:
            return result

        result["parent_goal_id"] = parent_id
        progress = self.get_plan_progress(parent_id)
        if not progress:
            return result

        parent_status = progress["status"]
        if auto_complete_parent and progress["all_subgoals_done"] and progress["total"] > 0:
            if progress["completed"] == progress["total"]:
                parent_status = "completed"
            elif progress["failed"] > 0:
                parent_status = "failed"
            else:
                parent_status = "abandoned"
            if parent_status != progress["status"]:
                self.set_goal_status(parent_id, parent_status)

        result["parent_status"] = parent_status
        result["plan"] = self.get_plan_progress(parent_id)
        return result

    def constraints_for(self, goal_id: str) -> list[str]:
        """Constraints on this goal plus those inherited from its parent plan."""
        seen: list[str] = []
        current: str | None = goal_id
        while current:
            detail = self.get_goal(current)
            if not detail:
                break
            for c in detail.get("constraints") or []:
                if c and c not in seen:
                    seen.append(c)
            current = self._parent_goal_id(current)
        return seen

    def advance_plan_step(
        self,
        plan_goal_id: str,
        *,
        action_description: str,
        outcome_description: str,
        rationale: str | None = None,
        success: bool = True,
        episode_id: str | None = None,
        complete_on_success: bool = True,
    ) -> dict[str, Any]:
        """Execute one plan step in the graph: next subgoal → action → outcome.

        Does not call an LLM; useful for scripted planners and reliable tests.
        On success (and ``complete_on_success``), marks the subgoal completed
        and rolls up the parent when the plan finishes.
        """
        progress = self.get_plan_progress(plan_goal_id)
        if progress is None:
            raise ValueError(f"No plan/goal found: {plan_goal_id}")
        nxt = progress.get("next_subgoal")
        if not nxt:
            return {
                "done": True,
                "plan": progress,
                "message": "No open subgoals; plan has no remaining active steps.",
            }

        constraints = progress["constraints"]
        if rationale is None and constraints:
            rationale = "Respecting plan constraints: " + "; ".join(constraints)

        action_id = self.add_action(
            action_description,
            goal_id=nxt["id"],
            rationale=rationale,
            episode_id=episode_id,
        )
        outcome_id = self.add_outcome(
            outcome_description,
            action_id=action_id,
            success=success,
        )

        completion: dict[str, Any] | None = None
        if success and complete_on_success:
            completion = self.complete_subgoal(nxt["id"], status="completed")
        elif not success:
            completion = self.complete_subgoal(nxt["id"], status="failed")

        return {
            "done": False,
            "subgoal": nxt,
            "action_id": action_id,
            "outcome_id": outcome_id,
            "constraints_applied": constraints,
            "completion": completion,
            "plan": self.get_plan_progress(plan_goal_id),
        }

    # ------------------------------------------------------------------
    # Read / query API
    # ------------------------------------------------------------------

    def query(self, sparql: str) -> list[dict[str, Any]]:
        """Run a SPARQL SELECT query; return list of binding dicts."""
        results = self.graph.query(sparql)
        rows: list[dict[str, Any]] = []
        for row in results:
            binding: dict[str, Any] = {}
            for var in results.vars or []:
                val = row[var]
                binding[str(var)] = self._serialize_term(val)
            rows.append(binding)
        return rows

    def get_active_goals(self, *, roots_only: bool = True) -> list[dict[str, str]]:
        """Return goals with status ``active``.

        Parameters
        ----------
        roots_only:
            If True (default), only root ``Goal`` instances (not ``SubGoal`` plan
            steps). If False, include active subgoals as well (legacy behaviour).
        """
        if roots_only:
            type_filter = """
          ?g a agsmo:Goal .
          FILTER NOT EXISTS { ?g a agsmo:SubGoal }
            """
        else:
            type_filter = """
          ?g a ?type .
          FILTER(?type = agsmo:Goal || ?type = agsmo:SubGoal)
            """
        sparql = f"""
        PREFIX agsmo: <{ONTOLOGY_NS}>
        SELECT ?id ?description ?status ?timestamp WHERE {{
          {type_filter}
          ?g agsmo:description ?description ;
             agsmo:status ?status .
          OPTIONAL {{ ?g agsmo:timestamp ?timestamp }}
          FILTER(STR(?status) = "active")
          BIND(REPLACE(STR(?g), "^.*/", "") AS ?id)
        }}
        ORDER BY ?timestamp
        """
        return [
            {
                "id": r["id"],
                "description": r["description"],
                "status": r["status"],
                "timestamp": r.get("timestamp") or "",
            }
            for r in self.query(sparql)
        ]

    def get_goal(self, goal_id: str) -> dict[str, Any] | None:
        """Fetch a single goal with subgoals, constraints, and linked actions."""
        uri = _uri("goal", goal_id)
        types = set(self.graph.objects(uri, RDF.type))
        if not types.intersection({MEM.Goal, MEM.SubGoal}):
            return None

        desc = self._literal(uri, MEM.description)
        if desc is None:
            return None

        status = self._literal(uri, MEM.status) or "unknown"
        subgoals = self._ordered_subgoals(goal_id)
        constraints = [
            self._literal(c, MEM.description) or ""
            for c in self.graph.objects(uri, MEM.hasConstraint)
        ]
        actions = []
        for a in self.graph.objects(uri, MEM.achievedBy):
            actions.append(
                {
                    "id": self._id_from_uri(a),
                    "description": self._literal(a, MEM.description) or "",
                    "rationale": self._action_rationale(a),
                }
            )
        return {
            "id": goal_id,
            "description": desc,
            "status": status,
            "subgoals": subgoals,
            "constraints": constraints,
            "actions": actions,
        }

    def recent_actions(self, limit: int = 10) -> list[dict[str, str]]:
        """Most recent actions (by timestamp string order)."""
        sparql = f"""
        PREFIX agsmo: <{ONTOLOGY_NS}>
        PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
        SELECT ?id ?description ?timestamp ?rationale WHERE {{
          ?a a agsmo:Action ;
             agsmo:description ?description .
          OPTIONAL {{ ?a agsmo:timestamp ?timestamp }}
          OPTIONAL {{ ?a agsmo:rationale ?rationale }}
          OPTIONAL {{ ?a rdfs:comment ?rationale }}
          BIND(REPLACE(STR(?a), "^.*/", "") AS ?id)
        }}
        ORDER BY DESC(?timestamp)
        LIMIT {int(limit)}
        """
        return self.query(sparql)

    def explain_action(self, action_id: str) -> str:
        """Answer 'why did you do X?' using graph provenance."""
        uri = _uri("action", action_id)
        desc = self._literal(uri, MEM.description)
        if desc is None:
            return f"No action found with id '{action_id}'."

        rationale = self._action_rationale(uri)
        ts = self._literal(uri, MEM.timestamp)

        # Goals this action was linked to
        goals = []
        for g in self.graph.subjects(MEM.achievedBy, uri):
            goals.append(self._literal(g, MEM.description) or self._id_from_uri(g))

        # Outcomes
        outcomes = []
        for o in self.graph.objects(uri, MEM.hasOutcome):
            od = self._literal(o, MEM.description) or ""
            ok = self._literal(o, MEM.success)
            outcomes.append(f"{od} (success={ok})")

        lines = [
            f"Action: {desc}",
            f"When: {ts or 'unknown'}",
        ]
        if rationale:
            lines.append(f"Rationale: {rationale}")
        if goals:
            lines.append("In service of goal(s): " + "; ".join(goals))
        if outcomes:
            lines.append("Outcome(s): " + "; ".join(outcomes))
        if not rationale and not goals:
            lines.append("No explicit rationale or goal link stored for this action.")
        return "\n".join(lines)

    def explain_goal(self, goal_id: str) -> str:
        """Explain progress and decisions for a goal (includes plan subgoals)."""
        goal = self.get_goal(goal_id)
        if not goal:
            return f"No goal found with id '{goal_id}'."

        lines = [
            f"Goal: {goal['description']}",
            f"Status: {goal['status']}",
        ]
        if goal["constraints"]:
            lines.append("Constraints: " + "; ".join(goal["constraints"]))
        if goal["subgoals"]:
            progress = self.get_plan_progress(goal_id)
            if progress and progress["total"] > 0:
                lines.append(
                    f"Plan progress: {progress['completed']}/{progress['total']} "
                    f"({progress['percent']}%)"
                )
            lines.append("Subgoals:")
            for sg in goal["subgoals"]:
                lines.append(f"  - [{sg['status']}] {sg['description']} ({sg['id']})")
                # Actions live on subgoals for multi-step plans
                child = self.get_goal(sg["id"])
                if child and child.get("actions"):
                    for a in child["actions"]:
                        r = f" — why: {a['rationale']}" if a["rationale"] else ""
                        lines.append(f"      · {a['description']}{r}")
        if goal["actions"]:
            lines.append("Actions taken:")
            for a in goal["actions"]:
                r = f" — why: {a['rationale']}" if a["rationale"] else ""
                lines.append(f"  - {a['description']}{r}")
        elif not goal["subgoals"]:
            lines.append("No actions recorded yet.")
        return "\n".join(lines)

    def memory_summary(self) -> str:
        """Compact text summary for injection into an agent system prompt."""
        active = self.get_active_goals(roots_only=True)
        recent = self.recent_actions(5)
        lines = ["## Semantic Memory Summary"]
        if active:
            lines.append("### Active goals")
            for g in active:
                lines.append(f"- [{g['id']}] {g['description']}")
            # Surface multi-step plan progress for roots that have subgoals
            root_ids = {g["id"] for g in active}
            planned = []
            for gid in root_ids:
                prog = self.get_plan_progress(gid)
                if prog and prog["total"] > 0:
                    planned.append(prog)
            if planned:
                lines.append("### Active plans")
                for p in planned:
                    nxt = p["next_subgoal"]
                    nxt_txt = (
                        f"next: [{nxt['id']}] {nxt['description']}"
                        if nxt
                        else "no open subgoals"
                    )
                    c_txt = (
                        f" constraints=[{'; '.join(p['constraints'])}]"
                        if p["constraints"]
                        else ""
                    )
                    lines.append(
                        f"- [{p['goal_id']}] {p['description']} "
                        f"({p['completed']}/{p['total']} done; {nxt_txt}){c_txt}"
                    )
        else:
            lines.append("### Active goals\n- (none)")
        if recent:
            lines.append("### Recent actions")
            for a in recent:
                lines.append(f"- [{a['id']}] {a['description']}")
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def save(self, path: str | Path | None = None) -> Path:
        """Serialize the full graph (ontology + instance data) to Turtle."""
        target = Path(path or self.store_path or "data/memory.ttl")
        target.parent.mkdir(parents=True, exist_ok=True)
        self.graph.serialize(destination=str(target), format="turtle")
        self.store_path = target
        return target

    def load(self, path: str | Path | None = None) -> None:
        """Load triples from a Turtle file into the graph."""
        source = Path(path or self.store_path or "data/memory.ttl")
        if not source.exists():
            raise FileNotFoundError(f"Memory store not found: {source}")
        self.graph.parse(source, format="turtle")
        self.store_path = source

    def triple_count(self) -> int:
        return len(self.graph)

    def _maybe_save(self) -> None:
        if self.store_path:
            self.save(self.store_path)

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _goal_uri_exists(self, uri: URIRef) -> bool:
        types = set(self.graph.objects(uri, RDF.type))
        return bool(types.intersection({MEM.Goal, MEM.SubGoal}))

    def _action_uri_exists(self, uri: URIRef) -> bool:
        return (uri, RDF.type, MEM.Action) in self.graph

    def _require_goal(self, goal_id: str) -> URIRef:
        uri = _uri("goal", goal_id)
        if not self._goal_uri_exists(uri):
            raise ValueError(f"Unknown goal id: {goal_id!r}")
        return uri

    def _require_action(self, action_id: str) -> URIRef:
        uri = _uri("action", action_id)
        if not self._action_uri_exists(uri):
            raise ValueError(f"Unknown action id: {action_id!r}")
        return uri

    def _require_episode(self, episode_id: str) -> URIRef:
        uri = _uri("episode", episode_id)
        if (uri, RDF.type, MEM.Episode) in self.graph:
            return uri
        raise ValueError(
            f"Unknown episode id: {episode_id!r}. "
            "Call start_episode(...) first or omit episode_id."
        )

    @staticmethod
    def _serialize_term(term: Any) -> str:
        if term is None:
            return ""
        if isinstance(term, Literal):
            return str(term)
        return str(term)

    def _literal(self, subject: URIRef, predicate: URIRef) -> str | None:
        for obj in self.graph.objects(subject, predicate):
            return str(obj)
        return None

    def _action_rationale(self, action: URIRef) -> str:
        """Prefer formal agsmo:rationale; fall back to legacy rdfs:comment."""
        return self._literal(action, MEM.rationale) or self._literal(action, RDFS.comment) or ""

    def _step_index(self, subject: URIRef) -> int | None:
        for obj in self.graph.objects(subject, MEM.stepIndex):
            try:
                return int(obj)
            except (TypeError, ValueError):
                return None
        return None

    def _ordered_subgoals(self, goal_id: str) -> list[dict[str, Any]]:
        uri = _uri("goal", goal_id)
        items: list[dict[str, Any]] = []
        for sg in self.graph.objects(uri, MEM.hasSubGoal):
            sid = self._id_from_uri(sg)
            idx = self._step_index(sg)
            items.append(
                {
                    "id": sid,
                    "description": self._literal(sg, MEM.description) or "",
                    "status": self._literal(sg, MEM.status) or "unknown",
                    "step_index": idx if idx is not None else 10**9,
                }
            )
        items.sort(key=lambda x: (x["step_index"], x["id"]))
        # Normalize missing indices for display
        for i, item in enumerate(items):
            if item["step_index"] == 10**9:
                item["step_index"] = i
        return items

    def _parent_goal_id(self, goal_id: str) -> str | None:
        child = _uri("goal", goal_id)
        # Prefer explicit inverse (AGSMO 0.2 dual write); fall back to reverse scan
        for parent in self.graph.objects(child, MEM.subGoalOf):
            return self._id_from_uri(parent)
        for parent in self.graph.subjects(MEM.hasSubGoal, child):
            return self._id_from_uri(parent)
        return None

    @staticmethod
    def _id_from_uri(uri: URIRef) -> str:
        s = str(uri)
        return s.rsplit("/", 1)[-1]
