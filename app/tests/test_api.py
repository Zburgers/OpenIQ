from concurrent.futures import ThreadPoolExecutor
import json
import math
import sqlite3
from xml.etree import ElementTree as ET

from fastapi.testclient import TestClient
import pytest

from openiq_app.api import create_app
from openiq_app.config import DEV, NO_PUZZLES
from openiq_app.forms import load_form

PORT = 8871
URL = f"http://127.0.0.1:{PORT}"
DEVICE = {"device_class": "desktop", "input_method": "mouse", "viewport": "1280x800", "ua_family": "test"}
STATE_KEYS = {"session_id", "stage", "position", "total", "item_token", "n_practice", "n_scored"}
REPORT_KEYS = {
    "headline", "score", "no_estimate_reason", "descriptive", "reference", "versions",
    "quality", "information", "experimental_tasks", "limitations", "completed_at_ist",
    "iq", "insights", "trace",
}


def make_client(db):
    app = create_app(form_id=DEV, port=PORT, database=db, log_path=db.with_suffix(".jsonl"))
    return TestClient(app, base_url=URL)


@pytest.fixture
def db(private_temp, request):
    return private_temp / f"{request.node.name}.sqlite3"


@pytest.fixture
def client(db):
    with make_client(db) as instance:
        yield instance


def start(client, device=DEVICE):
    result = client.post("/api/sessions", json={"consent": True, "device": device})
    assert result.status_code == 200
    body = result.json()
    path = f"/api/sessions/{body['session_id']}"
    return path, body["state"]


def post_answer(client, path, state, response=None, rt=1000):
    return client.post(
        path + "/responses",
        json={"item_token": state["item_token"], "response": response, "rt_ms": rt},
    )


def advance_practice(client, path, state):
    for number in range(1, state["n_practice"] + 1):
        assert state["stage"] == "practice" and state["position"] == number
        result = post_answer(client, path, state).json()
        assert set(result) == {"correct", "solution", "state"}
        assert result["correct"] is False and len(result["solution"]) == 20
        state = result["state"]
    assert state["stage"] == "scored" and state["position"] == 1
    return state


def until_scored(client, device=DEVICE):
    path, state = start(client, device)
    return path, advance_practice(client, path, state)


def finish(client, path):
    token = client.get(path).json()["item_token"]
    return client.post(path + "/finish", json={"item_token": token})


def score_one(client, path, state, response=None, rt=1000):
    result = post_answer(client, path, state, response, rt)
    assert result.status_code == 200
    body = result.json()
    assert set(body) == {"accepted", "state"} and body["accepted"] is True
    assert set(body["state"]) == STATE_KEYS
    return body["state"]


def test_full_session(client):
    form = load_form(DEV)
    path, state = until_scored(client)
    for item in form["scored"]:
        stem = client.get(f"{path}/stem/{state['item_token']}.svg")
        assert stem.status_code == 200 and stem.headers["cache-control"] == "no-store"
        root = ET.fromstring(stem.content)
        assert root.get("viewBox") == "0 0 320 320"
        assert all("id" not in node.attrib for node in root.iter())
        assert not any(
            node.tag.endswith("}svg") and int(node.get("x", 0)) == int(node.get("y", 0)) == 220
            for node in root
        )
        state = score_one(client, path, state, item["solution"])
    assert state["stage"] == "complete" and state["item_token"] is None
    result = client.get(path + "/report")
    assert result.status_code == 200
    report = result.json()
    assert set(report) == REPORT_KEYS
    assert set(report["score"]) == {"theta_eap", "se_eap", "ci95", "theta_map", "se_map"}
    assert report["descriptive"] == {
        "n_correct": 6, "n_observed": 6, "n_total": 6, "n_skipped": 0, "n_not_reached": 0,
    }
    assert report["completed_at_ist"].endswith("+05:30")
    assert report["quality"]["prior_completed_sessions"] == 0
    assert report["iq"]["at_ceiling"] and not report["iq"]["at_floor"]
    assert report["trace"][-1]["theta_after"] == report["score"]["theta_eap"]
    assert report["trace"][-1]["se_after"] == report["score"]["se_eap"]
    assert report["trace"][-1]["iq_after"] == report["iq"]["estimate"]
    assert client.get("/api/meta").json()["completed_sessions"] == 1
    report = client.get(path + "/report").json()
    markdown = client.get(path + "/report.md")
    assert markdown.status_code == 200
    assert markdown.headers["content-disposition"] == 'attachment; filename="openiq-report.md"'
    assert "## Test information" in markdown.text and "2,572" in markdown.text and "2,561" in markdown.text
    assert "Optional tasks" not in markdown.text
    subsequent, _ = start(client)
    finish(client, subsequent)
    assert client.get(subsequent + "/report").json()["quality"]["prior_completed_sessions"] == 1
    prefix_path, prefix_state = until_scored(client)
    score_one(client, prefix_path, prefix_state, form["scored"][0]["solution"])
    assert finish(client, prefix_path).status_code == 200
    prefix = client.get(prefix_path + "/report").json()
    assert prefix["score"]["theta_eap"] == report["trace"][0]["theta_after"]


def test_resume_after_restart(db):
    with make_client(db) as before:
        path, state = until_scored(before)
        state = score_one(before, path, state)
    with make_client(db) as after:
        assert after.get(path).json() == state
        assert after.get(f"{path}/stem/{state['item_token']}.svg").status_code == 200
        finish(after, path)
        assert after.get(path + "/report").json()["descriptive"]["n_observed"] == 1


def test_duplicate_stale_token_is_conflict(client):
    path, state = until_scored(client)
    new_state = score_one(client, path, state)
    duplicate = post_answer(client, path, state)
    assert duplicate.status_code == 409 and duplicate.json()["state"] == new_state
    stale_stem = client.get(f"{path}/stem/{state['item_token']}.svg")
    assert stale_stem.status_code == 409 and stale_stem.json()["state"] == new_state
    assert client.get(path).json() == new_state


def test_concurrent_duplicate_advances_once(client):
    path, state = until_scored(client)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: post_answer(client, path, state), range(2)))
    assert sorted(response.status_code for response in results) == [200, 409]
    assert client.get(path).json()["position"] == 2


def test_skip_and_early_finish(client):
    path, state = until_scored(client)
    score_one(client, path, state)
    completed = finish(client, path)
    assert completed.json()["state"]["stage"] == "complete"
    report = client.get(path + "/report").json()
    assert report["descriptive"] == {
        "n_correct": 0, "n_observed": 1, "n_total": 6, "n_skipped": 1, "n_not_reached": 5,
    }
    assert report["score"] is not None
    assert not report["iq"]["at_ceiling"] and not report["iq"]["at_floor"]
    assert report["trace"][0]["result"] == "skipped"
    assert all(row["result"] == "not_reached" for row in report["trace"][1:])
    assert report["trace"][-1]["theta_after"] == report["score"]["theta_eap"]
    assert finish(client, path).json() == completed.json()


def test_no_observed_items(client):
    path, _ = start(client)
    finish(client, path)
    report = client.get(path + "/report").json()
    assert report["score"] is None and report["no_estimate_reason"]
    assert report["iq"] is None
    assert report["descriptive"]["n_not_reached"] == 6


@pytest.mark.parametrize("response", ["0", "2" * 20, 123, ["0"] * 20, "0" * 20 + "\n"])
def test_invalid_response_rejected(client, response):
    path, state = until_scored(client)
    result = post_answer(client, path, state, response)
    assert result.status_code == 422
    assert result.json() == {"error": "invalid_payload", "message": "Request payload is invalid"}
    assert client.get(path).json() == state


def test_report_requires_completion(client):
    path, _ = start(client)
    assert client.get(path + "/report").status_code == 409
    assert client.get(path + "/report.md").status_code == 409
    assert client.get(path + "/timeline").status_code == 409
    assert client.get(path + "/review").status_code == 409
    assert client.get(path + "/review/1.svg").status_code == 409


def test_score_ignores_time_device_and_focus(client):
    first = load_form(DEV)["scored"][0]["solution"]
    reports = []
    for device, rt, with_events in (
        (DEVICE, 15, False),
        ({**DEVICE, "device_class": "phone", "input_method": "touch"}, 30000, True),
    ):
        path, state = until_scored(client, device)
        if with_events:
            assert client.post(path + "/events", json={"type": "focus_loss"}).json() == {"ok": True}
            assert client.post(path + "/events", json={"type": "visibility_hidden"}).json() == {"ok": True}
        state = score_one(client, path, state, first, rt=rt)
        score_one(client, path, state, rt=rt)
        finish(client, path)
        reports.append(client.get(path + "/report").json())
    assert reports[0]["quality"] != reports[1]["quality"]
    assert reports[1]["quality"]["focus_loss_count"] == 1
    assert reports[1]["quality"]["visibility_hidden_count"] == 1
    assert reports[0]["score"] == reports[1]["score"]
    assert reports[0]["descriptive"] == reports[1]["descriptive"]


def test_browser_origin_and_host_are_checked(client):
    assert client.get("/api/meta", headers={"Host": "untrusted.example"}).status_code == 403
    assert client.get("/api/meta", headers={"Origin": "http://127.0.0.1:9000"}).status_code == 403
    assert client.get("/api/meta", headers={"Origin": "null"}).status_code == 403
    assert client.get("/api/meta", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert client.get("/api/meta", headers={"Origin": URL}).status_code == 200
    payload = {"consent": True, "device": DEVICE}
    assert client.post("/api/sessions", json=payload, headers={"Origin": "https://untrusted.example"}).status_code == 403
    assert client.post("/api/sessions", json=payload, headers={"Origin": URL}).status_code == 200


def test_palette(client):
    for index in range(1, 21):
        response = client.get(f"/api/elements/{index}.svg")
        root = ET.fromstring(response.content)
        assert response.status_code == 200 and root.get("viewBox") == "0 0 100 100"
    assert client.get("/api/elements/21.svg").status_code == 422


@pytest.mark.parametrize("consent", [False, 1, "true"])
def test_requires_explicit_boolean_consent(client, consent):
    response = client.post("/api/sessions", json={"consent": consent, "device": DEVICE})
    assert response.status_code == 422


def test_one_sitting_at_a_time(client):
    first, _ = start(client)
    path, _ = start(client)
    assert client.get(first).status_code == 404  # practice only, so it was replaced
    state = advance_practice(client, path, client.get(path).json())
    assert client.get("/api/meta").json()["open_session"] == state
    blocked = client.post("/api/sessions", json={"consent": True, "device": DEVICE})
    assert blocked.status_code == 409
    assert blocked.json()["error"] == "session_open" and blocked.json()["state"] == state
    finish(client, path)
    assert client.get("/api/meta").json()["open_session"] is None
    start(client)


def test_stale_screen_cannot_finish(client):
    path, state = until_scored(client)
    current = score_one(client, path, state)
    for token in (state["item_token"], None):
        stale = client.post(path + "/finish", json={"item_token": token})
        assert stale.status_code == 409 and stale.json()["state"] == current
    assert client.post(path + "/finish").status_code == 422
    assert client.get(path).json() == current


def test_answers_are_scored_with_their_own_parameters(client):
    """Recompute theta here, item by item, for patterns that a parameter mix-up would change."""
    items = load_form(DEV)["scored"]
    grid = [step / 100 for step in range(-800, 801)]
    for pattern in ((1, 0, 0, 0, 0, 0), (0, 0, 0, 0, 0, 1), (1, 1, 0, 1, 0, 0)):
        path, state = until_scored(client)
        for item, right in zip(items, pattern):
            state = score_one(client, path, state, item["solution"] if right else None)
        weights = [
            math.exp(-theta**2 / 2) * math.prod(
                1 / (1 + math.exp((-1 if right else 1) * item["a"] * (theta - item["b"])))
                for item, right in zip(items, pattern)
            )
            for theta in grid
        ]
        expected = sum(theta * weight for theta, weight in zip(grid, weights)) / sum(weights)
        actual = client.get(path + "/report").json()["score"]["theta_eap"]
        assert abs(actual - expected) < 1e-6, "Score does not match an independent calculation"


def test_review_timeline_and_results(client, db):
    path, state = until_scored(client)
    solution = load_form(DEV)["scored"][0]["solution"]
    response = ("0" if solution[0] == "1" else "1") + solution[1:]
    assert client.post(path + "/events", json={"type": "focus_loss"}).status_code == 200
    answer = client.post(path + "/responses", json={
        "item_token": state["item_token"], "response": response, "rt_ms": 1400, "toggles": 7,
    })
    assert answer.status_code == 200
    assert set(answer.json()) == {"accepted", "state"}
    assert finish(client, path).status_code == 200
    timeline = client.get(path + "/timeline").json()
    assert [entry["event"] for entry in timeline] == [
        "created", "practice_answer", "practice_answer", "practice_answer",
        "focus_loss", "scored_answer", "finished", "scored",
    ]
    assert timeline[5]["detail"] == "Item 1, 1.4 s"
    assert all(set(entry) == {"at_ist", "event", "detail"} for entry in timeline)
    assert all(entry["at_ist"].endswith("+05:30") for entry in timeline)
    review = client.get(path + "/review").json()
    assert review[0] == {
        "n": 1, "stem_url": path + "/review/1.svg", "response": response,
        "solution": solution, "result": "wrong",
    }
    assert client.get(review[0]["stem_url"]).headers["content-type"] == "image/svg+xml"
    assert client.get(path + "/review/999.svg").status_code == 404
    assert review[1]["result"] == "not_reached" and review[1]["response"] is None
    with sqlite3.connect(db) as conn:
        sid = path.rsplit("/", 1)[1]
        stored = json.loads(conn.execute("SELECT data FROM sessions WHERE id = ?", (sid,)).fetchone()[0])
    assert stored["reviewed_at"]
    assert len(stored["practice_observations"]) == 3
    recorded = stored["observations"][0]
    assert recorded["response"] == response and recorded["toggles"] == 7
    assert recorded["started_at"] <= recorded["ended_at"]
    report = client.get(path + "/report").json()
    assert report["trace"][0]["elements_off"] == 1
    assert report["insights"]["near_misses"]["count"] == 1
    assert report["insights"]["near_misses"]["iq_if_right"] > report["iq"]["estimate"]
    assert report["insights"]["by_rule"]
    assert not report["quality"]["retake_after_review"]
    assert client.get("/api/results").json()["matrix"][0]["iq"] == report["iq"]["estimate"]
    retake, _ = start(client)
    assert finish(client, retake).status_code == 200
    assert client.get(retake + "/report").json()["quality"]["retake_after_review"]
    results = client.get("/api/results").json()
    assert results["personality"] == []
    assert [entry["session_id"] for entry in results["matrix"]] == [retake.rsplit("/", 1)[1], sid]


def test_old_format_session_still_reports(client, db):
    path, state = until_scored(client)
    score_one(client, path, state, load_form(DEV)["scored"][0]["solution"])
    finish(client, path)
    expected = client.get(path + "/report").json()
    with sqlite3.connect(db) as conn:
        sid = path.rsplit("/", 1)[1]
        row = json.loads(conn.execute("SELECT data FROM sessions WHERE id = ?", (sid,)).fetchone()[0])
        for key in ("item_started_at", "retake_after_review", "timeline", "scored_at", "practice_observations"):
            del row[key]
        row["observations"] = [{key: observation[key] for key in ("correct", "skipped", "rt_ms")}
                               for observation in row["observations"]]
        conn.execute("UPDATE sessions SET data = ? WHERE id = ?", (json.dumps(row), sid))
    report = client.get(path + "/report").json()
    assert report["score"] == expected["score"]
    assert report["iq"] == expected["iq"]
    assert report["trace"][-1]["theta_after"] == report["score"]["theta_eap"]
    assert client.get(path + "/review").json()[0]["response"] is None


def test_system_and_log_have_safe_fields(client, db):
    path, state = until_scored(client)
    token = state["item_token"]
    response = "10100101001100110101"
    assert client.get(f"{path}/stem/{token}.svg?private-query-marker=yes").status_code == 200
    score_one(client, path, state, response)
    assert client.get("/nothing-private-route-marker").status_code == 404
    system = client.get("/api/system").json()
    assert system["form_id"] == DEV
    assert system["database_path"] == str(db)
    assert system["iq_method_version"] == "iq-anchor-0.2"
    assert len(system["checks"]) == 3 and all(check["ok"] for check in system["checks"])
    lines = db.with_suffix(".jsonl").read_text()
    assert system["log_path"] == str(db.with_suffix(".jsonl"))
    for private in (token, response, path.rsplit("/", 1)[1], "private-query-marker", "private-route-marker"):
        assert private not in lines
    log = [json.loads(line) for line in lines.splitlines()]
    assert all(set(entry) == {"time", "event", "route", "status", "duration"} for entry in log)
    assert any(entry["route"] == "/api/sessions/{sid}/stem/{item_token}.svg" for entry in log)


def test_personality_routes(client, monkeypatch):
    from types import SimpleNamespace

    from openiq_app import api

    sample = {
        "domains": [{"key": "O", "name": "Openness", "percentile": 71}],
        "quality": {},
        "reference": {"text": "Study sample", "n": 1, "citation": "Test", "doi": "", "filters": "private metadata"},
    }

    def unavailable(*_args):
        raise ModuleNotFoundError(name="openiq_app.personality")

    monkeypatch.setattr(api, "import_module", unavailable)
    assert client.get("/api/personality/items").status_code == 503
    assert client.get("/api/personality/results/missing").status_code == 503

    def score_answers(answers, duration):
        assert answers == dict.fromkeys(range(1, 121), 4) and type(duration) is int and duration == 60000
        return dict(sample)

    stub = SimpleNamespace(VERSION="stub", items=lambda: {"items": []}, score=score_answers)
    monkeypatch.setattr(api, "import_module", lambda *_args: stub)
    assert client.get("/api/personality/items").json() == {"version": "stub", "items": []}
    answers = dict.fromkeys(map(str, range(1, 121)), 4)
    for invalid in ({}, {**answers, "1": True}, {**answers, "1": 6}, {**answers, "121": 4}):
        assert client.post("/api/personality/results", json={"answers": invalid, "duration_ms": 10}).status_code == 422
    assert client.post("/api/personality/results", json={"answers": answers, "duration_ms": 0.5}).status_code == 422
    saved = client.post("/api/personality/results", json={"answers": answers, "duration_ms": 60000})
    assert saved.status_code == 200 and set(saved.json()) == {"id"}
    result_id = saved.json()["id"]
    detail = client.get(f"/api/personality/results/{result_id}").json()
    assert detail["id"] == result_id and detail["domains"] == sample["domains"]
    assert detail["completed_at_ist"].endswith("+05:30")
    assert set(detail["reference"]) == {"text", "n", "citation", "doi"}
    assert client.get("/api/personality/results/missing").status_code == 404
    assert client.get("/api/results").json()["personality"] == [{
        "id": result_id, "completed_at_ist": detail["completed_at_ist"], "domains": sample["domains"], "type": None,
    }]


def test_review_is_closed_while_a_retake_is_open(client):
    first, _ = until_scored(client)
    finish(client, first)
    retake, state = until_scored(client)
    for path in ("/review", "/review/1.svg"):
        refused = client.get(first + path)
        assert refused.status_code == 409 and refused.json()["error"] == "sitting_open"
        assert "solution" not in refused.text
    finish(client, retake)
    assert not client.get(retake + "/report").json()["quality"]["retake_after_review"]
    assert client.get(first + "/review").status_code == 200
    later, _ = until_scored(client)
    finish(client, later)
    assert client.get(later + "/report").json()["quality"]["retake_after_review"]


@pytest.mark.parametrize("pattern", ["right", "wrong", "skipped", "one right", "none"])
def test_extreme_sittings_make_no_unsupported_claims(client, pattern):
    path, state = until_scored(client)
    for item in load_form(DEV)["scored"][:{"one right": 1, "none": 0}.get(pattern, 6)]:
        wrong = "".join("1" if bit == "0" else "0" for bit in item["solution"])
        answer = {"skipped": None, "wrong": wrong}.get(pattern, item["solution"])
        state = score_one(client, path, state, answer)
    if state["stage"] != "complete":
        finish(client, path)
    report = client.get(path + "/report").json()
    titles = " ".join(driver["title"] for driver in report["insights"]["drivers"])
    assert "harder for you" not in titles
    assert ("costly miss" in titles) == (pattern == "wrong")
    assert ("valuable solve" in titles) == (pattern in ("right", "one right"))
    if pattern == "none":
        assert report["iq"] is None
    else:
        assert report["iq"]["at_ceiling"] == (pattern == "right")
        assert report["iq"]["at_floor"] == (pattern == "wrong")
    if pattern == "skipped":
        assert "says little about your reasoning" in report["insights"]["drivers"][0]["detail"]


def add_profile(client, name):
    result = client.post("/api/profiles", json={"name": name})
    assert result.status_code == 200
    return result.json()["id"]


def save_personality(client, profile_id=None):
    answers = dict.fromkeys(map(str, range(1, 121)), 3)
    return client.post("/api/personality/results", json={
        "answers": answers, "duration_ms": 60000, "profile_id": profile_id,
    })


def test_profiles_keep_results_apart(client):
    me = client.get("/api/meta").json()["profile"]
    assert me["name"] == "Me"
    first, _ = until_scored(client)
    finish(client, first)
    mine = save_personality(client).json()["id"]
    unfinished, _ = until_scored(client)

    friend = add_profile(client, "  Friend ")
    meta = client.get("/api/meta").json()
    assert meta["profile"] == {"id": friend, "name": "Friend"}
    assert meta["completed_sessions"] == 0 and meta["open_session"] is None
    assert client.get("/api/results").json() == {"matrix": [], "personality": []}
    for path in (first + "/report", first + "/report.md", first + "/timeline", first + "/review",
                 first + "/review/1.svg", f"/api/personality/results/{mine}"):
        refused = client.get(path)
        assert refused.status_code == 409 and refused.json()["error"] == "other_profile"

    # A sitting under way in one profile neither blocks nor is replaced by another profile's.
    theirs, _ = until_scored(client)
    finish(client, theirs)
    assert client.get(theirs + "/report").json()["quality"]["prior_completed_sessions"] == 0
    assert client.post(f"/api/profiles/{me['id']}/switch").json() == me
    state = client.get("/api/meta").json()["open_session"]
    assert unfinished.endswith(state["session_id"])
    results = client.get("/api/results").json()
    assert [first.rsplit("/", 1)[1]] == [row["session_id"] for row in results["matrix"]]
    assert [mine] == [row["id"] for row in results["personality"]]
    assert results["matrix"][0]["n_total"] == state["n_scored"] and results["matrix"][0]["n_correct"] == 0
    rows = client.get("/api/profiles").json()
    assert [(r["name"], r["active"], r["n_reasoning"], r["n_personality"], r["unfinished"]) for r in rows] == [
        ("Me", True, 1, 1, True), ("Friend", False, 1, 0, False),
    ]


def test_stale_tab_cannot_save_into_another_profile(client):
    me = client.get("/api/meta").json()["profile"]["id"]
    add_profile(client, "Friend")
    refused = client.post("/api/sessions", json={"consent": True, "device": DEVICE, "profile_id": me})
    assert refused.status_code == 409 and refused.json()["error"] == "profile_changed"
    assert save_personality(client, me).json()["error"] == "profile_changed"
    assert client.get("/api/results").json() == {"matrix": [], "personality": []}


def test_delete_profile_removes_only_its_own_data(client, db):
    me = client.get("/api/meta").json()["profile"]["id"]
    kept, _ = until_scored(client)
    finish(client, kept)
    friend = add_profile(client, "Friend")
    gone, _ = until_scored(client, {**DEVICE, "ua_family": "deleted-marker"})
    finish(client, gone)
    save_personality(client)
    until_scored(client)
    assert client.delete(f"/api/profiles/{friend}").json()["id"] == me
    assert client.get(gone).status_code == 404 and client.get(kept + "/report").status_code == 200
    assert b"deleted-marker" not in db.read_bytes()
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT count(*) FROM sessions").fetchone()[0] == 1
        assert conn.execute("SELECT count(*) FROM personality_results").fetchone()[0] == 0
    # Deleting an inactive profile leaves the active one alone.
    other = add_profile(client, "Other")
    assert client.delete(f"/api/profiles/{me}").json()["id"] == other
    # The last one is replaced by a new empty profile.
    fresh = client.delete(f"/api/profiles/{other}").json()
    assert fresh["name"] == "Me" and fresh["id"] not in (me, other)
    assert client.get("/api/results").json() == {"matrix": [], "personality": []}
    assert client.delete(f"/api/profiles/{other}").status_code == 404
    assert client.post(f"/api/profiles/{other}/switch").status_code == 404


@pytest.mark.parametrize("name", ["", "   ", "x" * 41, "a\nb", 5, None])
def test_bad_profile_names(client, name):
    assert client.post("/api/profiles", json={"name": name}).status_code == 422


def test_profile_names_are_unique(client):
    add_profile(client, "Asha")
    again = client.post("/api/profiles", json={"name": "asha"})
    assert again.status_code == 409 and again.json()["error"] == "profile_exists"


def test_database_from_before_profiles_keeps_its_results(db):
    with make_client(db) as client:
        done, _ = until_scored(client)
        finish(client, done)
        result_id = save_personality(client).json()["id"]
        half, state = until_scored(client)
    with sqlite3.connect(db) as conn:
        conn.execute("DROP TABLE profiles")
        for table in ("sessions", "personality_results"):
            conn.execute(f"ALTER TABLE {table} DROP COLUMN profile")
    for _ in range(2):  # the second start must change nothing
        with make_client(db) as client:
            assert client.get(done + "/report").status_code == 200
            assert client.get(f"/api/personality/results/{result_id}").status_code == 200
            assert client.get("/api/meta").json()["open_session"]["item_token"] == state["item_token"]
            assert len(client.get("/api/profiles").json()) == 1


def test_runs_without_puzzle_files(db, private_temp):
    app = create_app(
        form_id=NO_PUZZLES, port=PORT, database=db, forms_dir=private_temp / "absent", log_path=db.with_suffix(".jsonl"),
    )
    with TestClient(app, base_url=URL) as client:
        meta = client.get("/api/meta").json()
        assert meta["n_scored"] == 0 and meta["open_session"] is None
        refused = client.post("/api/sessions", json={"consent": True, "device": DEVICE})
        assert refused.status_code == 503 and refused.json()["error"] == "puzzles_missing"
        assert client.get("/api/elements/1.svg").status_code == 404
        assert client.get("/api/results").json() == {"matrix": [], "personality": []}
        assert [c["ok"] for c in client.get("/api/system").json()["checks"]] == [False, True]
        result_id = save_personality(client).json()["id"]
        assert client.get(f"/api/personality/results/{result_id}").status_code == 200


def test_links_from_other_sites_open_the_page_only(client):
    link = {"sec-fetch-site": "cross-site", "sec-fetch-mode": "navigate", "sec-fetch-dest": "document"}
    for site in ("cross-site", "same-site"):
        assert client.get("/", headers={**link, "sec-fetch-site": site}).status_code == 200
        assert client.get("/api/results", headers={**link, "sec-fetch-site": site}).status_code == 403
        assert client.post("/api/profiles", json={"name": "x"}, headers={**link, "sec-fetch-site": site}).status_code == 403
    for change in ({"sec-fetch-dest": "iframe"}, {"sec-fetch-mode": "cors"}, {"origin": "https://evil.example"}):
        assert client.get("/", headers={**link, **change}).status_code == 403


def test_public_address_is_allowed_with_its_own_origin_only(db):
    public = "https://box.example.ts.net:8765"
    app = create_app(form_id=DEV, port=PORT, database=db, log_path=db.with_suffix(".jsonl"), public_url=public)
    with TestClient(app, base_url=URL) as client:
        there = {"host": "box.example.ts.net:8765"}
        assert client.get("/api/meta").status_code == 200
        assert client.get("/api/meta", headers=there).status_code == 200
        assert client.post("/api/profiles", json={"name": "A"}, headers={**there, "origin": public}).status_code == 200
        for headers in ({**there, "origin": URL}, {"origin": public}, {"host": "box.example.ts.net"}, {"host": "evil.example"}):
            assert client.post("/api/profiles", json={"name": "B"}, headers=headers).status_code == 403
