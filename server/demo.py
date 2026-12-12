"""Offline demo agents (DISASTERMESH_DEMO=1). Rule-based, NOT AI: only for trying the UI without an API key."""
from __future__ import annotations

import hashlib
import math

from disastermesh.coordinator import AGENT_ORDER, DisasterMeshCoordinator
from disastermesh.schemas import (
    CommunicationAssessment, DisasterAssessment, EmergencyAssessment, EvacuationAssessment,
    MedicalAssessment, NearbyFacility, ProposedAction, ResourceAssessment, WeatherAssessment,
)

KEYWORDS = {
    "flood": ("flood", "water", "rain", "canal", "river", "sailab"),
    "earthquake": ("earthquake", "quake", "tremor", "zalzala"),
    "wildfire": ("fire", "wildfire", "smoke"),
    "storm": ("storm", "wind", "cyclone", "hail", "lightning"),
}


def _classify(text: str) -> str:
    t = text.lower()
    return next((k for k, words in KEYWORDS.items() if any(w in t for w in words)), "other")


def _severity(pop: int | None) -> str:
    pop = pop or 0
    return "critical" if pop >= 1000 else "high" if pop >= 200 else "moderate" if pop >= 50 else "low"


def _facilities(inc: dict, kind: str, names: list[str]) -> list[NearbyFacility]:
    if inc.get("latitude") is None or inc.get("longitude") is None:
        return []
    seed = int(hashlib.md5((inc["description"] + kind).encode()).hexdigest()[:8], 16)
    out = []
    for n, name in enumerate(names):
        ang, dist = (seed >> (n * 3)) % 360, 700 + 650 * n
        out.append(NearbyFacility(
            name=name, facility_type=kind, distance_m=dist,
            latitude=inc["latitude"] + math.sin(math.radians(ang)) * dist / 111_000,
            longitude=inc["longitude"] + math.cos(math.radians(ang)) * dist / 111_000,
        ))
    return out


class DemoAgent:
    def __init__(self, name: str):
        self.name = name

    def invoke(self, task: str, context: dict):
        inc, found = context["incident"], context["agent_findings"]
        place = inc.get("location") or "reported area"
        cat = found.get("disaster_detection", {}).get("category", "other")
        sev = found.get("disaster_detection", {}).get("severity", "low")
        n = self.name
        if n == "disaster_detection":
            c = _classify(inc["description"])
            return DisasterAssessment(category=c, severity=_severity(inc.get("affected_population")), confidence=0.6,
                affected_area=place, immediate_hazards=[f"{c} related hazards", "disrupted access"],
                rationale="DEMO MODE: keyword and population rules, not an AI assessment.")
        if n == "weather_intelligence":
            return WeatherAssessment(conditions="Demo mode: live weather not queried", severe_weather_risks=[],
                recommendations=["Check the official local forecast."], data_source="demo (no external call)")
        if n == "emergency_response":
            acts = [ProposedAction(action=f"Issue public advisory for {place}", rationale="Residents need clear instructions.", priority="high", impact="significant"),
                    ProposedAction(action="Open nearest shelter for affected families", rationale="Protect displaced people.", priority="urgent", impact="critical"),
                    ProposedAction(action="Log needs and resource levels hourly", rationale="Keep the picture current.", priority="medium", impact="routine")]
            return EmergencyAssessment(priorities=["Life safety", "Medical access", "Shelter"],
                immediate_actions=["Contact local emergency services (1122 in Pakistan)."], proposed_actions=acts, rationale="Demo rules.")
        if n == "medical_assistance":
            return MedicalAssessment(identified_needs=inc.get("medical_needs") or ["not specified"],
                facilities=_facilities(inc, "hospital", ["Demo District Hospital", "Demo Rural Health Centre"]),
                recommendations=["Stage first-aid teams near the affected area."], limitations=["Demo facilities are fictional."])
        if n == "resource_management":
            res, pop = inc.get("available_resources") or {}, inc.get("affected_population") or 0
            short = [f"{k}: {v} available for {pop} people" for k, v in res.items() if pop and v < pop]
            return ResourceAssessment(shortages=short, allocation_recommendations=["Prioritise children, elderly and the injured."],
                available_resources=res, assumptions=["Figures are reporter-declared, one unit per person."])
        if n == "evacuation_planning":
            return EvacuationAssessment(affected_locations=[place], shelters=_facilities(inc, "shelter", ["Demo Government School Shelter", "Demo Community Hall"]),
                evacuation_options=["Move people to higher or safer ground nearby."], safety_cautions=["Route safety is not verified."],
                limitations=["Demo facilities are fictional."])
        return CommunicationAssessment(
            situation_report_en=f"DEMO: {sev} {cat} reported at {place}; about {inc.get('affected_population') or 'unknown'} people affected.",
            situation_report_ur=f"ڈیمو: {place} میں {cat} کی اطلاع ہے، شدت: {sev}۔",
            public_alert_en=f"Alert for {place}: follow local authority instructions and move to safety if told.",
            public_alert_ur=f"{place} کے لیے انتباہ: مقامی حکام کی ہدایات پر عمل کریں۔",
            information_gaps=["Road conditions", "Shelter capacity"])


def build_demo_coordinator() -> DisasterMeshCoordinator:
    return DisasterMeshCoordinator(agents={n: DemoAgent(n) for n in AGENT_ORDER})
