# DisasterMesh Command Center: Windows Setup

Requires Python 3.11+ and Node.js 18+. Open the project folder in VS Code
(the folder that contains `pyproject.toml`, `server`, `frontend`).

## 1. Backend  (Terminal 1)
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```
Open `.env` and set `GROQ_API_KEY=` (no spaces, no quotes). The model is
`openai/gpt-oss-120b`; if Groq says "model not found", try `openai/gpt-oss-20b`
or another tool-calling model from https://console.groq.com/docs/models.
```powershell
uvicorn server.api:app --port 8000
```
Check http://127.0.0.1:8000/api/health. Keep this terminal running.
Restart it after any change to `.env` or Python files.

## 2. Frontend  (Terminal 2, a second terminal)
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
cd frontend
npm install
npm run dev
```
Open http://localhost:5173. Both terminals must stay running.

## Accounts (login / signup)
- Open http://localhost:5173 and click **Create account**. Password needs 8+ characters with letters and numbers.
- The **first** account becomes `admin`; later accounts are `operator`. Everyone logged in can report incidents and approve/reject actions; the reviewer name is taken from the account automatically.
- Passwords are stored as salted PBKDF2 hashes in `disastermesh.db`; sessions last 7 days. Old databases are upgraded automatically.
- Forgot the password? Delete `disastermesh.db` (this also deletes saved incidents) and sign up again.

## Try it without a Groq key (demo mode)
```powershell
$env:DISASTERMESH_DEMO = "1"
uvicorn server.api:app --port 8000
```
Reports then come from offline rule-based sample agents (clearly marked DEMO in the UI), not real AI.

## Test incident
Description `Heavy rain flooding near the canal, several houses under water`,
Location `Sahiwal`, Latitude `30.6682`, Longitude `73.1114`, Affected `150`,
Medical needs `first aid, drinking water`, Water 200, Food 80, Shelter beds 30.
A run takes 1 to 2 minutes (seven agents run one after another).

## Troubleshooting
- "Backend not reachable" / 500 error: terminal 1 is not running.
- `model_not_found`: change `DISASTERMESH_MODEL` in `.env`, restart backend.
- "Public data request failed" / 502: a free public server (OpenStreetMap) was busy;
  tools retry and fall back, and the report notes the limitation. Run again later.
- Map facilities empty: OpenStreetMap listings were unavailable or none exist nearby.

## Notes and limitations (also shown in the UI)
- Incidents and approve/reject decisions persist in `disastermesh.db` (SQLite).
- Agents run sequentially; facility listings do not confirm availability or capacity;
  no safe-route calculation; weather via the Open-Meteo LangChain tool (no MCP).
- Approvals record a human decision only. Nothing is ever executed or sent.
- The Groq key lives only in the backend `.env`. Never commit `.env`.
- Tests: `python -m pytest` (original coordinator tests + account/API tests).
