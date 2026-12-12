"""Account system: signup, login, logout, session tokens (stdlib only, no extra deps)."""
from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import time
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

SESSION_DAYS = 7
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ITERATIONS = 200_000
MAX_FAILS, WINDOW = 5, 15 * 60
_fails: dict[str, list[float]] = {}


def invite_required() -> bool:
    return bool(os.getenv("DISASTERMESH_INVITE_CODE", "").strip())


def _throttled(key: str) -> bool:
    now = time.time()
    _fails[key] = [t for t in _fails.get(key, []) if now - t < WINDOW]
    return len(_fails[key]) >= MAX_FAILS


def init_auth_tables(con: sqlite3.Connection) -> None:
    con.execute(
        "CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, "
        "email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, salt TEXT NOT NULL, "
        "role TEXT NOT NULL DEFAULT 'operator', created_at TEXT NOT NULL)"
    )
    con.execute(
        "CREATE TABLE IF NOT EXISTS sessions (token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL, expires_at TEXT NOT NULL)"
    )


def hash_password(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ITERATIONS).hex()


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class SignupIn(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    email: str = Field(max_length=120)
    password: str = Field(min_length=8, max_length=128)
    invite_code: str = Field(default="", max_length=100)


class LoginIn(BaseModel):
    email: str
    password: str


def build_router(get_db) -> tuple[APIRouter, callable]:
    router = APIRouter(prefix="/api/auth", tags=["auth"])

    def public(u) -> dict:
        return {"id": u["id"], "name": u["name"], "email": u["email"], "role": u["role"]}

    def new_session(con, user_id: int) -> str:
        token = secrets.token_urlsafe(32)
        exp = (datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)).isoformat()
        con.execute("INSERT INTO sessions VALUES (?,?,?)", (_token_hash(token), user_id, exp))
        return token

    def current_user(authorization: str | None = Header(default=None)):
        if not authorization or not authorization.lower().startswith("bearer "):
            raise HTTPException(401, "Login required")
        th = _token_hash(authorization[7:].strip())
        with get_db() as con:
            row = con.execute(
                "SELECT u.*, s.expires_at FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=?", (th,)
            ).fetchone()
            if row is None or datetime.fromisoformat(row["expires_at"]) < datetime.now(timezone.utc):
                if row is not None:
                    con.execute("DELETE FROM sessions WHERE token_hash=?", (th,))
                raise HTTPException(401, "Session expired, please login again")
            return row

    @router.post("/signup", status_code=201)
    def signup(body: SignupIn):
        email = body.email.strip().lower()
        code = os.getenv("DISASTERMESH_INVITE_CODE", "").strip()
        if code and not hmac.compare_digest(body.invite_code.strip(), code):
            raise HTTPException(403, "Invalid invite code")
        if not EMAIL_RE.match(email):
            raise HTTPException(422, "Enter a valid email address")
        if not re.search(r"[A-Za-z]", body.password) or not re.search(r"\d", body.password):
            raise HTTPException(422, "Password must contain letters and numbers")
        salt = secrets.token_hex(16)
        with get_db() as con:
            if con.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
                raise HTTPException(409, "An account with this email already exists")
            first = con.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
            cur = con.execute(
                "INSERT INTO users (name,email,password_hash,salt,role,created_at) VALUES (?,?,?,?,?,?)",
                (body.name.strip(), email, hash_password(body.password, salt), salt,
                 "admin" if first else "operator", datetime.now(timezone.utc).isoformat()),
            )
            user = con.execute("SELECT * FROM users WHERE id=?", (cur.lastrowid,)).fetchone()
            token = new_session(con, user["id"])
        return {"token": token, "user": public(user)}

    @router.post("/login")
    def login(body: LoginIn):
        email = body.email.strip().lower()
        if _throttled(email):
            raise HTTPException(429, "Too many failed attempts. Try again in 15 minutes.")
        with get_db() as con:
            user = con.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
            salt = user["salt"] if user else "00" * 16  # constant-ish work for unknown emails
            ok = hmac.compare_digest(hash_password(body.password, salt), user["password_hash"] if user else "x")
            if not user or not ok:
                _fails.setdefault(email, []).append(time.time())
                raise HTTPException(401, "Incorrect email or password")
            _fails.pop(email, None)
            token = new_session(con, user["id"])
        return {"token": token, "user": public(user)}

    @router.get("/me")
    def me(user=Depends(current_user)):
        return {"user": public(user)}

    @router.post("/logout")
    def logout(authorization: str | None = Header(default=None)):
        if authorization and authorization.lower().startswith("bearer "):
            with get_db() as con:
                con.execute("DELETE FROM sessions WHERE token_hash=?", (_token_hash(authorization[7:].strip()),))
        return {"ok": True}

    return router, current_user
