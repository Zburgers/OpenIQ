# App contract: Gf v0.1 on OMIB (fixed form, local, single user)

Working root: `/home/naki/Desktop/itsthatnewshit/worktree/isthisreal/OpenIQ/feat/gf-test-v01`

One matrix-reasoning test that runs on this machine: real OMIB items, published 2PL parameters, EAP score with
uncertainty. It reports a fluid-reasoning estimate relative to the OMIB calibration sample. It never reports an IQ.

## Why OMIB and not MaRs

MaRs stimuli are not obtainable right now (the OSF storage listing is empty). OMIB images, keys and 2PL parameters
are local and checksum-verified. MaRs and OMIB scores stay on separate scales and are never combined.

## Hard rules

1. **Blinding.** The owner will sit the scored form. Nobody prints, logs, screenshots, or writes into chat, docs, tests
   or tracked files any scored item ID, image, code, solution or per-item parameter. Counts, ranges and hashes are fine.
   Development, tests and QA use the `dev` form only.
2. **Nothing from OMIB in tracked files.** The licence for the data files is unresolved. OMIB content is read from
   `external/downloads/omib/` and built into `data/private/` (both gitignored).
3. **The key never reaches the browser.** Column O ("Complete Item Code") has nine groups and the ninth IS the answer.
   The API sends the stem only. Scoring is server-side.
4. No IQ number, percentile, band or population comparison anywhere. No time bonus or penalty.
5. No new dependency without need. Python via `uv`. No CDN or network assets in the frontend.

## Layout and owners

| Path | Owner |
|---|---|
| `psychometrics/openiq_scoring/` (package + tests), `psychometrics/fixtures/`, `psychometrics/R/parity_*.R` | scoring |
| `app/pyproject.toml`, `app/openiq_app/` (bank build, form assembly, API, storage, report), `app/tests/`, `Makefile` | server |
| `app/web/` except `app/web/tasks/` | frontend |
| `app/web/tasks/` | tasks |
| `studies/001-mars-replication/` | study 001 |

Do not edit another owner's paths. Do not commit. Do not spawn subagents.

## Scoring package (used by the server)

`psychometrics/openiq_scoring/` is a uv-installable package named `openiq-scoring` (numpy only). The server depends on
it by path.

```python
from openiq_scoring import score, ItemParams, ScoringError, NoEstimate
score(form: dict, model: dict, params: dict[str, ItemParams], responses: dict[str, int]) -> ScoreResult | NoEstimate
# ItemParams(a: float, b: float, c: float = 0.0)
# ScoreResult: theta_eap, se_eap, ci95 (lo, hi), theta_map, se_map, n_observed, n_total, grid_bounds, grid_step,
#              num_err, flags, model_id, model_version, form_id, form_version, manifest_hash, param_hash; .to_dict()
test_information(params, thetas) -> np.ndarray
```

`form` = `{form_id, form_version, manifest_hash, item_ids}`; `model` = `{model_id, model_version, family, param_source,
param_hash}`. Families: `1PL`, `2PL`, `3PL`. OMIB uses `2PL` (c = 0), logistic metric with no 1.7 constant. Behaviour
follows `psychometrics/SCORING_SPEC.md` sections 2 to 6.

## Forms

Built by `openiq-app build-forms` into `data/private/forms/{form_id}.json`, with a content-free summary (counts, rule
distribution, information by theta, hashes) in `data/private/forms/{form_id}.summary.json`.

- `gf-omib-v0.1` (sealed): 24 scored items. Seeded, deterministic, algorithmic assembly: maximise information across
  theta -2.5 to +2, balance the number of rules (1 to 5), screen out missing or unstable parameters (a outside 0.6 to
  3.5, b outside -3 to 2.5), order by difficulty. Rebuilding with the same inputs gives the same manifest hash. An
  existing sealed form is never overwritten.
- `dev`: 6 scored items, disjoint from the sealed form.
- 3 practice items, one or two rules, disjoint from both. Same practice set for both forms.
- `OPENIQ_FORM` picks the form. Default `gf-omib-v0.1`. Tests and QA set `dev`.

## Response semantics

- An answer is a 20-character string of `0`/`1` over the 20 elements in order. Exact match = 1, anything else = 0, as in
  OMIB's own instructions.
- An explicit skip counts as 0, as in OMIB, and is reported as skipped. This stops people raising a score by skipping
  hard items. The UI says so before the test starts.
- Items never reached (session ended early) are missing and excluded from the likelihood.
- Forward only. No feedback on scored items. No time limit (the calibration study had none).

## HTTP API (JSON, 127.0.0.1 only, port `OPENIQ_PORT`, default 8765)

| Call | Body | Returns |
|---|---|---|
| `GET /api/meta` | | `{form_id, form_version, manifest_hash, n_practice, n_scored, completed_sessions, open_session: state or null}` |
| `POST /api/sessions` | `{consent: true, device: {device_class, input_method, viewport, ua_family}}` | `{session_id, state}`; 409 `session_open` with the state while a scored sitting is unfinished |
| `GET /api/sessions/{sid}` | | `state` |
| `GET /api/sessions/{sid}/stem/{item_token}.svg` | | the matrix image, last cell empty |
| `POST /api/sessions/{sid}/responses` | `{item_token, response: "20 chars" or null, rt_ms}` | practice: `{correct, solution, state}`; scored: `{accepted: true, state}` |
| `POST /api/sessions/{sid}/finish` | `{item_token}`, 409 if stale | ends early, `{state}` |
| `POST /api/sessions/{sid}/events` | `{type: "focus_loss" or "visibility_hidden"}` | `{ok: true}` |
| `POST /api/sessions/{sid}/tasks/{task_id}` | the task's result object | `{ok: true}` |
| `GET /api/sessions/{sid}/report` | | report below; 409 unless complete |
| `GET /api/sessions/{sid}/report.md` | | the same report as Markdown, download |
| `GET /api/elements/{1..20}.svg` | | answer-palette element (100 x 100 viewBox) |

`state` = `{session_id, stage: "practice"|"scored"|"complete", position (1-based), total (in this stage), item_token,
n_practice, n_scored}`. `item_token` is random per session and does not reveal the item ID. Submitting a token that is
not the current one returns 409 with the current state, so a double click cannot answer two items. Sessions persist in
SQLite at `data/private/sessions.sqlite3` and resume after a refresh or restart. Errors: `{error: code, message}`.

### Report

```json
{"headline": "Experimental fluid-reasoning (matrix) estimate. Not Full Scale IQ.",
 "score": {"theta_eap": 0.0, "se_eap": 0.0, "ci95": [0.0, 0.0], "theta_map": 0.0, "se_map": 0.0} ,
 "no_estimate_reason": null,
 "descriptive": {"n_correct": 0, "n_observed": 0, "n_total": 0, "n_skipped": 0, "n_not_reached": 0},
 "reference": {"text": "...", "citation": "Koch, Spinath, Greiff & Becker (2022)", "doi": "10.3390/jintelligence10030041"},
 "versions": {"form_id": "", "form_version": "", "manifest_hash": "", "model_id": "", "model_version": "", "param_hash": "", "scoring_version": ""},
 "quality": {"focus_loss_count": 0, "visibility_hidden_count": 0, "median_rt_ms": 0, "total_time_ms": 0, "device": {}, "prior_completed_sessions": 0},
 "information": [{"theta": -3.0, "info": 0.0}],
 "experimental_tasks": {},
 "limitations": ["..."], "completed_at_ist": "..."}
```

`score` is null when there is no estimate. The reference text names the sample: German medical-school applicants in an
unproctored online study, reported as N = 2,572 in the abstract and N = 2,561 in the methods section. A selected,
high-achieving group, not a population norm. No per-item results in the report.

## Extra tasks (`app/web/tasks/`)

Optional, offered after the matrix test. Original, procedurally generated, uncalibrated. Raw results only: no score, no
composite, no ability label. `app/web/tasks/index.js` exports:

```js
export const TASKS = [{id, title, minutes, blurb, load: () => import("./digit-span.js")}]
// each task module:
export function run(container, {signal, seed}) // -> Promise<{task_version, seed, summary: {label: value}, trials: [...]}>
```

Tasks inherit CSS variables from the page (`--bg --surface --text --muted --line --accent --accent-text --radius`) and
the classes `.btn`, `.btn-primary`. Task-only styles live in `app/web/tasks/tasks.css`.
