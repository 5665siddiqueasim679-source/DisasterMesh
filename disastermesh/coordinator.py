"""Sequential multi-agent coordinator and human approval gate."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Mapping
from uuid import uuid4

from pydantic import BaseModel

from disastermesh.agents import build_agents
from disastermesh.schemas import (
    ActionStatus,
    AgentName,
    CommunicationAssessment,
    DisasterAssessment,
    DisasterMeshReport,
    EmergencyAssessment,
    EvacuationAssessment,
    IncidentInput,
    MedicalAssessment,
    ResourceAssessment,
    WeatherAssessment,
)
from disastermesh.settings import build_chat_model

logger = logging.getLogger(__name__)

AGENT_ORDER: tuple[AgentName, ...] = (
    "disaster_detection",
    "weather_intelligence",
    "emergency_response",
    "medical_assistance",
    "resource_management",
    "evacuation_planning",
    "communication",
)

OUTPUT_FIELDS: dict[AgentName, str] = {
    "disaster_detection": "detection",
    "weather_intelligence": "weather",
    "emergency_response": "emergency_response",
    "medical_assistance": "medical_assistance",
    "resource_management": "resource_management",
    "evacuation_planning": "evacuation",
    "communication": "communication",
}

OUTPUT_TYPES: dict[AgentName, type[BaseModel]] = {
    "disaster_detection": DisasterAssessment,
    "weather_intelligence": WeatherAssessment,
    "emergency_response": EmergencyAssessment,
    "medical_assistance": MedicalAssessment,
    "resource_management": ResourceAssessment,
    "evacuation_planning": EvacuationAssessment,
    "communication": CommunicationAssessment,
}


class DisasterMeshCoordinator:
    """Run the specialist workflow and hold high-impact actions for human review."""

    def __init__(
        self,
        agents: Mapping[AgentName, Any] | None = None,
        *,
        model: Any | None = None,
        history_limit: int = 5,
    ):
        if history_limit < 0:
            raise ValueError("history_limit must be zero or greater")
        if agents is None:
            agents = build_agents(model if model is not None else build_chat_model())
        missing = set(AGENT_ORDER) - set(agents)
        if missing:
            raise ValueError(f"Missing specialist agents: {', '.join(sorted(missing))}")
        self._agents = dict(agents)
        self._history_limit = history_limit
        self._history: list[dict[str, str]] = []
        self._actions: dict[str, ActionStatus] = {}

    def coordinate(self, incident: IncidentInput | Mapping[str, Any]) -> DisasterMeshReport:
        """Analyze an incident in order and return one structured joint report."""
        incident_input = (
            incident if isinstance(incident, IncidentInput) else IncidentInput.model_validate(incident)
        )
        context: dict[str, Any] = {
            "incident": incident_input.model_dump(mode="json"),
            "conversation_history": self._history[-self._history_limit :]
            if self._history_limit
            else [],
            "agent_findings": {},
        }
        findings: dict[str, BaseModel] = {}
        try:
            for name in AGENT_ORDER:
                task = (
                    f"Analyze the incident as the {name.replace('_', ' ')} specialist. "
                    "Use the incident and prior shared findings; provide your assigned "
                    "structured output."
                )
                output = self._agents[name].invoke(task, context)
                expected_type = OUTPUT_TYPES[name]
                if not isinstance(output, expected_type):
                    raise TypeError(
                        f"{name} returned {type(output).__name__}; "
                        f"expected {expected_type.__name__}"
                    )
                findings[OUTPUT_FIELDS[name]] = output
                context["agent_findings"][name] = output.model_dump(mode="json")
        except Exception:
            logger.exception("DisasterMesh coordination failed")
            raise

        emergency = findings["emergency_response"]
        if not isinstance(emergency, EmergencyAssessment):
            raise TypeError("Emergency response output failed validation")
        actions = [
            self._register_action(action)
            for action in emergency.proposed_actions
        ]
        report = DisasterMeshReport(
            incident=incident_input,
            detection=findings["detection"],
            weather=findings["weather"],
            emergency_response=emergency,
            medical_assistance=findings["medical_assistance"],
            resource_management=findings["resource_management"],
            evacuation=findings["evacuation"],
            communication=findings["communication"],
            actions=actions,
            generated_at=datetime.now(timezone.utc).isoformat(),
        )
        self._history.append(
            {
                "incident": incident_input.description,
                "summary": report.communication.situation_report_en,
            }
        )
        return report

    def approve_action(self, action_id: str, approved_by: str) -> ActionStatus:
        """Approve a pending high-impact recommendation after human review."""
        if not approved_by.strip():
            raise ValueError("approved_by must identify the human approver")
        action = self._get_pending_action(action_id)
        updated = action.model_copy(
            update={"status": "approved", "reviewed_by": approved_by.strip()}
        )
        self._actions[action_id] = updated
        return updated

    def reject_action(self, action_id: str, rejected_by: str) -> ActionStatus:
        """Reject a pending high-impact recommendation after human review."""
        if not rejected_by.strip():
            raise ValueError("rejected_by must identify the human reviewer")
        action = self._get_pending_action(action_id)
        updated = action.model_copy(
            update={"status": "rejected", "reviewed_by": rejected_by.strip()}
        )
        self._actions[action_id] = updated
        return updated

    def _register_action(self, proposed: Any) -> ActionStatus:
        gated = proposed.impact != "routine" or proposed.priority == "urgent"
        action = ActionStatus(
            action_id=str(uuid4()),
            action=proposed.action,
            rationale=proposed.rationale,
            priority=proposed.priority,
            impact=proposed.impact,
            status="pending_approval" if gated else "recommended",
        )
        self._actions[action.action_id] = action
        return action

    def _get_pending_action(self, action_id: str) -> ActionStatus:
        action = self._actions.get(action_id)
        if action is None:
            raise KeyError(f"Unknown action ID: {action_id}")
        if action.status != "pending_approval":
            raise ValueError(f"Action {action_id} is not awaiting human approval")
        return action
