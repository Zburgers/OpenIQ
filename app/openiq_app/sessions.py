"""Persist the forward-only session state in short SQLite transactions."""

from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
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

            conn.execute("""
                CREATE TABLE IF NOT EXISTS personality_results (
                    id TEXT PRIMARY KEY,
                    completed_at TEXT NOT NULL,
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
            started = now()
            reviewed = conn.execute(
                "SELECT 1 FROM sessions WHERE manifest = ? AND completed_at IS NOT NULL "
                "AND json_extract(data, '$.reviewed_at') IS NOT NULL LIMIT 1",
                (self.manifest,),
            ).fetchone()
            session = {
                "id": sid,
                "stage": "practice",
                "index": 0,
                "token": secrets.token_urlsafe(24),
                "device": device,
                "prior_completed_sessions": self.completed_count(conn),
                "started_at": started,
                "item_started_at": started,
                "retake_after_review": reviewed is not None,
                "timeline": [],
                "completed_at": None,
                "observations": [],
                "practice_observations": [],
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

    def record_answer(self, session, response, rt_ms, toggles, correct):
        ended_at = now()
        stage = session["stage"]
        n = session["index"] + 1
        record_event(session, f"{stage}_answer", f"Item {n}, {rt_ms / 1000:.1f} s", ended_at)
        started_at = session.get("item_started_at")
        if started_at is None:
            ended = datetime.fromisoformat(ended_at)
            started = datetime.fromisoformat(session["started_at"])
            fallback_ms = min(rt_ms, max(0, (ended - started).total_seconds() * 1000))
            started_at = (ended - timedelta(milliseconds=fallback_ms)).isoformat(timespec="milliseconds")
        key = "observations" if stage == "scored" else "practice_observations"
        session.setdefault(key, []).append({
            "correct": int(correct), "skipped": response is None, "rt_ms": rt_ms,
            "response": response, "started_at": started_at, "ended_at": ended_at,
            "toggles": toggles,
        })
        self.advance(session, ended_at)

    def advance(self, session, at):
        session["item_started_at"] = at
        session["index"] += 1
        session["token"] = secrets.token_urlsafe(24)
        if session["stage"] == "practice" and session["index"] == self.n_practice:
            session["stage"] = "scored"
            session["index"] = 0
        elif session["stage"] == "scored" and session["index"] == self.n_scored:
            self.finish(session, at)

    def finish(self, session, at=None):
        if session["stage"] != "complete":
            session.update(stage="complete", index=self.n_scored - 1, token=None, completed_at=at or now())

    def completed(self):
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT data FROM sessions WHERE manifest = ? AND completed_at IS NOT NULL "
                "ORDER BY completed_at DESC, rowid DESC",
                (self.manifest,),
            ).fetchall()
        return [json.loads(row[0]) for row in rows]

    def save_personality(self, result):
        result_id, completed = secrets.token_urlsafe(24), now()
        with self.connect(write=True) as conn:
            conn.execute(
                "INSERT INTO personality_results (id, completed_at, data) VALUES (?, ?, ?)",
                (result_id, completed, json.dumps(result, allow_nan=False)),
            )
        return result_id

    def personality_result(self, result_id):
        with self.connect() as conn:
            row = conn.execute(
                "SELECT id, completed_at, data FROM personality_results WHERE id = ?", (result_id,)
            ).fetchone()
        if row is None:
            raise ApiError(404, "personality_result_not_found", "Personality result not found")
        return self.decode_personality(row)

    def personality_results(self):
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT id, completed_at, data FROM personality_results ORDER BY completed_at DESC, rowid DESC"
            ).fetchall()
        return [self.decode_personality(row) for row in rows]

    @staticmethod
    def decode_personality(row):
        result_id, completed, data = row
        return {**json.loads(data), "id": result_id, "completed_at": completed}


def record_event(session, event, detail, at=None):
    session.setdefault("timeline", []).append({"at": at or now(), "event": event, "detail": detail})
