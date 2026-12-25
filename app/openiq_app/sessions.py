"""Persist the forward-only session state in short SQLite transactions."""

from contextlib import contextmanager
from datetime import UTC, datetime
import json
import secrets
import sqlite3


def now():
    return datetime.now(UTC).isoformat(timespec="milliseconds")


class ApiError(Exception):
    def __init__(self, status, code, message, **extra):
        self.status = status
        self.body = {"error": code, "message": message, **extra}


class Sessions:
    def __init__(self, path, form):
        self.path = path
        self.form = form
        self.manifest = form["form"]["manifest_hash"]
        self.n_practice = len(form["practice"])
        self.n_scored = len(form["scored"])
        path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        if not path.exists():
            path.touch(mode=0o600, exist_ok=True)
        with self.connect(write=True) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    manifest TEXT NOT NULL,
                    completed_at TEXT,
                    data TEXT NOT NULL
                )
            """)

    @contextmanager
    def connect(self, *, write=False):
        conn = sqlite3.connect(self.path, isolation_level=None, timeout=10)
        try:
            if write:
                conn.execute("BEGIN IMMEDIATE")
            yield conn
            if write:
                conn.commit()
        finally:
            # Closing rolls back an uncommitted transaction on exceptions.
            conn.close()

    def completed_count(self, conn):
        return conn.execute(
            "SELECT count(*) FROM sessions WHERE manifest = ? AND completed_at IS NOT NULL",
            (self.manifest,),
        ).fetchone()[0]

    def count(self):
        with self.connect() as conn:
            return self.completed_count(conn)

    def open_session(self, conn):
        """The unfinished sitting, if any. Scored items have been seen once its stage is scored."""
        row = conn.execute(
            "SELECT data FROM sessions WHERE manifest = ? AND completed_at IS NULL "
            "ORDER BY json_extract(data, '$.stage') = 'scored' DESC, rowid DESC LIMIT 1",
            (self.manifest,),
        ).fetchone()
        return json.loads(row[0]) if row else None

    def open_state(self):
        with self.connect() as conn:
            session = self.open_session(conn)
        return self.state(session) if session else None

    def create(self, device):
        with self.connect(write=True) as conn:
            # One sitting at a time: a second one would hide items already seen.
            unfinished = self.open_session(conn)
            if unfinished and unfinished["stage"] == "scored":
                raise ApiError(
                    409, "session_open", "Finish or end the unfinished session first", state=self.state(unfinished)
                )
            # Only practice has been seen here, so a fresh start replaces it.
            conn.execute("DELETE FROM sessions WHERE manifest = ? AND completed_at IS NULL", (self.manifest,))
            sid = secrets.token_urlsafe(24)
            session = {
                "id": sid,
                "stage": "practice",
                "index": 0,
                "token": secrets.token_urlsafe(24),
                "device": device,
                "prior_completed_sessions": self.completed_count(conn),
                "started_at": now(),
                "completed_at": None,
                "observations": [],
                "events": {"focus_loss": 0, "visibility_hidden": 0},
                "tasks": {},
            }
            conn.execute(
                "INSERT INTO sessions (id, manifest, data) VALUES (?, ?, ?)",
                (sid, self.manifest, json.dumps(session, allow_nan=False)),
            )
            return session

    def load(self, conn, sid):
        row = conn.execute(
            "SELECT data FROM sessions WHERE id = ? AND manifest = ?", (sid, self.manifest)
        ).fetchone()
        if row is None:
            raise ApiError(404, "session_not_found", "Session not found")
        return json.loads(row[0])

    def get(self, sid):
        with self.connect() as conn:
            return self.load(conn, sid)

    @contextmanager
    def change(self, sid):
        with self.connect(write=True) as conn:
            session = self.load(conn, sid)
            yield session
            conn.execute(
                "UPDATE sessions SET data = ?, completed_at = ? WHERE id = ?",
                (json.dumps(session, allow_nan=False), session["completed_at"], sid),
            )

    def state(self, session):
        stage = session["stage"]
        total = self.n_practice if stage == "practice" else self.n_scored
        return {
            "session_id": session["id"],
            "stage": stage,
            "position": min(session["index"] + 1, total),
            "total": total,
            "item_token": session["token"],
            "n_practice": self.n_practice,
            "n_scored": self.n_scored,
        }

    def current_item(self, session, token):
        if session["stage"] == "complete" or token != session["token"]:
            raise ApiError(409, "stale_item_token", "The item is no longer current", state=self.state(session))
        return self.form[session["stage"]][session["index"]]

    def advance(self, session):
        session["index"] += 1
        session["token"] = secrets.token_urlsafe(24)
        if session["stage"] == "practice" and session["index"] == self.n_practice:
            session["stage"] = "scored"
            session["index"] = 0
        elif session["stage"] == "scored" and session["index"] == self.n_scored:
            self.finish(session)

    def finish(self, session):
        if session["stage"] != "complete":
            session.update(stage="complete", index=self.n_scored - 1, token=None, completed_at=now())
