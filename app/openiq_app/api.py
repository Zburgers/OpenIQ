"""Loopback-only HTTP interface for the fixed-form administration."""

import json
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Path as PathParam, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, JsonValue, StrictBool
from starlette.exceptions import HTTPException

from .config import DEV, FORMS, PRIVATE, SEALED, WEB
from .forms import load_form
from .sessions import ApiError, Sessions

Token = Annotated[str, Field(min_length=1, max_length=128)]
BinaryAnswer = Annotated[str, Field(pattern="^[01]{20}$", min_length=20, max_length=20)]
TaskId = Annotated[str, PathParam(pattern="^[a-z0-9][a-z0-9-]{0,63}$")]


class Device(BaseModel):
    device_class: Annotated[str, Field(max_length=120)]
    input_method: Annotated[str, Field(max_length=120)]
    viewport: JsonValue
    ua_family: Annotated[str, Field(max_length=120)]


class Start(BaseModel):
    consent: StrictBool
    device: Device


class Answer(BaseModel):
    item_token: Token
    response: BinaryAnswer | None
    rt_ms: Annotated[float, Field(ge=0, allow_inf_nan=False)]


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


def create_app(*, form_id=SEALED, port=8765, database: Path | None = None, forms_dir=FORMS):
    form = load_form(form_id, forms_dir)
    elements = json.loads((forms_dir / "elements.json").read_bytes())
    if database is None:
        database = PRIVATE / ("sessions-dev.sqlite3" if form_id == DEV else "sessions.sqlite3")
    sessions = Sessions(database, form)
    host = f"127.0.0.1:{port}" if port != 80 else "127.0.0.1"
    origin = f"http://{host}"
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)

    @app.middleware("http")
    async def protect_local(request: Request, call_next):
        origins = request.headers.getlist("origin")
        if request.headers.getlist("host") != [host]:
            return JSONResponse({"error": "invalid_host", "message": "Use the local app URL"}, status_code=403)
        if (
            origins not in ([], [origin])
            or request.headers.get("sec-fetch-site") in {"cross-site", "same-site"}
        ):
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
        }

    @app.post("/api/sessions")
    def start(body: Start):
        if not body.consent:
            raise ApiError(422, "consent_required", "Consent is required to start")
        session = sessions.create(finite_json(body.device.model_dump()))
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
                session["observations"].append({
                    "correct": int(correct), "skipped": body.response is None, "rt_ms": body.rt_ms,
                })
                result = {"accepted": True}
            sessions.advance(session)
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
        return {"ok": True}

    @app.post("/api/sessions/{sid}/tasks/{task_id}")
    def task(sid: str, task_id: TaskId, result: dict[str, JsonValue]):
        with sessions.change(sid) as session:
            require_complete(session)
            session["tasks"][task_id] = finite_json(result)
        return {"ok": True}

    @app.get("/api/sessions/{sid}/report")
    def report(sid: str):
        from .reports import make_report

        session = sessions.get(sid)
        require_complete(session)
        return make_report(form, session)

    @app.get("/api/sessions/{sid}/report.md")
    def report_markdown(sid: str):
        from .reports import markdown

        return Response(
            markdown(report(sid)),
            media_type="text/markdown",
            headers={"Content-Disposition": 'attachment; filename="openiq-report.md"'},
        )

    @app.get("/api/elements/{element}.svg")
    def palette(element: Annotated[int, PathParam(ge=1, le=20)]):
        return svg_response(elements[element - 1])

    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
    return app


def require_complete(session):
    if session["stage"] != "complete":
        raise ApiError(409, "session_incomplete", "Complete the session first")
