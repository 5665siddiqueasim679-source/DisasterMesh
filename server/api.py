"""FastAPI layer over the original DisasterMesh coordinator (kept unmodified).

Adds SQLite persistence for incident reports and action decisions.
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from disastermesh.coordinator import DisasterMeshCoordinator
from disastermesh.schemas import IncidentInput

from server.auth import build_router, init_auth_tables, invite_required

DB_PATH = Path(os.getenv("DISASTERMESH_DB", "disastermesh.db"))
_lock = threading.Lock()
_coordinator: DisasterMeshCoordinator | None = None

app = FastAPI(title="DisasterMesh API", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],  # dev only; in production the UI is served from the same origin
    allow_methods=["*"],
    allow_headers=["*"],
)


def db() -> sqlite3.Connection:
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute(
        "CREATE TABLE IF NOT EXISTS incidents (id TEXT PRIMARY KEY, created_at TEXT, report TEXT)"
    )
    con.execute(
        "CREATE TABLE IF NOT EXISTS actions (action_id TEXT PRIMARY KEY, incident_id TEXT, data TEXT)"
    )
    init_auth_tables(con)
    cols = {r["name"] for r in con.execute("PRAGMA table_info(incidents)")}
    if "created_by" not in cols:  # migrate databases made before accounts existed
        con.execute("ALTER TABLE incidents ADD COLUMN created_by TEXT")
    return con


auth_router, current_user = build_router(db)
app.include_router(auth_router)
DEMO = os.getenv("DISASTERMESH_DEMO", "").lower() in {"1", "true", "yes"}


def get_coordinator():
    global _coordinator
    if _coordinator is None:
        if DEMO:  # no API key needed: offline sample agents for trying the UI
            from server.demo import build_demo_coordinator
            _coordinator = build_demo_coordinator()
        else:
            _coordinator = DisasterMeshCoordinator()  # reads GROQ_API_KEY from backend .env
    return _coordinator


@app.get("/api/health")
def health():
    return {"status": "ok", "demo": DEMO, "invite_required": invite_required(), "note": "Agents run sequentially; no live facility capacity."}


@app.post("/api/incidents")
def create_incident(incident: IncidentInput, user=Depends(current_user)):
    try:
        with _lock:  # coordinator keeps shared in-memory history
            report = get_coordinator().coordinate(incident)
    except RuntimeError as exc:  # e.g. missing API key / failed public data request
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Agent run failed: {exc}") from exc
    incident_id = str(uuid4())
    data = report.model_dump(mode="json")
    with db() as con:
        con.execute(
            "INSERT INTO incidents (id, created_at, report, created_by) VALUES (?,?,?,?)",
            (incident_id, data["generated_at"], json.dumps(data, ensure_ascii=False), user["name"]),
        )
        for a in data["actions"]:
            con.execute(
                "INSERT INTO actions VALUES (?,?,?)",
                (a["action_id"], incident_id, json.dumps(a, ensure_ascii=False)),
            )
    return {"id": incident_id, "report": data}


@app.get("/api/incidents")
def list_incidents(user=Depends(current_user)):
    with db() as con:
        rows = con.execute("SELECT id, report, created_by FROM incidents ORDER BY created_at DESC").fetchall()
        acts = {r["action_id"]: json.loads(r["data"]) for r in con.execute("SELECT * FROM actions")}
    out = []
    for r in rows:
        rep = json.loads(r["report"])
        rep["actions"] = [acts.get(a["action_id"], a) for a in rep["actions"]]
        out.append({"id": r["id"], "report": rep, "created_by": r["created_by"]})
    return out


def _decide(action_id: str, status: str, reviewer: str):  # reviewer = logged-in user
    with _lock, db() as con:
        row = con.execute("SELECT data FROM actions WHERE action_id=?", (action_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "Unknown action")
        action = json.loads(row["data"])
        if action["status"] != "pending_approval":
            raise HTTPException(409, "Action is not awaiting human approval")
        action.update(status=status, reviewed_by=reviewer.strip())
        con.execute("UPDATE actions SET data=? WHERE action_id=?", (json.dumps(action), action_id))
    return action


@app.post("/api/actions/{action_id}/approve")
def approve(action_id: str, user=Depends(current_user)):
    return _decide(action_id, "approved", user["name"])


@app.post("/api/actions/{action_id}/reject")
def reject(action_id: str, user=Depends(current_user)):
    return _decide(action_id, "rejected", user["name"])


# ---- production: serve the built React app from this same server ----
DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if DIST.is_dir():
    from fastapi.responses import FileResponse
    from fastapi.staticfiles import StaticFiles

    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            raise HTTPException(404, "Not found")
        f = (DIST / path).resolve()
        if path and f.is_file() and DIST in f.parents:
            return FileResponse(f)
        return FileResponse(DIST / "index.html")
