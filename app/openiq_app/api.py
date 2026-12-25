"""Loopback-only HTTP interface for the fixed-form administration."""

from importlib import import_module
from importlib.metadata import version
import json
import os
from pathlib import Path
from time import perf_counter
from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, Path as PathParam, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from openiq_scoring import ItemParams, ScoreResult, score
from pydantic import BaseModel, Field, JsonValue, StrictBool, StringConstraints
from starlette.exceptions import HTTPException

from . import people
from .config import DEV, FORMS, NO_PUZZLES, PRIVATE, SEALED, WEB
from .forms import load_features, load_form
from .iq import VERSION as IQ_VERSION
from .personality import match
from .reports import at_ist, form_params, make_report, markdown, score_session, session_iq
from .sessions import ApiError, Sessions, now, record_event
from .trace import answer_result

Token = Annotated[str, Field(min_length=1, max_length=128)]
BinaryAnswer = Annotated[str, Field(pattern="^[01]{20}$", min_length=20, max_length=20)]


class Device(BaseModel):
    device_class: Annotated[str, Field(max_length=120)]
    input_method: Annotated[str, Field(max_length=120)]
    viewport: JsonValue
    ua_family: Annotated[str, Field(max_length=120)]


class Start(BaseModel):
    consent: StrictBool
    device: Device
    profile_id: Token | None = None


class TaskResult(BaseModel):
    task_version: Annotated[str, Field(min_length=1, max_length=64)]
    seed: JsonValue = None
    score: Annotated[float, Field(ge=-1e6, le=1e6, allow_inf_nan=False)]
    summary: Annotated[dict[str, str | int | float], Field(min_length=1, max_length=20)]
    trials: Annotated[list[JsonValue], Field(max_length=2000)]
    profile_id: Token | None = None


class Sharing(BaseModel):
    iq: StrictBool
    tasks: StrictBool
    profile_id: Token | None = None


class Rating(BaseModel):
    answers: Annotated[list[Annotated[int, Field(strict=True, ge=1, le=5)]], Field(min_length=20, max_length=20)]
    profile_id: Token | None = None


class Code(BaseModel):
    code: Annotated[str, Field(min_length=1, max_length=people.MAX_CODE)]


class NewProfile(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40, pattern=r"^[^\x00-\x1f\x7f]+$")]


class Answer(BaseModel):
    item_token: Token
    response: BinaryAnswer | None
    rt_ms: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    toggles: Annotated[int, Field(strict=True, ge=0)] | None = None


class Finish(BaseModel):
    item_token: Token | None


class Event(BaseModel):
    type: Literal["focus_loss", "visibility_hidden"]


def svg_response(svg):
    return Response(
        svg, media_type="image/svg+xml",
        headers={"Content-Security-Policy": "default-src 'none'; sandbox"},
    )


def finite_json(value):
    try:
        json.dumps(value, allow_nan=False)
    except (ValueError, OverflowError, RecursionError):
        raise ApiError(422, "invalid_payload", "Request payload is invalid") from None
    return value


class PersonalityAnswers(BaseModel):
    answers: dict[str, Annotated[int, Field(strict=True, ge=1, le=5)]]
    duration_ms: Annotated[int, Field(strict=True, ge=0)]
    profile_id: Token | None = None


def personality_module():
    try:
        return import_module(".personality", __package__)
    except ModuleNotFoundError as exc:
        if exc.name != f"{__package__}.personality":
            raise
        raise ApiError(503, "personality_unavailable", "Personality scoring is unavailable") from None


def create_app(
    *, form_id=SEALED, port=8765, database: Path | None = None, forms_dir=FORMS, log_path=None, public_url=None,
):
    has_puzzles = form_id != NO_PUZZLES
    if has_puzzles:
        form = load_form(form_id, forms_dir)
        form["features"] = load_features(forms_dir)
        elements = json.loads((forms_dir / "elements.json").read_bytes())
    else:
        form = {
            "form": {"form_id": NO_PUZZLES, "form_version": NO_PUZZLES, "manifest_hash": NO_PUZZLES, "item_ids": []},
            "model": {"model_version": NO_PUZZLES}, "practice": [], "scored": [], "features": {},
        }
        elements = []
    log_path = log_path if log_path is not None else PRIVATE / "logs" / "app.jsonl"
    if database is None:
        database = PRIVATE / ("sessions-dev.sqlite3" if form_id == DEV else "sessions.sqlite3")
    sessions = Sessions(database, form)
    host = f"127.0.0.1:{port}" if port != 80 else "127.0.0.1"
    # Host to the one origin allowed with it. public_url is a private proxy in front, such as Tailscale Serve.
    addresses = {host: f"http://{host}"}
    if public_url:
        addresses[urlsplit(public_url).netloc] = public_url
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)

    @app.middleware("http")
    async def protect_local(request: Request, call_next):
        started = perf_counter()
        response = await local_response(request, call_next)
        route = getattr(request.scope.get("route"), "path", "unmatched")
        append_log(log_path, {
            "time": now(),
            "event": "request",
            "route": route,
            "status": response.status_code,
            "duration": round((perf_counter() - started) * 1000, 3),
        })
        return response

    async def local_response(request, call_next):
        origins, hosts = request.headers.getlist("origin"), request.headers.getlist("host")
        if len(hosts) != 1 or hosts[0] not in addresses:
            return JSONResponse({"error": "invalid_host", "message": "Use the local app URL"}, status_code=403)
        # Following a link from a chat or another site may open the page, but never reach the data.
        opens_page = (
            request.method == "GET" and not request.url.path.startswith("/api/")
            and request.headers.get("sec-fetch-mode") == "navigate"
            and request.headers.get("sec-fetch-dest") == "document"
        )
        foreign = request.headers.get("sec-fetch-site") in {"cross-site", "same-site"} and not opens_page
        if origins not in ([], [addresses[hosts[0]]]) or foreign:
            return JSONResponse({"error": "invalid_origin", "message": "Cross-origin access is blocked"}, status_code=403)
        try:
            response = await call_next(request)
        except Exception:
            # An unexpected error can contain private upstream data. Avoid
            # letting it reach either the browser or the server error log.
            response = JSONResponse(
                {"error": "internal_error", "message": "Could not complete the request"},
                status_code=500,
            )
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @app.exception_handler(ApiError)
    async def api_error(_request, exc):
        return JSONResponse(exc.body, status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def invalid_payload(_request, _exc):
        return JSONResponse({"error": "invalid_payload", "message": "Request payload is invalid"}, status_code=422)

    @app.exception_handler(HTTPException)
    async def http_error(_request, exc):
        return JSONResponse(
            {"error": "http_error", "message": str(exc.detail)}, status_code=exc.status_code, headers=exc.headers
        )

    @app.get("/api/meta")
    def meta():
        form_meta = form["form"]
        return {
            "form_id": form_meta["form_id"],
            "form_version": form_meta["form_version"],
            "manifest_hash": form_meta["manifest_hash"],
            "n_practice": sessions.n_practice,
            "n_scored": sessions.n_scored,
            "completed_sessions": sessions.count(),
            "open_session": sessions.open_state(),
            "profile": sessions.profile(),
        }

    @app.get("/api/profiles")
    def profiles():
        return [
            {**{key: value for key, value in row.items() if key not in ("created_at", "sharing")},
             "created_at_ist": at_ist(row["created_at"])}
            for row in sessions.profiles()
        ]

    @app.post("/api/profiles")
    def add_profile(body: NewProfile):
        return sessions.add_profile(body.name)

    @app.post("/api/profiles/{profile_id}/switch")
    def switch_profile(profile_id: str):
        return sessions.switch_profile(profile_id)

    @app.delete("/api/profiles/{profile_id}")
    def delete_profile(profile_id: str):
        return sessions.delete_profile(profile_id)

    @app.post("/api/sessions")
    def start(body: Start):
        if not has_puzzles:
            raise ApiError(503, "puzzles_missing", "The puzzle files are not installed")
        if not body.consent:
            raise ApiError(422, "consent_required", "Consent is required to start")
        session = sessions.create(finite_json(body.device.model_dump()), body.profile_id)
        return {"session_id": session["id"], "state": sessions.state(session)}

    @app.get("/api/sessions/{sid}")
    def resume(sid: str):
        return sessions.state(sessions.get(sid))

    @app.get("/api/sessions/{sid}/stem/{item_token}.svg")
    def stem(sid: str, item_token: str):
        return svg_response(sessions.current_item(sessions.get(sid), item_token)["stem"])

    @app.post("/api/sessions/{sid}/responses")
    def respond(sid: str, body: Answer):
        with sessions.change(sid) as session:
            item = sessions.current_item(session, body.item_token)
            correct = body.response == item["solution"]
            if session["stage"] == "practice":
                result = {"correct": correct, "solution": item["solution"]}
            else:
                result = {"accepted": True}
            sessions.record_answer(session, body.response, body.rt_ms, body.toggles, correct)
            return {**result, "state": sessions.state(session)}

    @app.post("/api/sessions/{sid}/finish")
    def finish(sid: str, body: Finish):
        with sessions.change(sid) as session:
            # A stale screen must not end a sitting that moved on elsewhere.
            if session["stage"] != "complete":
                sessions.current_item(session, body.item_token)
                sessions.finish(session)
            return {"state": sessions.state(session)}

    @app.post("/api/sessions/{sid}/events")
    def event(sid: str, body: Event):
        with sessions.change(sid) as session:
            if session["stage"] != "complete":
                session["events"][body.type] += 1
                record_event(session, body.type, "Window lost focus" if body.type == "focus_loss" else "Page hidden")
        return {"ok": True}

    @app.get("/api/sessions/{sid}/report")
    def report(sid: str):
        session = sessions.view(sid)
        require_complete(session)
        result = make_report(form, session)
        mark_scored(session)
        return result

    @app.get("/api/sessions/{sid}/report.md")
    def report_markdown(sid: str):
        return Response(
            markdown(report(sid)),
            media_type="text/markdown",
            headers={"Content-Disposition": 'attachment; filename="openiq-report.md"'},
        )

    def mark_scored(session):
        if session.get("scored_at") is not None:
            return session["scored_at"]
        with sessions.change(session["id"]) as current:
            return current.setdefault("scored_at", now())

    @app.get("/api/sessions/{sid}/timeline")
    def timeline(sid: str):
        session = sessions.view(sid)
        require_complete(session)
        events = [{"at": session["started_at"], "event": "created", "detail": "Session created"}]
        events.extend(session.get("timeline", ()))
        events.append({"at": session["completed_at"], "event": "finished", "detail": "Session finished"})
        if session.get("scored_at") is None:
            score_session(form, session["observations"], form_params(form))
        events.append({"at": mark_scored(session), "event": "scored", "detail": "Scoring complete"})
        events.sort(key=lambda row: (row["at"], {"finished": 1, "scored": 2, "task": 3}.get(row["event"], 0)))
        return [{"at_ist": at_ist(row["at"]), "event": row["event"], "detail": row["detail"]} for row in events]

    def open_review(sid, number=None):
        sessions.view(sid)
        with sessions.change(sid) as session:
            require_complete(session)
            if number is not None and number > sessions.n_scored:
                raise ApiError(404, "item_not_found", "Item not found")
            if sessions.open_state() is not None:
                raise ApiError(
                    409, "sitting_open", "Finish the sitting in progress first. The review shows the same puzzles"
                )
            session.setdefault("reviewed_at", now())
            return session

    @app.get("/api/sessions/{sid}/review")
    def review(sid: str):
        session = open_review(sid)
        observations = session["observations"]
        rows = []
        for n, item in enumerate(form["scored"], 1):
            observation = observations[n - 1] if n <= len(observations) else None
            rows.append({
                "n": n,
                "stem_url": f"/api/sessions/{sid}/review/{n}.svg",
                "response": observation.get("response") if observation else None,
                "solution": item["solution"],
                "result": answer_result(observation),
            })
        return rows

    @app.get("/api/sessions/{sid}/review/{n}.svg")
    def review_stem(sid: str, n: Annotated[int, PathParam(ge=1)]):
        open_review(sid, n)
        return svg_response(form["scored"][n - 1]["stem"])

    @app.get("/api/results")
    def results():
        matrix = []
        params = form_params(form)
        for session in sessions.completed():
            observations = session["observations"]
            result = score_session(form, observations, params)
            iq, theta = None, None
            if isinstance(result, ScoreResult):
                theta = result.theta_eap
                iq = session_iq(form, observations, params, result)
            mark_scored(session)
            matrix.append({
                "session_id": session["id"],
                "completed_at_ist": at_ist(session["completed_at"]),
                "iq": iq["estimate"] if iq else None,
                "range95": iq["range95"] if iq else None,
                "theta": theta,
                "n_correct": sum(observation["correct"] for observation in observations),
                "n_total": sessions.n_scored,
                "form_id": form_id,
            })
        personality = [
            {
                "id": result["id"],
                "completed_at_ist": at_ist(result["completed_at"]),
                "domains": [
                    {key: domain[key] for key in ("key", "name", "percentile")}
                    for domain in result["domains"]
                ],
                "type": match.type_card(match.describe(people.raw_traits(result))["key"]) if people.can_match(result) else None,
            }
            for result in sessions.personality_results()
        ]
        return {"matrix": matrix, "personality": personality}

    @app.get("/api/system")
    def system():
        form_checks = [
            system_check(
                "form_hash", "The form manifest matches the loaded form.",
                lambda: load_form(form_id, forms_dir)["form"] == form["form"],
            ),
            system_check(
                "parameters", "The scorer accepts the published item parameters.",
                lambda: isinstance(score(
                    form["form"], form["model"], form_params(form), {form["form"]["item_ids"][0]: 1},
                ), ScoreResult),
            ),
        ] if has_puzzles else [
            {"name": "puzzle_files", "ok": False, "detail": "The puzzle files are not installed, so the reasoning test is off."},
        ]
        checks = [
            *form_checks,
            system_check(
                "known_pattern", "One right and one wrong response on identical items yield theta zero.",
                known_pattern,
            ),
        ]
        return {
            "app_version": version("openiq-app"),
            **{key: form["form"][key] for key in ("form_id", "form_version", "manifest_hash")},
            "model_version": form["model"]["model_version"],
            "scoring_version": version("openiq-scoring"),
            "iq_method_version": IQ_VERSION,
            "database_path": str(database),
            "log_path": str(log_path),
            "checks": checks,
        }

    @app.get("/api/personality/items")
    def personality_items():
        module = personality_module()
        return {**module.items(), "version": module.VERSION}

    @app.post("/api/personality/results")
    def save_personality(body: PersonalityAnswers):
        module = personality_module()
        if body.answers.keys() != {str(n) for n in range(1, 121)}:
            raise ApiError(422, "invalid_payload", "Answer all 120 items with values from 1 to 5")
        answers = {int(key): value for key, value in body.answers.items()}
        result = module.score(answers, body.duration_ms)
        result["reference"] = {key: result["reference"][key] for key in ("text", "n", "citation", "doi")}
        return {"id": sessions.save_personality(result, body.profile_id)}

    @app.get("/api/personality/results/{result_id}")
    def personality_result(result_id: str):
        personality_module()
        result = sessions.personality_result(result_id)
        completed = result.pop("completed_at")
        kind = match.describe(people.raw_traits(result)) if people.can_match(result) else None
        return {**result, "type": kind, "completed_at_ist": at_ist(completed)}

    @app.get("/api/types")
    def types():
        return match.all_types()

    @app.get("/api/types/{key}")
    def type_page(key: str):
        if key not in match.TYPE_KEYS:
            raise ApiError(404, "type_not_found", "There is no such type")
        return match.type_page(key)

    # ---------- cognitive tests

    @app.get("/api/tasks")
    def tasks():
        return [
            {"task": row["task"], "score": row["score"], "summary": row["summary"],
             "completed_at_ist": at_ist(row["completed_at"])}
            for row in sessions.task_results()
        ]

    @app.post("/api/tasks/{task_id}")
    def save_task(task_id: str, body: TaskResult):
        if task_id not in people.TASKS:
            raise ApiError(404, "task_not_found", "There is no such test")
        data = finite_json(body.model_dump(exclude={"profile_id"}))
        if len(json.dumps(data)) > 500_000:
            raise ApiError(422, "invalid_payload", "Request payload is invalid")
        sessions.save_task(task_id, body.score, data, body.profile_id)
        return {"ok": True}

    # ---------- people

    def first_iq(profile_id):
        """The first sitting is the fair one: nobody has seen the puzzles yet."""
        params = form_params(form) if has_puzzles else None
        for session in reversed(sessions.completed(profile_id)):
            result = score_session(form, session["observations"], params)
            if isinstance(result, ScoreResult):
                iq = session_iq(form, session["observations"], params, result)
                return [iq["estimate"], *iq["range95"]]
        return None

    def own_card(row):
        """The card of a profile on this computer that joined the group."""
        results = sessions.personality_results(row["id"])
        latest = next((result for result in results if people.can_match(result)), None)
        if latest is None:
            return None
        return people.make_card(
            row["id"], row["name"], people.raw_traits(latest),
            first_iq(row["id"]) if row["sharing"]["iq"] else None,
            people.best_scores(sessions.task_results(row["id"])) if row["sharing"]["tasks"] else {},
        )

    def group():
        """Everyone in the group, by id: joined profiles first, then friends added by code."""
        cards = {}
        for row in sessions.profiles():
            card = own_card(row) if row["sharing"] else None
            if card:
                cards[row["id"]] = {**card, "source": "here"}
        for card in sessions.friends():
            cards[card["id"]] = {**card, "source": "friend"}
        return cards

    def member(cards, person_id):
        if person_id not in cards:
            raise ApiError(404, "person_not_found", "That person is not in the group")
        return cards[person_id]

    @app.get("/api/people")
    def people_overview():
        cards, ratings = group(), sessions.ratings()
        me = next(row for row in sessions.profiles() if row["active"])
        return {
            "me": {
                "id": me["id"], "name": me["name"], "sharing": me["sharing"],
                "has_personality": me["n_personality"] > 0, "listed": me["id"] in cards,
            },
            "tasks": people.TASKS,
            "people": [people.public(card, ratings, me["id"]) for card in cards.values()],
            "pairs": people.pairs(list(cards.values())),
        }

    @app.post("/api/people/join")
    def join(body: Sharing):
        if not any(people.can_match(result) for result in sessions.personality_results()):
            raise ApiError(409, "personality_needed", "Finish the personality questionnaire first")
        sessions.set_sharing({"iq": body.iq, "tasks": body.tasks}, body.profile_id)
        return {"ok": True}

    @app.delete("/api/people/join")
    def leave():
        sessions.set_sharing(None)
        return {"ok": True}

    @app.get("/api/people/code")
    def my_code():
        row = next(row for row in sessions.profiles() if row["active"])
        card = own_card(row) if row["sharing"] else None
        if card is None:
            raise ApiError(409, "not_joined", "Join the group first")
        return {"code": people.encode({"kind": "card", **card})}

    @app.post("/api/people/import")
    def import_code(body: Code):
        try:
            data = people.decode(body.code)
        except ValueError as exc:
            raise ApiError(422, "bad_code", str(exc)) from None
        if data["kind"] == "card":
            sessions.save_friend(data["card"])
            return {"kind": "card", "id": data["card"]["id"], "name": data["card"]["name"]}
        target = next((row for row in sessions.profiles() if row["id"] == data["to"]), None)
        if target is None:
            raise ApiError(404, "person_not_found", "That rating is for somebody who has no profile on this computer")
        sessions.save_rating(data["to"], data["answers"], rater=(data["rater"], data["rater_name"]))
        return {"kind": "rating", "id": target["id"], "name": target["name"], "rater_name": data["rater_name"]}

    @app.get("/api/people/compare/{first}/{second}")
    def compare(first: str, second: str):
        cards = group()
        a, b = member(cards, first), member(cards, second)
        if first == second:
            raise ApiError(422, "same_person", "Choose two different people")
        ratings = sessions.ratings()
        active = sessions.profile()["id"]
        return {
            "people": [people.public(card, ratings, active) for card in (a, b)],
            **match.compare((a["name"], a["traits"]), (b["name"], b["traits"])),
        }

    @app.get("/api/people/statements")
    def statements():
        return {
            "items": [text for _, text in match.RATING_ITEMS],
            "scale": personality_module().items()["scale"],
        }

    @app.post("/api/people/{person_id}/rating")
    def rate(person_id: str, body: Rating):
        card = member(group(), person_id)
        sessions.save_rating(person_id, body.answers, expected_profile=body.profile_id)
        me = sessions.profile()
        code = None
        if card["source"] == "friend":
            code = people.encode({
                "kind": "rating", "to": person_id, "rater": me["id"], "rater_name": me["name"], "answers": body.answers,
            })
        return {"code": code}

    @app.delete("/api/people/friends/{person_id}")
    def delete_friend(person_id: str):
        sessions.delete_friend(person_id)
        return {"ok": True}

    @app.get("/api/elements/{element}.svg")
    def palette(element: Annotated[int, PathParam(ge=1, le=20)]):
        if not has_puzzles:
            raise ApiError(404, "puzzles_missing", "The puzzle files are not installed")
        return svg_response(elements[element - 1])

    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
    return app


def require_complete(session):
    if session["stage"] != "complete":
        raise ApiError(409, "session_incomplete", "Complete the session first")


def known_pattern():
    manifest = {"form_id": "system-check", "form_version": "1", "manifest_hash": "", "item_ids": ["a", "b"]}
    model = {"family": "2PL", "model_id": "system-check", "model_version": "1", "param_hash": ""}
    params = {item_id: ItemParams(1, 0) for item_id in manifest["item_ids"]}
    result = score(manifest, model, params, {"a": 1, "b": 0})
    return isinstance(result, ScoreResult) and abs(result.theta_eap) < 1e-12


def system_check(name, detail, check):
    try:
        ok = check()
    except (OSError, ValueError, KeyError, TypeError):
        ok = False
    return {"name": name, "ok": ok, "detail": detail if ok else "Check failed."}


def append_log(path, entry):
    try:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        descriptor = os.open(path, os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o600)
        try:
            os.write(descriptor, json.dumps(entry, separators=(",", ":")).encode() + b"\n")
        finally:
            os.close(descriptor)
    except OSError:
        # Logging must not turn an accepted response into an apparent failure.
        pass
