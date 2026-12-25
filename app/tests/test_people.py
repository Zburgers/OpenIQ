import base64
import json
from zlib import crc32

from fastapi.testclient import TestClient
import pytest

from openiq_app import people
from test_api import DEVICE, PORT, URL, add_profile, client, db, finish, make_client, score_one, until_scored  # noqa: F401
from openiq_app.config import DEV
from openiq_app.forms import load_form

TASK = {"task_version": "1", "seed": 7, "score": 9, "summary": {"Longest": 5}, "trials": [{"correct": True}]}


def answer_personality(client, value=4):
    answers = {str(n): (value if n % 2 else 2) for n in range(1, 121)}
    result = client.post("/api/personality/results", json={"answers": answers, "duration_ms": 400000})
    assert result.status_code == 200
    return result.json()["id"]


def join(client, iq=True, tasks=True):
    return client.post("/api/people/join", json={"iq": iq, "tasks": tasks})


def pack(data):
    body = json.dumps(data).encode()
    return people.PREFIX + base64.urlsafe_b64encode(crc32(body).to_bytes(4, "big") + body).decode().rstrip("=")


CARD = {"kind": "card", "id": "abcdefgh1234", "name": "Ravi", "traits": dict.fromkeys("NEOAC", 80), "iq": [110, 95, 126], "tasks": {"reaction": 250}}


def test_personality_result_has_a_type(client):
    result = client.get(f"/api/personality/results/{answer_personality(client)}").json()
    assert result["type"]["name"].startswith("The ") and result["type"]["stress"]["text"]
    listed = client.get("/api/results").json()["personality"][0]["type"]
    assert listed["key"] == result["type"]["key"]
    assert len(client.get("/api/types").json()) == 16
    assert client.get("/api/types/HHHH").json()["strengths"]
    assert client.get("/api/types/nope").status_code == 404


def test_cognitive_tests_are_saved_per_profile(client):
    me = client.get("/api/meta").json()["profile"]["id"]
    assert client.post("/api/tasks/digit-span", json=TASK).status_code == 200
    assert client.post("/api/tasks/unknown", json=TASK).status_code == 404
    for bad in ({**TASK, "score": "9"}, {**TASK, "score": None}, {**TASK, "summary": {}}, {**TASK, "trials": 3}):
        if bad["score"] != "9":
            assert client.post("/api/tasks/digit-span", json=bad).status_code == 422
    rows = client.get("/api/tasks").json()
    assert [(r["task"], r["score"], r["summary"]) for r in rows] == [("digit-span", 9, {"Longest": 5})]
    add_profile(client, "Friend")
    assert client.get("/api/tasks").json() == []
    refused = client.post("/api/tasks/digit-span", json={**TASK, "profile_id": me})
    assert refused.status_code == 409 and refused.json()["error"] == "profile_changed"


def test_nobody_is_listed_before_joining(client):
    assert join(client).json()["error"] == "personality_needed"
    answer_personality(client)
    seen = client.get("/api/people").json()
    assert seen["people"] == [] and not seen["me"]["listed"]
    assert client.get("/api/people/code").status_code == 409
    assert join(client).status_code == 200
    assert client.get("/api/people").json()["me"]["listed"]
    assert client.delete("/api/people/join").status_code == 200
    assert client.get("/api/people").json()["people"] == []


def test_only_chosen_scores_are_shared(client):
    path, state = until_scored(client)
    score_one(client, path, state, load_form(DEV)["scored"][0]["solution"])
    finish(client, path)
    first = client.get(path + "/report").json()["iq"]
    later, _ = until_scored(client)
    finish(client, later)
    answer_personality(client)
    client.post("/api/tasks/reaction", json={**TASK, "score": 300})
    client.post("/api/tasks/reaction", json={**TASK, "score": 250})
    join(client, iq=False, tasks=False)
    card = client.get("/api/people").json()["people"][0]
    assert card["iq"] is None and card["tasks"] == {}
    code = client.get("/api/people/code").json()["code"]
    assert people.decode(code)["card"]["iq"] is None
    join(client)
    card = client.get("/api/people").json()["people"][0]
    assert card["iq"] == [first["estimate"], *first["range95"]]  # the first sitting, not the latest
    assert card["tasks"] == {"reaction": 250}  # lower is better


def test_group_on_one_computer(client):
    me = client.get("/api/meta").json()["profile"]["id"]
    answer_personality(client, 5)
    join(client)
    friend = add_profile(client, "Friend")
    answer_personality(client, 1)
    join(client)
    seen = client.get("/api/people").json()
    assert [p["name"] for p in seen["people"]] == ["Me", "Friend"] and len(seen["pairs"]) == 1
    pair = client.get(f"/api/people/compare/{me}/{friend}").json()
    assert pair["rates"] == seen["pairs"][0]["rates"] and len(pair["notes"]) == 5
    assert client.get(f"/api/people/compare/{me}/{me}").status_code == 422
    assert client.get(f"/api/people/compare/{me}/nobody12").status_code == 404

    assert client.post(f"/api/people/{friend}/rating", json={"answers": [3] * 20}).json()["error"] == "self_rating"
    assert client.post(f"/api/people/{me}/rating", json={"answers": [3] * 19}).status_code == 422
    for answers in ([1] * 20, [5] * 20):  # rating again replaces the first one
        assert client.post(f"/api/people/{me}/rating", json={"answers": answers}).json() == {"code": None}
    rated = client.get("/api/people").json()["people"][0]
    assert rated["raters"] == ["Friend"] and rated["rated_by_me"] and set(rated["seen_as"]) == set("EOACN")
    client.delete(f"/api/profiles/{friend}")
    left = client.get("/api/people").json()["people"]
    assert [p["name"] for p in left] == ["Me"] and left[0]["raters"] == []


def test_two_computers_swap_cards_and_ratings(db):
    other = db.with_name(db.stem + "-other.sqlite3")
    with make_client(db) as here, make_client(other) as there:
        for c, value in ((here, 5), (there, 1)):
            answer_personality(c, value)
            join(c)
        my_id = here.get("/api/meta").json()["profile"]["id"]
        code = here.get("/api/people/code").json()["code"]
        assert here.post("/api/people/import", json={"code": code}).json()["error"] == "own_code"
        wrapped = "\n".join(code[i:i + 60] for i in range(0, len(code), 60))  # as messengers break it
        for text in (code, f"  {wrapped} "):
            assert there.post("/api/people/import", json={"code": text}).json() == {"kind": "card", "id": my_id, "name": "Me"}
        assert len(there.get("/api/people").json()["people"]) == 2
        rating = there.post(f"/api/people/{my_id}/rating", json={"answers": [4] * 20}).json()["code"]
        assert here.post("/api/people/import", json={"code": rating}).json()["kind"] == "rating"
        assert here.get("/api/people").json()["people"][0]["raters"] == ["Me"]
        assert there.post("/api/people/import", json={"code": rating}).status_code == 404
        assert there.delete(f"/api/people/friends/{my_id}").status_code == 200
        assert there.delete(f"/api/people/friends/{my_id}").status_code == 404
        assert len(there.get("/api/people").json()["people"]) == 1


@pytest.mark.parametrize("change", [
    {"id": "../../etc"}, {"id": 5}, {"name": ""}, {"name": "x" * 41}, {"name": "a\u0000b"}, {"name": ["x"]},
    {"traits": {}}, {"traits": {**dict.fromkeys("NEOA", 80), "C": 500}}, {"traits": {**dict.fromkeys("NEOA", 80), "C": 80.5}},
    {"iq": 200}, {"iq": [1, 2]}, {"iq": [999, 1, 2]}, {"tasks": []}, {"tasks": {"reaction": "fast"}},
    {"tasks": {"reaction": 1e300}}, {"tasks": {"reaction": True}}, {"tasks": {"reaction": float("nan")}}, {"kind": "other"},
])
def test_bad_cards_are_refused(client, change):
    refused = client.post("/api/people/import", json={"code": pack({**CARD, **change})})
    assert refused.status_code == 422 and refused.json()["error"] == "bad_code"
    assert client.get("/api/people").json()["people"] == []


def test_damaged_codes_are_refused(client):
    good = pack(CARD)
    for bad in ("hello", people.PREFIX, good[:-6], good[:20] + "A" + good[21:], good + "!!", pack([1]), pack("x"), people.PREFIX + "é"):
        assert client.post("/api/people/import", json={"code": bad}).status_code == 422, bad[:20]
    assert client.post("/api/people/import", json={"code": "OIQ1-" + "A" * 5000}).status_code == 422
    assert client.post("/api/people/import", json={"code": pack({**CARD, "tasks": {"from-the-future": 3}, "extra": 1})}).status_code == 200
    card = client.get("/api/people").json()["people"][0]
    assert card["tasks"] == {} and "extra" not in card


def test_longest_real_code_fits():
    card = people.make_card("x" * 12, "\u0939" * 40, dict.fromkeys("NEOAC", 120), [133, 114, 155], dict.fromkeys(people.TASKS, 1234.5))
    code = people.encode({"kind": "card", **card})
    assert len(code) < people.MAX_CODE and people.decode(code)["card"] == card
