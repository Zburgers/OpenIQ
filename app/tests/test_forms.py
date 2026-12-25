from hashlib import sha256

import pytest

from openiq_app.config import DEV, FORMS, SEALED
from openiq_app.forms import BuildError, build_forms, load_form, publish
from openiq_app.stimuli import palette_svg, matrix_svg


def require(condition, reason):
    if not condition:
        pytest.fail(reason, pytrace=False)


@pytest.mark.sealed
def test_disjoint_forms():
    sealed = load_form(SEALED)
    dev = load_form(DEV)
    practice = {item["item_id"] for item in dev["practice"]}
    sealed_ids = set(sealed["form"]["item_ids"])
    dev_ids = set(dev["form"]["item_ids"])
    require(len(sealed_ids) == 24 and len(dev_ids) == 6 and len(practice) == 3, "Unexpected form sizes")
    require(sealed_ids.isdisjoint(dev_ids | practice) and dev_ids.isdisjoint(practice), "Forms overlap")
    require(practice == {item["item_id"] for item in sealed["practice"]}, "Practice sets differ")
    require(all(item["rules"] in (1, 2) for item in dev["practice"]), "Practice rule count is invalid")
    for form in (sealed, dev):
        difficulty = [item["b"] for item in form["scored"]]
        require(difficulty == sorted(difficulty), "Items are out of difficulty order")
        require(
            all(0.6 <= item["a"] <= 3.5 and -3 <= item["b"] <= 2.5 for item in form["scored"]),
            "Scored parameters exceed screening limits",
        )


@pytest.mark.sealed
def test_sealed_rebuild_hash(private_temp):
    output = private_temp / "rebuild"
    summaries = build_forms(output)
    sealed = output / f"{SEALED}.json"
    original = FORMS / sealed.name
    require(sha256(sealed.read_bytes()).digest() == sha256(original.read_bytes()).digest(), "Sealed hashes differ")
    previous = sealed.stat()
    require(build_forms(output) == summaries, "Rebuild summaries differ")
    current = sealed.stat()
    require((current.st_ino, current.st_mtime_ns) == (previous.st_ino, previous.st_mtime_ns), "Sealed file changed")


def test_publish_preserves_conflicting_file(private_temp):
    output = private_temp / "synthetic"
    publish(output, b"first")
    with pytest.raises(BuildError):
        publish(output, b"second")
    assert output.read_bytes() == b"first"


def test_svg_blanks_drawn_answer_and_removes_metadata():
    frames, figures = [], []
    for y in (0, 110, 220):
        for x in (0, 110, 220):
            layout = f'x="{x}" y="{y}" width="100" height="100"'
            frames.append(f'<rect {layout} fill="#ffffff" stroke="#000000" stroke-width="1"/>')
            figures.append(f'<svg {layout}><circle id="internal" cx="1" cy="2" r="3"/></svg>')
    canvas = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 320" id="outer">'
    sanitized, blanked = matrix_svg((canvas + "".join(frames + figures) + "</svg>").encode())
    assert blanked and sanitized.count("<circle") == 8
    assert " id=" not in sanitized and 'viewBox="0 0 320 320"' in sanitized
    assert palette_svg(b'<svg viewBox="0 0 100 100" id="source"><circle r="3"/></svg>') == (
        '<svg viewBox="0 0 100 100"><circle r="3" /></svg>'
    )
