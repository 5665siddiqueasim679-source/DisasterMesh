# DisasterMesh

DisasterMesh is a Python emergency-coordination prototype built with LangChain for agent creation, tool calling, structured outputs, and orchestration. It uses LangChain's classic tool-calling executor so the project does not use or depend on LangGraph. It runs seven specialist agents sequentially through a central coordinator; later agents receive the incident facts and earlier agents' findings.

The system provides decision support, not dispatch or authoritative emergency guidance. Verify reports and contact local emergency services. High-impact recommendations are marked `pending_approval` and are never executed by this project.

## Setup

Requires Python 3.11 or newer.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
```

Set credentials for one supported provider in `.env`:

| Provider | Required settings |
| --- | --- |
| Groq (default) | `DISASTERMESH_PROVIDER=groq`, `GROQ_API_KEY` |
| Gemini | `DISASTERMESH_PROVIDER=gemini`, `GOOGLE_API_KEY` |
| Ollama | `DISASTERMESH_PROVIDER=ollama`, `OLLAMA_BASE_URL`, `DISASTERMESH_MODEL` |

The configured model must support tool calling and structured output. Ollama models must also be pulled locally.

## Run

Submit an incident as a JSON object. Coordinates enable weather, earthquake, and nearby-facility lookups:

```powershell
disastermesh '{"description":"Flooding reported near the river after heavy rain","location":"Rivertown","latitude":40.7,"longitude":-73.9,"affected_population":120,"medical_needs":["first aid"],"available_resources":{"water":200,"food":80,"shelter_beds":30}}'
```

Or run the module with a report file:

```powershell
python -m disastermesh.cli incident.json
```

Output is a JSON `DisasterMeshReport`. Significant or critical actions, and any urgent action, are marked `pending_approval`. Call `approve_action(action_id, approved_by)` or `reject_action(action_id, rejected_by)` on the coordinator after review. Decisions exist only in process memory.

## Agents and tools

1. Disaster detection classifies incident type and severity.
2. Weather intelligence checks Open-Meteo when coordinates are supplied.
3. Emergency response prioritizes needs and proposes actions.
4. Medical assistance checks nearby hospitals and clinics using OpenStreetMap.
5. Resource management analyzes declared supplies and shortages.
6. Evacuation planning checks nearby shelters using OpenStreetMap.
7. Communication creates English and Urdu reports and alerts.

The disaster agent can query the public USGS earthquake feed. Weather, earthquake, and OpenStreetMap lookups are LangChain tools; they are only used when requested by their specialist agents. APIs are best-effort public sources and may be incomplete or unavailable. No route service or live inventory is implied.

## Development

```powershell
python -m pytest
```

Tests use fake specialist agents and do not require provider credentials or external API access.

## Web app

A FastAPI backend (`server/`) and React frontend (`frontend/`) add a dashboard with signup/login accounts. See `WINDOWS_SETUP.md`.
