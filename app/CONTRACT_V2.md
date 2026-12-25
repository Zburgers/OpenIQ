# OpenIQ v0.2 contract: IQ estimate, insights, trace, personality, standalone launch

Extends `app/CONTRACT.md`, which still applies unless this file says otherwise. Worktree root:
`/home/naki/Desktop/itsthatnewshit/worktree/isthisreal/OpenIQ/feat/gf-test-v01`

**Owner decision, 2026-12-25:** the owner wants an IQ number, reasons for it, and a personality profile. This replaces the
earlier "never show an IQ" rule. The honesty rule stays: every number shows its range and what it rests on, and nothing
is presented as a clinical or normed IQ test result.

Still absolute: nobody opens, prints or runs the sealed form `gf-omib-v0.1` (use `dev`), no OMIB content or personal
results in git (the repo is PUBLIC), the answer key never reaches the browser before completion, 127.0.0.1 only.
The owner has NOT sat the test yet. The sealed form's manifest hash must stay
`4570f7bfc8eb89a6b9e0a916977c171cb012dee9664222c7b17d01c77eb7aed8`.

## Owners

| Path | Owner |
|---|---|
| `app/openiq_app/{api,sessions,reports,forms,iq,insights,trace}.py`, `app/tests/test_api.py`, `test_iq.py`, `test_insights.py` | backend |
| `app/openiq_app/personality.py`, `app/openiq_app/personality/` data, `app/tests/test_personality.py` | personality |
| `app/openiq_app/{cli,fetch}.py`, `openiq` (root launcher), `scripts/`, `Makefile`, `README.md`, `app/README.md`, `app/tests/test_fetch.py` | launcher |
| `app/web/` | frontend |

## IQ estimate (`iq.py`, pure functions)

IQ = M + S * (theta - mu) / sigma, on the usual mean 100, SD 15 scale. Uncertainty is propagated by deterministic
quadrature or a fixed-seed simulation over the theta posterior and these assumptions:

| Quantity | Value | Basis |
|---|---|---|
| M, mean IQ of the OMIB sample (German medical-school applicants) | Normal(110, 5) | No study reports it. Undergraduates average about 102 (Uttl et al. 2024 meta-analysis, doi 10.14293/pr2199.000694.v2). A small group of German engineering students averaged 116 (2013, doi 10.1017/s0021932013000266) |
| S, SD of IQ in that sample | Normal(13, 1.5) | Narrower than 15: Koch et al. (2022) expect restricted variance |
| mu, sigma, sample mean and SD on the theta scale | Normal(0.3, 0.2), Normal(0.9, 0.1) | `studies/002-omib-replication/SCALE_CHECK.md` |

Name shown everywhere: "Estimated IQ (matrix reasoning)". Never "Full Scale IQ" except in the negation. Never use labels
such as gifted, superior or impaired.

## Report additions (`GET /api/sessions/{sid}/report`)

```json
"iq": {"estimate": 108, "range95": [93, 124], "percentile": 70, "percentile_range": [32, 95],
       "measurement_only_range95": [101, 116], "at_ceiling": false, "at_floor": false,
       "assumptions": [{"name": "", "value": "", "basis": "", "doi": null}],
       "sensitivity": [{"label": "If applicants average 102", "estimate": 100}, {"label": "If they average 116", "estimate": 114}],
       "method_version": "iq-anchor-0.2"},
"insights": {
  "headline": "one plain sentence",
  "drivers": [{"kind": "strength|cost|pace|pattern|caution", "title": "", "detail": "", "evidence": "4 of 5 correct, 2.9 expected"}],
  "by_rule": [{"rule": "Rotation", "plain": "what the rule means", "n": 9, "correct": 6, "expected": 5.1}],
  "by_complexity": [{"rules": 1, "n": 4, "correct": 4, "expected": 3.8}],
  "near_misses": {"count": 2, "definition": "wrong by one or two elements", "iq_if_right": 112},
  "pace": {"median_ms_correct": 0, "median_ms_wrong": 0, "first_half_ms": 0, "second_half_ms": 0},
  "reliability_note": "why these breakdowns are hints: small counts, overlapping rules"
},
"trace": [{"n": 1, "rules": 1, "difficulty": -1.2, "result": "correct|wrong|skipped|not_reached", "elements_off": 0,
           "rt_ms": 0, "chance": 0.93, "surprise": "expected|unexpected", "theta_after": 0.4, "se_after": 0.7, "iq_after": 111}]
```

`iq` is null when `score` is null. `expected` is the model's expected number correct at the final theta. `chance` is the
model's chance of a right answer at the final theta. Rule flags come from the workbook columns C to H and go in a
separate private file `data/private/forms/features.json`, so the sealed form file does not change. An insight sentence
must follow from the numbers: name a rule or complexity group only when n >= 4, |correct - expected| >= 1.0 and it is at least two standard errors
from the model (one item alone gave false patterns to 60% of simulated people who had none; this gives 7%). Insights describe this sitting, not fixed traits.

Sessions now also store the submitted 20-character response, per-item start and end times, and toggle count (optional
`toggles` in the response body). The key is compared server-side only.

| Call | Returns |
|---|---|
| `GET /api/sessions/{sid}/timeline` | `[{at_ist, event, detail}]`: created, practice answers, each scored answer (number and time only), focus loss, finished, scored, tasks. 409 unless complete |
| `GET /api/sessions/{sid}/review` | complete only: `[{n, stem_url, response, solution, result}]`, records `reviewed_at`; stems at `/api/sessions/{sid}/review/{n}.svg` |
| `GET /api/results` | `{matrix: [{session_id, completed_at_ist, iq, range95, theta, form_id}], personality: [{id, completed_at_ist, domains: [{key, name, percentile}]}]}` newest first |
| `GET /api/system` | versions, form id and hash, scoring and IQ method versions, database path, log path, checks: `[{name, ok, detail}]` (form hash verifies, parameters load, a known pattern scores to its expected value) |

A structured log goes to `data/private/logs/app.jsonl`: time, event, route, status, duration. Never answers, tokens,
item data or query strings. Existing sessions in the database must still load.

If a retake happens after `review` was opened, the report's quality block says so.

## Personality

IPIP-NEO-120 (Johnson 2014, doi 10.1016/j.jrp.2014.05.003). Public-domain IPIP items: 5 domains, 30 facets, 4 items each,
5-point scale "Very inaccurate" to "Very accurate".

| Call | Body or result |
|---|---|
| `GET /api/personality/items` | `{version, instructions, scale: [{value: 1, label}], items: [{id, text}]}` (id 1 to 120 in Johnson's order; no trait or keying shown) |
| `POST /api/personality/results` | `{answers: {"1": 4}, duration_ms}` -> `{id}`; 422 unless all 120 are answered 1 to 5 |
| `GET /api/personality/results/{id}` | result below |

```json
{"id": "", "completed_at_ist": "",
 "domains": [{"key": "O", "name": "Openness", "percentile": 71, "raw": 0, "level": "low|middle|high", "summary": "",
              "facets": [{"key": "O1", "name": "Imagination", "percentile": 80, "level": "high", "summary": ""}]}],
 "highlights": ["the few most distinctive facets, in plain words"],
 "quality": {"longest_same_answer_run": 0, "duration_ms": 0, "notes": []},
 "reference": {"text": "who the percentiles compare with", "n": 0, "citation": "", "doi": ""},
 "limitations": [""]}
```

Percentiles come from `app/openiq_app/personality/norms.json` (facet and domain mean and SD computed from Johnson's public
raw data; the file is supplied separately with its provenance). Python API: `personality.items()`,
`personality.score(answers: dict[int, int], duration_ms) -> dict` (everything above except id and time), and
`personality.VERSION`. The backend owner wires the routes and storage. No personality-to-IQ link is ever claimed, no
types, no clinical words.

## Standalone launch

`./openiq` from the repo root: checks for uv, downloads the four OMIB files from OSF when missing (pinned URLs and SHA-256
in `studies/002-omib-replication/UPSTREAM_MAP.md`), builds the forms when missing, starts the server, opens the browser,
and says how to stop. If the server is already running it only opens the browser. `./openiq --dev` uses the dev form.
`./openiq install` adds a desktop-menu entry for the current user, `./openiq uninstall` removes it.

## Profiles (v0.3)

One person per profile, no passwords. The server holds one active profile. Every session and personality result belongs
to one profile. Results saved before v0.3 are moved into a profile called "Me" on the first start.

| Call | Body or result |
|---|---|
| `GET /api/profiles` | `[{id, name, active, created_at_ist, n_reasoning, n_personality, unfinished}]` |
| `POST /api/profiles` | `{name}` (1 to 40 characters, unique ignoring case) -> `{id, name}`, and switches to it; 409 `profile_exists` |
| `POST /api/profiles/{id}/switch` | `{id, name}` |
| `DELETE /api/profiles/{id}` | Deletes the profile and everything saved in it. Returns the profile now in use; deleting the last one creates a new, empty "Me" |

- `GET /api/meta` adds `profile: {id, name}`. Its counts, `open_session` and `GET /api/results` cover the active profile only.
- `POST /api/sessions` and `POST /api/personality/results` take an optional `profile_id`. If it is not the active profile
  they answer 409 `profile_changed`, so a stale tab cannot save into another person's results.
- Reports, timelines, reviews and personality results of an inactive profile answer 409 `other_profile`.
- A sitting in progress can still be answered after a switch, so no answer is lost.
- `matrix` rows in `GET /api/results` add `n_correct` and `n_total`.

## Without the puzzle files (v0.3)

If the OMIB files are missing and cannot be downloaded, the server starts with form `none`: `n_scored` is 0,
`POST /api/sessions` answers 503 `puzzles_missing`, and everything else works. `./openiq --dev` still stops with an error.

## Types, tests and people (v0.4)

| Call | Body or result |
|---|---|
| `GET /api/types`, `GET /api/types/{key}` | The sixteen types. `key` is four letters, H or L, for extraversion, openness, agreeableness, conscientiousness |
| `GET /api/personality/results/{id}` | Adds `type`: the type's text, `near` (types across a close line), `stress` and `matches` |
| `GET /api/tasks`, `POST /api/tasks/{task_id}` | Cognitive test results of the active profile. Body: `{task_version, seed, score, summary, trials, profile_id?}`. Replaces `POST /api/sessions/{sid}/tasks/{task_id}` |
| `GET /api/people` | `{me, tasks, people, pairs}`. Only profiles that joined, and friends added by code |
| `POST /api/people/join` `{iq, tasks}`, `DELETE /api/people/join` | Join, change what is shown, or leave. Needs a personality result |
| `GET /api/people/code`, `POST /api/people/import` `{code}` | Own card as a code; add a card or a rating |
| `GET /api/people/compare/{a}/{b}` | `{people, rates: {love, friends, work}, notes}` |
| `GET /api/people/statements`, `POST /api/people/{id}/rating` `{answers}` | 20 answers from 1 to 5. Returns a `code` to send back if the person is on another computer |
| `DELETE /api/people/friends/{id}` | Remove a friend and the ratings that involve them |

- A code is `OIQ1-` and base64url of a CRC-32 and JSON. It is not signed or encrypted. Everything in it is untrusted:
  every field is type-checked and range-checked, and unknown fields are dropped.
- The IQ on a card comes from the first finished sitting. Test scores are each person's best.
- Codes and cards never hold answers, item content or facet scores.
- The better direction for each test is in both `people.py` and `tasks/index.js`; a test keeps them equal.
