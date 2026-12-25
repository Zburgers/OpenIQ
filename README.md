# OpenIQ

**An open, local IQ-style reasoning test and personality profile that shows how it got every number.**

Take 24 matrix puzzles, get an estimated IQ with its range, and see which answers moved it. Then answer 120 statements for a personality profile. Everything runs and stays on your computer.

![Example result: the estimated IQ, a plain verdict, the 95% range and a table of IQ ranges](docs/images/result.png)

*Example from the six-puzzle practice form.*

> [!IMPORTANT]
> The IQ here is an experimental estimate from one kind of puzzle. It is not a Full Scale IQ, it has not been normed on a general population, and it must not be used for clinical, educational or employment decisions.

## Run it

You need Linux or macOS, `python3` (3.12 or newer) and [uv](https://docs.astral.sh/uv/). It has been tested on Fedora with Chrome; other systems and browsers have not been tested.

```sh
git clone https://github.com/Zburgers/OpenIQ.git
cd OpenIQ
./openiq
```

Your browser opens at `http://127.0.0.1:8765/`. Press Ctrl+C in the terminal to stop.

| Command | What it does |
|---|---|
| `./openiq` | Starts the app and opens the browser |
| `./openiq install` | Adds OpenIQ to your desktop menu (Linux). `./openiq uninstall` removes it |
| `./openiq --dev` | Starts a six-puzzle copy for testing the app, with its own separate results |

### The puzzles need one extra step

The puzzles come from the [Open Matrices Item Bank](https://doi.org/10.3390/jintelligence10030041) (OMIB). **They are not in this repository, and OpenIQ cannot download them at the moment:** as of December 2026 the authors' [OSF project](https://osf.io/4km79/) asks for a sign-in.

Without them, OpenIQ still starts and the personality profile works, but the reasoning test and extra tasks stay off. To turn the reasoning test on, get these four files from the authors, put them in `external/downloads/omib/`, and start OpenIQ again:

- `Item Data.xlsx`
- `Figural Matrices.zip`
- `Construction Elements.zip`
- `Web Version.zip`

OpenIQ checks each file against a [pinned checksum](studies/002-omib-replication/UPSTREAM_MAP.md) and builds the test from them.

## What you get

- **Estimated IQ** with a 95% range, a plain verdict, and a table of what each IQ range is called and how common it is.
- **Why it came out that way:** your most costly miss and most valuable solve, results by kind of rule, near misses, pace, and the estimate after every answer.
- **Personality:** five broad traits and 30 narrower ones, as percentiles against 339,977 adults who took the same questionnaire online.
- **Extra tasks:** digit span, symbol match and rotation. Raw results only; they never change the IQ.
- **Profiles:** add, switch and delete people. Each profile keeps its own tests, history and summary. There are no passwords.
- **Exports:** Markdown and JSON, or print the summary page.
- **System page:** self-checks, versions, and a timeline of each sitting.

Take the reasoning test once, rested, and before looking at any answers. Later attempts can come out higher because the puzzles are familiar, and the app notes that on the result.

## How the IQ is worked out

1. **Your answers become an ability score.** You build each answer from 20 parts, so lucky guesses almost never work. A two-parameter item response model weighs each puzzle by its published difficulty and how well it separates people.
2. **The ability score becomes an IQ.** The published study did not measure its applicants' average IQ. OpenIQ assumes about 110 and carries the doubt about that into the range.
3. **The range covers both kinds of doubt:** how few puzzles there are, and how uncertain step 2 is. This is why it is wide.

The estimate tops out around 133. Time never changes the score.

[**docs/METHOD.md**](docs/METHOD.md) has the formulas, every assumption, what was checked, what failed, and what nobody knows yet.

## Privacy

The app listens only on your own computer and has no account, tracking or upload. Results are in `data/private/sessions.sqlite3`, which git ignores. Deleting a profile erases its results from that file. On first start uv downloads the Python packages, and OpenIQ tries the puzzle download.

## Research behind it

| Used for | Source |
|---|---|
| Puzzles and their difficulty | Koch, Spinath, Greiff & Becker (2022), [Open Matrices Item Bank](https://doi.org/10.3390/jintelligence10030041) |
| Average IQ of comparable students | Uttl et al. (2024), [undergraduates](https://doi.org/10.14293/pr2199.000694.v2); [German engineering students](https://doi.org/10.1017/s0021932013000266) (2013) |
| Personality questionnaire and comparison data | Johnson (2014), [IPIP-NEO-120](https://doi.org/10.1016/j.jrp.2014.05.003); [item and data sources](app/openiq_app/personality/SOURCES.md) |
| Reference scoring software | Chalmers (2012), [mirt](https://doi.org/10.18637/jss.v048.i06) |
| Second item bank, under study | Chierchia et al. (2019), [MaRs-IB](https://doi.org/10.1098/rsos.190232); Zorowitz et al. (2023), [its calibration](https://doi.org/10.3758/s13428-023-02067-8) |

The full list is in [`resources/SOURCES.md`](resources/SOURCES.md), with BibTeX in [`resources/references.bib`](resources/references.bib).

## Find your way around

| Path | What is there |
|---|---|
| [`app/`](app/) | The app: Python server and plain JavaScript pages |
| [`psychometrics/`](psychometrics/) | The scoring package, its [specification](psychometrics/SCORING_SPEC.md), and the R checks |
| [`studies/`](studies/) | Attempts to reproduce published results, including what did not match |
| [`docs/METHOD.md`](docs/METHOD.md) | How the numbers are made |
| [`docs/research/verticals/`](docs/research/verticals/) | Background reading, from intelligence theory to ethics |
| [`ROADMAP.md`](ROADMAP.md) | What has to be true before stronger claims |
| [`CHANGELOG.md`](CHANGELOG.md) | What changed in each version |

## Contributing

Read [`CONTRIBUTING.md`](CONTRIBUTING.md) first. Never post puzzles or answers in issues, screenshots or pull requests, because that spoils the test for others. Develop with `./openiq --dev`.

```sh
make app-test                                                # server tests (needs the puzzle files)
node --test app/web/tests/*.test.js app/web/tasks/tests/*.test.js
(cd psychometrics/openiq_scoring && uv run pytest)             # scoring tests
```

## Principles

1. **Evidence before claims.** A score means only what its data, comparison group and uncertainty allow.
2. **No fake precision.** No IQ without its range and its assumptions. Never from raw accuracy or speed.
3. **Reproduce before inventing.** Published results come first, including the ones that fail to reproduce.
4. **Version everything.** Forms, models, norms and reports can all be traced.
5. **Ethics before research on people.** Collecting data for publication needs ethics review first.

## License

OpenIQ's own code is under the [MIT license](LICENSE). Papers, datasets and test items keep their own licenses, and the MIT license does not cover them. See [`resources/SOURCES.md`](resources/SOURCES.md) and [`external/README.md`](external/README.md). To cite OpenIQ, use [`CITATION.cff`](CITATION.cff).
