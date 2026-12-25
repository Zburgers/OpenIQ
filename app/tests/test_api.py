from concurrent.futures import ThreadPoolExecutor
import math
from xml.etree import ElementTree as ET

from fastapi.testclient import TestClient
import pytest

from openiq_app.api import create_app
from openiq_app.config import DEV
from openiq_app.forms import load_form

URL = "http://127.0.0.1:8765"
DEVICE = {"device_class": "desktop", "input_method": "mouse", "viewport": "1280x800", "ua_family": "test"}
STATE_KEYS = {"session_id", "stage", "position", "total", "item_token", "n_practice", "n_scored"}
REPORT_KEYS = {
    "headline", "score", "no_estimate_reason", "descriptive", "reference", "versions",
    "quality", "information", "experimental_tasks", "limitations", "completed_at_ist",
}
TASK = {"task_version": "1", "seed": 7, "summary": {"trials": 1}, "trials": [{"correct": True}]}


def make_client(db):
    return TestClient(create_app(form_id=DEV, database=db), base_url=URL)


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
    assert client.get("/api/meta").json()["completed_sessions"] == 1
    assert client.post(path + "/tasks/digit-span", json=TASK).json() == {"ok": True}
    report = client.get(path + "/report").json()
    assert report["experimental_tasks"] == {"digit-span": TASK}
    markdown = client.get(path + "/report.md")
    assert markdown.status_code == 200
    assert markdown.headers["content-disposition"] == 'attachment; filename="openiq-report.md"'
    assert "## Test information" in markdown.text and "2,572" in markdown.text and "2,561" in markdown.text
    assert '"digit-span"' in markdown.text
    subsequent, _ = start(client)
    finish(client, subsequent)
    assert client.get(subsequent + "/report").json()["quality"]["prior_completed_sessions"] == 1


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
    assert finish(client, path).json() == completed.json()


def test_no_observed_items(client):
    path, _ = start(client)
    finish(client, path)
    report = client.get(path + "/report").json()
    assert report["score"] is None and report["no_estimate_reason"]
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
    assert client.post(path + "/tasks/digit-span", json=TASK).status_code == 409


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
