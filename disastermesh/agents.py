"""LangChain-based specialist agents with typed outputs."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any

from langchain_classic.agents import AgentExecutor, create_tool_calling_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.output_parsers import PydanticOutputParser
from pydantic import BaseModel

from disastermesh.schemas import (
    AgentName,
    CommunicationAssessment,
    DisasterAssessment,
    EmergencyAssessment,
    EvacuationAssessment,
    MedicalAssessment,
    ResourceAssessment,
    WeatherAssessment,
)
from disastermesh.tools import (
    find_emergency_shelters,
    find_medical_facilities,
    get_recent_earthquakes,
    get_weather,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AgentDefinition:
    name: AgentName
    output_schema: type[BaseModel]
    system_prompt: str
    tools: tuple[Any, ...] = ()


AGENT_DEFINITIONS: tuple[AgentDefinition, ...] = (
    AgentDefinition(
        "disaster_detection",
        DisasterAssessment,
        "Classify the reported incident as earthquake, flood, wildfire, storm, or other. "
        "Assess severity as low, moderate, high, or critical, explain uncertainty, and "
        "identify immediate hazards. Use the USGS tool only when checking whether a "
        "reported earthquake has a relevant recent match; never treat unrelated events "
        "as confirmation.",
        (get_recent_earthquakes,),
    ),
    AgentDefinition(
        "weather_intelligence",
        WeatherAssessment,
        "Assess environmental conditions and weather-related risks. If latitude and "
        "longitude are provided, use the Open-Meteo tool and identify its data source. "
        "Do not invent observed weather or forecasts. If coordinates or data are "
        "unavailable, state that limitation and give only cautious general advice.",
        (get_weather,),
    ),
    AgentDefinition(
        "emergency_response",
        EmergencyAssessment,
        "Prioritize life safety, identify immediate response steps, and propose "
        "proportionate actions. Recommendations are advisory only. Mark any action "
        "that could direct evacuation, public warnings, emergency dispatch, or major "
        "resource commitment as significant or critical.",
    ),
    AgentDefinition(
        "medical_assistance",
        MedicalAssessment,
        "Identify likely medical support requirements and recommend appropriate "
        "assistance. When coordinates are present, use the OpenStreetMap tool to find "
        "nearby facilities. Never imply that a facility is open, staffed, or has "
        "capacity unless the input explicitly establishes it; list these as limitations.",
        (find_medical_facilities,),
    ),
    AgentDefinition(
        "resource_management",
        ResourceAssessment,
        "Compare incident needs against the supplies explicitly reported as available. "
        "Identify shortages and reasonable distribution priorities. Never invent "
        "inventory, delivery times, or local capacity; state assumptions.",
    ),
    AgentDefinition(
        "evacuation_planning",
        EvacuationAssessment,
        "Identify affected locations and cautious evacuation options. When coordinates "
        "are present, use the OpenStreetMap tool to find listed shelters. Do not claim "
        "that routes are safe, passable, or shelters operational without live verification. "
        "Include safety cautions and data limitations.",
        (find_emergency_shelters,),
    ),
    AgentDefinition(
        "communication",
        CommunicationAssessment,
        "Synthesize all prior agent findings into a clear, factual situation report "
        "and concise public alert in both English and Urdu. Preserve uncertainty and "
        "avoid presenting recommendations as confirmed actions. Do not add facts absent "
        "from the incident or earlier findings.",
    ),
)


class SpecialistAgent:
    """Gather tool data (if any), then produce the structured result without tools.

    Splitting the steps avoids models that try to "call" a tool named json when
    asked for JSON while tools are bound.
    """

    def __init__(self, definition: AgentDefinition, model: Any):
        self.name = definition.name
        self.output_schema = definition.output_schema
        self._parser = PydanticOutputParser(pydantic_object=definition.output_schema)
        tools = list(definition.tools)
        self._gather = None
        if tools:
            gather_prompt = ChatPromptTemplate.from_messages(
                [
                    (
                        "system",
                        f"{definition.system_prompt}\n"
                        "In this step only use your tools to collect facts, then reply "
                        "with a short plain-text summary of what the tools returned. "
                        "Do not output JSON.",
                    ),
                    ("human", "{input}"),
                    MessagesPlaceholder(variable_name="agent_scratchpad"),
                ]
            )
            agent = create_tool_calling_agent(model, tools, gather_prompt)
            self._gather = AgentExecutor(
                agent=agent, tools=tools, max_iterations=5, verbose=False
            )
        final_model = model
        if type(model).__name__ == "ChatGroq":
            final_model = model.bind(response_format={"type": "json_object"})
        final_prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    f"{definition.system_prompt}\n"
                    "Reply with ONLY one JSON object, no tool calls and no markdown, "
                    "following these format instructions:\n{format_instructions}",
                ),
                ("human", "{input}"),
            ]
        )
        self._final = final_prompt | final_model

    def invoke(self, task: str, context: dict[str, Any]) -> BaseModel:
        payload = json.dumps(
            {"task": task, "shared_context": context}, ensure_ascii=False, default=str
        )
        try:
            if self._gather is not None:
                notes = self._gather.invoke({"input": payload})["output"]
                payload += f"\n\nTool findings:\n{notes}"
            instructions = self._parser.get_format_instructions()
            structured = None
            for attempt in range(2):
                message = self._final.invoke(
                    {"input": payload, "format_instructions": instructions}
                )
                text = getattr(message, "content", message)
                try:
                    structured = self._parser.parse(str(text))
                    break
                except Exception:
                    if attempt == 1:
                        raise
        except Exception:
            logger.exception("Agent %s failed", self.name)
            raise
        if not isinstance(structured, self.output_schema):
            raise TypeError(
                f"Agent {self.name} did not return {self.output_schema.__name__}"
            )
        return structured


def build_agents(model: Any) -> dict[AgentName, SpecialistAgent]:
    """Build the seven specialists using the supplied LangChain chat model."""
    return {
        definition.name: SpecialistAgent(definition, model)
        for definition in AGENT_DEFINITIONS
    }
