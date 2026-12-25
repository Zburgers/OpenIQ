"""Persist the forward-only session state in short SQLite transactions."""

from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
import json
import secrets
import sqlite3


def now():
    return datetime.now(UTC).isoformat(timespec="milliseconds")


DEFAULT_PROFILE = "Me"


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
            self.prepare_profiles(conn)

    def prepare_profiles(self, conn):
        conn.execute("""
            CREATE TABLE IF NOT EXISTS profiles (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                created_at TEXT NOT NULL,
                active INTEGER NOT NULL
            )
        """)
        for table in ("sessions", "personality_results"):
            if "profile" not in {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN profile TEXT")
        # NULL until the person joins the group on the People page.
        if "sharing" not in {row[1] for row in conn.execute("PRAGMA table_info(profiles)")}:
            conn.execute("ALTER TABLE profiles ADD COLUMN sharing TEXT")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS task_results (
                id TEXT PRIMARY KEY,
                profile TEXT NOT NULL,
                task TEXT NOT NULL,
                completed_at TEXT NOT NULL,
                score REAL NOT NULL,
                data TEXT NOT NULL
            )
        """)
        conn.execute("CREATE TABLE IF NOT EXISTS friends (id TEXT PRIMARY KEY, added_at TEXT NOT NULL, card TEXT NOT NULL)")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS ratings (
                rater TEXT NOT NULL,
                target TEXT NOT NULL,
                rater_name TEXT NOT NULL,
                completed_at TEXT NOT NULL,
                answers TEXT NOT NULL,
                PRIMARY KEY (rater, target)
            )
        """)
        if conn.execute("SELECT 1 FROM profiles LIMIT 1").fetchone() is None:
            self.insert_profile(conn, DEFAULT_PROFILE)
        # Results saved before profiles existed belong to whoever is using the app now.
        active = self.active_profile(conn)["id"]
        for table in ("sessions", "personality_results"):
            conn.execute(f"UPDATE {table} SET profile = ? WHERE profile IS NULL", (active,))

    @contextmanager
    def connect(self, *, write=False):
        conn = sqlite3.connect(self.path, isolation_level=None, timeout=10)
        try:
            if write:
                # Deleted answers are overwritten, not just unlinked.
                conn.execute("PRAGMA secure_delete = ON")
                conn.execute("BEGIN IMMEDIATE")
            yield conn
            if write:
                conn.commit()
        finally:
            # Closing rolls back an uncommitted transaction on exceptions.
            conn.close()

    # ---------- profiles

    @staticmethod
    def insert_profile(conn, name):
        conn.execute("UPDATE profiles SET active = 0")
        conn.execute(
            "INSERT INTO profiles (id, name, created_at, active) VALUES (?, ?, ?, 1)",
            (secrets.token_urlsafe(9), name, now()),
        )

    @staticmethod
    def active_profile(conn):
        profile_id, name = conn.execute("SELECT id, name FROM profiles WHERE active = 1").fetchone()
        return {"id": profile_id, "name": name}

    @staticmethod
    def require_profile(conn, profile_id):
        if conn.execute("SELECT 1 FROM profiles WHERE id = ?", (profile_id,)).fetchone() is None:
            raise ApiError(404, "profile_not_found", "That profile no longer exists")

    def writing_profile(self, conn, expected):
        """The active profile. A page opened under another one must not save into it."""
        active = self.active_profile(conn)["id"]
        if expected is not None and expected != active:
            raise ApiError(
                409, "profile_changed", "Another tab switched to a different profile. Switch back to save this"
            )
        return active

    def profile(self):
        with self.connect() as conn:
            return self.active_profile(conn)

    def profiles(self):
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT p.id, p.name, p.created_at, p.active,
                    (SELECT count(*) FROM sessions s
                        WHERE s.profile = p.id AND s.manifest = :manifest AND s.completed_at IS NOT NULL),
                    (SELECT count(*) FROM personality_results r WHERE r.profile = p.id),
                    EXISTS (SELECT 1 FROM sessions s
                        WHERE s.profile = p.id AND s.manifest = :manifest AND s.completed_at IS NULL),
                    (SELECT count(*) FROM task_results t WHERE t.profile = p.id), p.sharing
                FROM profiles p ORDER BY p.rowid
                """,
                {"manifest": self.manifest},
            ).fetchall()
        return [
            {
                "id": row[0], "name": row[1], "created_at": row[2], "active": bool(row[3]),
                "n_reasoning": row[4], "n_personality": row[5], "unfinished": bool(row[6]),
                "n_tasks": row[7], "sharing": json.loads(row[8]) if row[8] else None,
            }
            for row in rows
        ]

    def add_profile(self, name):
        with self.connect(write=True) as conn:
            taken = {row[0].casefold() for row in conn.execute("SELECT name FROM profiles")}
            if name.casefold() in taken:
                raise ApiError(409, "profile_exists", "There is already a profile with that name")
            self.insert_profile(conn, name)
            return self.active_profile(conn)

    def switch_profile(self, profile_id):
        with self.connect(write=True) as conn:
            self.require_profile(conn, profile_id)
            conn.execute("UPDATE profiles SET active = (id = ?)", (profile_id,))
            return self.active_profile(conn)

    def delete_profile(self, profile_id):
        """Remove a profile with everything saved under it. One profile always remains."""
        with self.connect(write=True) as conn:
            self.require_profile(conn, profile_id)
            for table in ("sessions", "personality_results", "task_results"):
                conn.execute(f"DELETE FROM {table} WHERE profile = ?", (profile_id,))
            conn.execute("DELETE FROM ratings WHERE rater = ? OR target = ?", (profile_id, profile_id))
            conn.execute("DELETE FROM profiles WHERE id = ?", (profile_id,))
            if conn.execute("SELECT 1 FROM profiles WHERE active = 1").fetchone() is None:
                first = conn.execute("SELECT id FROM profiles ORDER BY rowid LIMIT 1").fetchone()
                if first is None:
                    self.insert_profile(conn, DEFAULT_PROFILE)
                else:
                    conn.execute("UPDATE profiles SET active = 1 WHERE id = ?", first)
            return self.active_profile(conn)

    def require_visible(self, conn, table, row_id):
        """Results open only under the profile they belong to, so nobody reads another person's as their own."""
        row = conn.execute(
            f"SELECT p.name, p.active FROM {table} t JOIN profiles p ON p.id = t.profile WHERE t.id = ?", (row_id,)
        ).fetchone()
        if row and not row[1]:
            raise ApiError(409, "other_profile", f"This belongs to the profile {row[0]}. Switch to it to open this")

    # ---------- reasoning sessions

    def completed_count(self, conn):
        return conn.execute(
            "SELECT count(*) FROM sessions WHERE manifest = ? AND profile = ? AND completed_at IS NOT NULL",
            (self.manifest, self.active_profile(conn)["id"]),
        ).fetchone()[0]

    def count(self):
        with self.connect() as conn:
            return self.completed_count(conn)

    def open_session(self, conn):
        """The active profile's unfinished sitting, if any. Scored items have been seen once its stage is scored."""
        row = conn.execute(
            "SELECT data FROM sessions WHERE manifest = ? AND profile = ? AND completed_at IS NULL "
            "ORDER BY json_extract(data, '$.stage') = 'scored' DESC, rowid DESC LIMIT 1",
            (self.manifest, self.active_profile(conn)["id"]),
        ).fetchone()
        return json.loads(row[0]) if row else None

    def open_state(self):
        with self.connect() as conn:
            session = self.open_session(conn)
        return self.state(session) if session else None

    def create(self, device, expected_profile=None):
        with self.connect(write=True) as conn:
            profile = self.writing_profile(conn, expected_profile)
            # One sitting at a time: a second one would hide items already seen.
            unfinished = self.open_session(conn)
            if unfinished and unfinished["stage"] == "scored":
                raise ApiError(
                    409, "session_open", "Finish or end the unfinished session first", state=self.state(unfinished)
                )
            # Only practice has been seen here, so a fresh start replaces it.
            conn.execute(
                "DELETE FROM sessions WHERE manifest = ? AND profile = ? AND completed_at IS NULL",
                (self.manifest, profile),
            )
            sid = secrets.token_urlsafe(24)
            started = now()
            reviewed = conn.execute(
                "SELECT 1 FROM sessions WHERE manifest = ? AND profile = ? AND completed_at IS NOT NULL "
                "AND json_extract(data, '$.reviewed_at') IS NOT NULL LIMIT 1",
                (self.manifest, profile),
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
                "INSERT INTO sessions (id, manifest, data, profile) VALUES (?, ?, ?, ?)",
                (sid, self.manifest, json.dumps(session, allow_nan=False), profile),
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

    def view(self, sid):
        with self.connect() as conn:
            self.require_visible(conn, "sessions", sid)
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

    def completed(self, profile=None):
        """Finished sittings of one profile, the active one by default, newest first."""
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT data FROM sessions WHERE manifest = ? AND profile = ? AND completed_at IS NOT NULL "
                "ORDER BY completed_at DESC, rowid DESC",
                (self.manifest, profile or self.active_profile(conn)["id"]),
            ).fetchall()
        return [json.loads(row[0]) for row in rows]

    # ---------- cognitive tests

    def save_task(self, task, score, data, expected_profile=None):
        with self.connect(write=True) as conn:
            profile = self.writing_profile(conn, expected_profile)
            conn.execute(
                "INSERT INTO task_results (id, profile, task, completed_at, score, data) VALUES (?, ?, ?, ?, ?, ?)",
                (secrets.token_urlsafe(12), profile, task, now(), score, json.dumps(data, allow_nan=False)),
            )

    def task_results(self, profile=None):
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT task, completed_at, score, json_extract(data, '$.summary') FROM task_results "
                "WHERE profile = ? ORDER BY completed_at DESC, rowid DESC",
                (profile or self.active_profile(conn)["id"],),
            ).fetchall()
        return [
            {"task": row[0], "completed_at": row[1], "score": row[2], "summary": json.loads(row[3])} for row in rows
        ]

    # ---------- people

    def set_sharing(self, sharing, expected_profile=None):
        """What the active profile shows to the group. None leaves the group."""
        with self.connect(write=True) as conn:
            profile = self.writing_profile(conn, expected_profile)
            conn.execute(
                "UPDATE profiles SET sharing = ? WHERE id = ?", (json.dumps(sharing) if sharing else None, profile)
            )

    def friends(self):
        with self.connect() as conn:
            return [json.loads(row[0]) for row in conn.execute("SELECT card FROM friends ORDER BY rowid")]

    def save_friend(self, card):
        with self.connect(write=True) as conn:
            if conn.execute("SELECT 1 FROM profiles WHERE id = ?", (card["id"],)).fetchone():
                raise ApiError(409, "own_code", "That code belongs to a profile on this computer")
            conn.execute(
                "INSERT INTO friends (id, added_at, card) VALUES (?, ?, ?) "
                "ON CONFLICT (id) DO UPDATE SET card = excluded.card",
                (card["id"], now(), json.dumps(card, allow_nan=False)),
            )

    def delete_friend(self, friend_id):
        with self.connect(write=True) as conn:
            if not conn.execute("DELETE FROM friends WHERE id = ?", (friend_id,)).rowcount:
                raise ApiError(404, "person_not_found", "That person is not in the group")
            conn.execute("DELETE FROM ratings WHERE rater = ? OR target = ?", (friend_id, friend_id))

    def save_rating(self, target, answers, rater=None, expected_profile=None):
        """rater is (id, name) for a rating that came in as a code, else the active profile rates."""
        with self.connect(write=True) as conn:
            if rater is None:
                self.writing_profile(conn, expected_profile)
                active = self.active_profile(conn)
                rater = (active["id"], active["name"])
            if rater[0] == target:
                raise ApiError(409, "self_rating", "You cannot rate yourself")
            conn.execute(
                "INSERT OR REPLACE INTO ratings (rater, target, rater_name, completed_at, answers) VALUES (?, ?, ?, ?, ?)",
                (rater[0], target, rater[1], now(), json.dumps(answers)),
            )

    def ratings(self):
        with self.connect() as conn:
            rows = conn.execute("SELECT rater, target, rater_name, answers FROM ratings ORDER BY completed_at").fetchall()
        return [{"rater": r[0], "target": r[1], "rater_name": r[2], "answers": json.loads(r[3])} for r in rows]

    def save_personality(self, result, expected_profile=None):
        result_id, completed = secrets.token_urlsafe(24), now()
        with self.connect(write=True) as conn:
            profile = self.writing_profile(conn, expected_profile)
            conn.execute(
                "INSERT INTO personality_results (id, completed_at, data, profile) VALUES (?, ?, ?, ?)",
                (result_id, completed, json.dumps(result, allow_nan=False), profile),
            )
        return result_id

    def personality_result(self, result_id):
        with self.connect() as conn:
            self.require_visible(conn, "personality_results", result_id)
            row = conn.execute(
                "SELECT id, completed_at, data FROM personality_results WHERE id = ?", (result_id,)
            ).fetchone()
        if row is None:
            raise ApiError(404, "personality_result_not_found", "Personality result not found")
        return self.decode_personality(row)

    def personality_results(self, profile=None):
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT id, completed_at, data FROM personality_results WHERE profile = ? "
                "ORDER BY completed_at DESC, rowid DESC",
                (profile or self.active_profile(conn)["id"],),
            ).fetchall()
        return [self.decode_personality(row) for row in rows]

    @staticmethod
    def decode_personality(row):
        result_id, completed, data = row
        return {**json.loads(data), "id": result_id, "completed_at": completed}


def record_event(session, event, detail, at=None):
    session.setdefault("timeline", []).append({"at": at or now(), "event": event, "detail": detail})
