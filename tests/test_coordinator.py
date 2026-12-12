from __future__ import annotations

from typing import Any

import pytest

from disastermesh.coordinator import AGENT_ORDER, DisasterMeshCoordinator
from disastermesh.schemas import (
    CommunicationAssessment,
    DisasterAssessment,
    EmergencyAssessment,
    EvacuationAssessment,
    MedicalAssessment,
    ProposedAction,
    ResourceAssessment,
    WeatherAssessment,
)


class FakeAgent:
    def __init__(
        self,
        output: Any,
        calls: list[str],
        shared_findings: list[list[str]],
    ):
        self.output = output
        self.calls = calls
        self.shared_findings = shared_findings

    def invoke(self, task: str, context: dict[str, Any]) -> Any:
        self.calls.append(task)
        self.shared_findings.append(list(context["agent_findings"]))
        return self.output


def build_fake_coordinator():
    calls: list[str] = []
    shared_findings: list[list[str]] = []
    outputs = {
        "disaster_detection": DisasterAssessment(
            category="flood",
            severity="high",
            confidence=0.9,
            affected_area="Rivertown",
            immediate_hazards=["rising water"],
            rationale="Flooding was reported.",
        ),
        "weather_intelligence": WeatherAssessment(
            conditions="Not verified",
            severe_weather_risks=[],
            recommendations=["Check local forecasts."],
            data_source="No coordinates supplied",
        ),
        "emergency_response": EmergencyAssessment(
            priorities=["Life safety"],
            immediate_actions=["Contact local emergency services."],
            proposed_actions=[
                ProposedAction(
                    action="Issue evacuation order",
                    rationale="Flood risk may increase.",
                    priority="urgent",
                    impact="critical",
                ),
                ProposedAction(
                    action="Review available water supplies",
                    rationale="Check resource readiness.",
                    priority="medium",
                    impact="routine",
                ),
                ProposedAction(
                    action="Coordinate shelter access",
                    rationale="Shelter availability needs human confirmation.",
                    priority="high",
                    impact="significant",
                ),
            ],
            rationale="Prioritize immediate life safety.",
        ),
        "medical_assistance": MedicalAssessment(
            identified_needs=["first aid"],
            facilities=[],
            recommendations=["Verify local medical capacity."],
            limitations=["No facility data available."],
        ),
        "resource_management": ResourceAssessment(
            shortages=["shelter beds"],
            allocation_recommendations=["Confirm local inventory."],
            available_resources={},
            assumptions=[],
        ),
        "evacuation_planning": EvacuationAssessment(
            affected_locations=["Rivertown"],
            shelters=[],
            evacuation_options=["Follow instructions from local authorities."],
            safety_cautions=["Do not enter floodwater."],
            limitations=["No coordinates supplied."],
        ),
        "communication": CommunicationAssessment(
            situation_report_en="Flood reported; severity assessed as high.",
            situation_report_ur="سیلاب کی اطلاع ملی ہے؛ شدت زیادہ سمجھی گئی ہے۔",
            public_alert_en="Follow local emergency guidance.",
            public_alert_ur="مقامی ہنگامی ہدایات پر عمل کریں۔",
            information_gaps=["Water levels are unverified."],
        ),
    }
    agents = {
        name: FakeAgent(outputs[name], calls, shared_findings)
        for name in AGENT_ORDER
    }
    return DisasterMeshCoordinator(agents, history_limit=2), calls, shared_findings


def test_coordinate_runs_all_agents_in_order_and_shares_findings():
    coordinator, calls, shared_findings = build_fake_coordinator()

    report = coordinator.coordinate(
        {"description": "Flood reported", "location": "Rivertown"}
    )

    assert len(calls) == 7
    assert shared_findings[0] == []
    assert shared_findings[1] == ["disaster_detection"]
    assert shared_findings[-1] == list(AGENT_ORDER[:-1])
    assert report.detection.category == "flood"
    assert report.communication.situation_report_ur
    assert report.actions[0].status == "pending_approval"
    assert report.actions[1].status == "recommended"
    assert report.actions[2].status == "pending_approval"


def test_critical_action_requires_explicit_human_approval():
    coordinator, _, _ = build_fake_coordinator()
    report = coordinator.coordinate({"description": "Flood reported"})
    action = report.actions[0]

    approved = coordinator.approve_action(action.action_id, "Incident commander")

    assert approved.status == "approved"
    assert approved.reviewed_by == "Incident commander"
    with pytest.raises(ValueError, match="not awaiting"):
        coordinator.reject_action(action.action_id, "Another reviewer")


def test_rejected_action_records_reviewer():
    coordinator, _, _ = build_fake_coordinator()
    report = coordinator.coordinate({"description": "Flood reported"})

    rejected = coordinator.reject_action(report.actions[0].action_id, "Incident commander")

    assert rejected.status == "rejected"
    assert rejected.reviewed_by == "Incident commander"


def test_approval_rejects_blank_reviewer_and_unknown_action():
    coordinator, _, _ = build_fake_coordinator()
    report = coordinator.coordinate({"description": "Flood reported"})
    action_id = report.actions[0].action_id

    with pytest.raises(ValueError, match="identify"):
        coordinator.approve_action(action_id, " ")
    with pytest.raises(KeyError, match="Unknown action"):
        coordinator.reject_action("missing", "Reviewer")
