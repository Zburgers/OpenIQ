"""Build private, deterministic OMIB form artifacts from the pinned inputs."""

from collections import Counter
from dataclasses import asdict, dataclass
from hashlib import file_digest, sha256
from io import BytesIO
import json
import math
from pathlib import Path
import random
import re
from tempfile import NamedTemporaryFile
from zipfile import ZipFile

from openpyxl import load_workbook

from .config import DEV, FORMS, FORM_VERSION, MODEL_ID, MODEL_VERSION, SEALED, UPSTREAM, UPSTREAM_MAP
from .insights import RULES
from .stimuli import matrix_svg, palette_svg

INPUTS = ("Item Data.xlsx", "Figural Matrices.zip", "Construction Elements.zip", "Web Version.zip")
THETAS = tuple(step / 4 for step in range(-10, 9))
SUMMARY_THETAS = (-2, -1, 0, 1, 2)
ASSEMBLY_SEED = 20220141
BINARY = re.compile("[01]{20}")
RULE_QUOTA = {1: 4, 2: 5, 3: 6, 4: 5, 5: 4}


class BuildError(ValueError):
    pass


@dataclass(frozen=True, repr=False)
class Item:
    item_id: str
    rules: int
    solution: str
    a: float | None
    b: float | None
    stem: str
    stem_hash: str


def json_bytes(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(data):
    return sha256(data).hexdigest()


def read_inputs():
    expected = {}
    for line in UPSTREAM_MAP.read_text().splitlines():
        columns = [column.strip() for column in line.split("|")[1:-1]]
        if columns and columns[0].strip("`") in INPUTS:
            expected[columns[0].strip("`")] = columns[5].strip("`")
    result = {}
    for name in INPUTS:
        data = (UPSTREAM / name).read_bytes()
        if digest(data) != expected.get(name):
            raise BuildError(f"Missing or mismatched SHA-256 for {name}")
        result[name] = data
    return result


def read_bank(inputs):
    workbook = load_workbook(BytesIO(inputs["Item Data.xlsx"]), read_only=True, data_only=True)
    items = []
    blanked = 0
    try:
        with ZipFile(BytesIO(inputs["Figural Matrices.zip"])) as archive:
            for row in workbook["Item Data"].iter_rows(min_row=2, values_only=True):
                item_id, rules, b, a, raw_solution, code = (row[i] for i in (1, 8, 11, 12, 13, 14))
                source = str(raw_solution)
                groups = code.split(",") if isinstance(code, str) else []
                solution = source.zfill(20)
                if (
                    not re.fullmatch("[01]{1,20}", source)
                    or len(groups) != 9
                    or any(not BINARY.fullmatch(group) for group in groups)
                    or solution != groups[8]
                ):
                    raise BuildError("Workbook solution validation failed")
                if type(item_id) is not int or item_id not in range(1, 221) or rules not in RULE_QUOTA:
                    raise BuildError("Unexpected workbook item metadata")
                if (a, b) == ("---", "---"):
                    a = b = None
                elif not all(type(value) in (int, float) and math.isfinite(value) for value in (a, b)):
                    raise BuildError("Unexpected workbook parameter format")
                stem, modified = matrix_svg(archive.read(f"Item_{item_id}.svg"))
                blanked += modified
                items.append(Item(str(item_id), rules, solution, a, b, stem, digest(stem.encode())))
    finally:
        workbook.close()
    if len(items) != 220 or len({item.item_id for item in items}) != 220:
        raise BuildError("Expected 220 unique verified items")
    return items, blanked


def information(item, theta):
    exp = math.exp(-item.a * (theta - item.b))
    return item.a ** 2 * exp / (1 + exp) ** 2


def assemble(items):
    rng = random.Random(ASSEMBLY_SEED)
    bank = sorted(items, key=lambda item: int(item.item_id))
    rng.shuffle(bank)
    eligible = [
        item for item in bank
        if item.a is not None and 0.6 <= item.a <= 3.5 and -3 <= item.b <= 2.5
    ]
    curves = {item: tuple(information(item, theta) for theta in THETAS) for item in eligible}
    selected = []
    counts = Counter()
    total = (0.0,) * len(THETAS)

    def objective(curve):
        # The log rewards information at poorly covered theta values.
        return sum(math.log1p(value) for value in curve)

    def added(curve, item):
        return tuple(current + new for current, new in zip(curve, curves[item]))

    for _ in range(sum(RULE_QUOTA.values())):
        remaining = [
            item for item in eligible
            if item not in selected and counts[item.rules] < RULE_QUOTA[item.rules]
        ]
        if not remaining:
            raise BuildError("Insufficient eligible items for rule quotas")
        item = max(remaining, key=lambda candidate: objective(added(total, candidate)))
        selected.append(item)
        counts[item.rules] += 1
        total = added(total, item)

    # Improve the greedy solution until no within-quota exchange helps.
    while True:
        best_score, exchange = objective(total) + 1e-12, None
        for index, old in enumerate(selected):
            reduced = tuple(current - prior for current, prior in zip(total, curves[old]))
            for item in eligible:
                if item.rules != old.rules or item in selected:
                    continue
                candidate = added(reduced, item)
                score = objective(candidate)
                if score > best_score:
                    best_score, exchange = score, (index, item, candidate)
        if exchange is None:
            break
        index, item, total = exchange
        selected[index] = item

    difficulty = lambda item: item.b
    dev = [item for item in eligible if item not in selected][:6]
    practice = [
        item for item in bank
        if item.rules <= 2 and item not in selected and item not in dev
        and item.b is not None and item.b <= -0.5
    ][:3]
    if len(dev) != 6 or len(practice) != 3:
        raise BuildError("Insufficient items for development or practice")
    return {SEALED: sorted(selected, key=difficulty), DEV: sorted(dev, key=difficulty)}, sorted(practice, key=difficulty)


def artifact(form_id, scored, practice, params_hash):
    form = {"form_id": form_id, "form_version": FORM_VERSION, "item_ids": [item.item_id for item in scored]}
    model = {
        "model_id": MODEL_ID,
        "model_version": MODEL_VERSION,
        "family": "2PL",
        "param_source": "Koch et al. (2022), OMIB Item Data.xlsx",
        "param_hash": params_hash,
    }
    data = {
        "form": form,
        "model": model,
        "practice": [asdict(item) for item in practice],
        "scored": [asdict(item) for item in scored],
    }
    form["manifest_hash"] = digest(json_bytes(data))
    return data


def summarize(data, scored, practice, blanked):
    info = []
    for theta in SUMMARY_THETAS:
        value = sum(information(item, theta) for item in scored)
        info.append({"theta": theta, "info": round(value, 6), "expected_se": round(1 / math.sqrt(value), 6)})
    return {
        "form_id": data["form"]["form_id"],
        "count": len(scored),
        "practice_count": len(practice),
        "rules": dict(Counter(item.rules for item in scored)),
        "practice_rules": dict(Counter(item.rules for item in practice)),
        "information": info,
        "manifest_hash": data["form"]["manifest_hash"],
        "param_hash": data["model"]["param_hash"],
        "verified_stems": 220,
        "blanked_answer_cells": blanked,
    }


def publish(path, payload):
    # Write privately, then atomically install only if the path is absent.
    with NamedTemporaryFile(dir=path.parent) as temp:
        temp.write(payload)
        temp.flush()
        try:
            path.hardlink_to(temp.name)
        except FileExistsError:
            with path.open("rb") as existing:
                if file_digest(existing, "sha256").hexdigest() != digest(payload):
                    raise BuildError("Existing form artifact differs; it was preserved") from None


def build_forms(output=FORMS):
    inputs = read_inputs()
    items, blanked = read_bank(inputs)
    forms, practice = assemble(items)
    with ZipFile(BytesIO(inputs["Construction Elements.zip"])) as archive:
        palette = [palette_svg(archive.read(f"Option{i}.svg")) for i in range(1, 21)]
    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    summaries = []
    for form_id, scored in forms.items():
        data = artifact(form_id, scored, practice, digest(inputs["Item Data.xlsx"]))
        summary = summarize(data, scored, practice, blanked)
        publish(output / f"{form_id}.json", json_bytes(data))
        publish(output / f"{form_id}.summary.json", json_bytes(summary))
        summaries.append(summary)
    publish(output / "elements.json", json_bytes(palette))
    publish(output / "features.json", json_bytes(read_features(inputs["Item Data.xlsx"])))
    return summaries


def load_form(form_id, directory=FORMS):
    if form_id not in (SEALED, DEV):
        raise BuildError("OPENIQ_FORM must be gf-omib-v0.1 or dev")
    data = json.loads((directory / f"{form_id}.json").read_bytes())
    manifest_hash = data["form"].pop("manifest_hash")
    if data["form"]["form_id"] != form_id or manifest_hash != digest(json_bytes(data)):
        raise BuildError("Private form manifest failed verification")
    data["form"]["manifest_hash"] = manifest_hash
    return data


def read_features(workbook_bytes):
    workbook = load_workbook(BytesIO(workbook_bytes), read_only=True, data_only=True)
    features = {}
    try:
        for item_id, *flags, count in workbook["Item Data"].iter_rows(
            min_row=2, min_col=2, max_col=9, values_only=True,
        ):
            if any(flag not in (0, 1) for flag in flags) or sum(flags) != count:
                raise BuildError("Unexpected workbook rule flags")
            features[str(item_id)] = [rule for rule, flag in zip(RULES, flags) if flag]
    finally:
        workbook.close()
    return features


def load_features(directory=FORMS):
    path = directory / "features.json"
    if not path.is_file():
        # Existing installs may already have verified forms from before the sidecar.
        features = read_features(read_inputs()["Item Data.xlsx"])
        publish(path, json_bytes(features))
    return json.loads(path.read_bytes())
