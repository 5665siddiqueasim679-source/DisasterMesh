"""Typed inputs and structured outputs shared by DisasterMesh agents."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


Severity = Literal["low", "moderate", "high", "critical"]
AgentName = Literal[
    "disaster_detection",
    "weather_intelligence",
    "emergency_response",
    "medical_assistance",
    "resource_management",
    "evacuation_planning",
    "communication",
]


class IncidentInput(BaseModel):
    description: str = Field(min_length=1, description="What has been reported")
    location: str | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    affected_population: int | None = Field(default=None, ge=0)
    medical_needs: list[str] = Field(default_factory=list)
    available_resources: dict[str, int] = Field(default_factory=dict)


class DisasterAssessment(BaseModel):
    category: Literal["earthquake", "flood", "wildfire", "storm", "other"]
    severity: Severity
    confidence: float = Field(ge=0, le=1)
    affected_area: str
    immediate_hazards: list[str]
    rationale: str


class WeatherAssessment(BaseModel):
    conditions: str
    severe_weather_risks: list[str]
    recommendations: list[str]
    data_source: str


class ProposedAction(BaseModel):
    action: str
    rationale: str
    priority: Literal["low", "medium", "high", "urgent"]
    impact: Literal["routine", "significant", "critical"]


class EmergencyAssessment(BaseModel):
    priorities: list[str]
    immediate_actions: list[str]
    proposed_actions: list[ProposedAction]
    rationale: str


class NearbyFacility(BaseModel):
    name: str
    facility_type: str
    distance_m: float | None = None
    latitude: float | None = None
    longitude: float | None = None


class MedicalAssessment(BaseModel):
    identified_needs: list[str]
    facilities: list[NearbyFacility]
    recommendations: list[str]
    limitations: list[str]


class ResourceAssessment(BaseModel):
    shortages: list[str]
    allocation_recommendations: list[str]
    available_resources: dict[str, int]
    assumptions: list[str]


class EvacuationAssessment(BaseModel):
    affected_locations: list[str]
    shelters: list[NearbyFacility]
    evacuation_options: list[str]
    safety_cautions: list[str]
    limitations: list[str]


class CommunicationAssessment(BaseModel):
    situation_report_en: str
    situation_report_ur: str
    public_alert_en: str
    public_alert_ur: str
    information_gaps: list[str]


class ActionStatus(BaseModel):
    action_id: str
    action: str
    rationale: str
    priority: Literal["low", "medium", "high", "urgent"]
    impact: Literal["routine", "significant", "critical"]
    status: Literal["recommended", "pending_approval", "approved", "rejected"]
    reviewed_by: str | None = None


class DisasterMeshReport(BaseModel):
    incident: IncidentInput
    detection: DisasterAssessment
    weather: WeatherAssessment
    emergency_response: EmergencyAssessment
    medical_assistance: MedicalAssessment
    resource_management: ResourceAssessment
    evacuation: EvacuationAssessment
    communication: CommunicationAssessment
    actions: list[ActionStatus]
    generated_at: str
