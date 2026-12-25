# Local matrix assessment

Install Python 3.12 or newer and uv. The quickest way to run everything from
the repository root is `./openiq` (checks for the pinned OMIB files when
missing, builds the forms when missing, serves, and opens the browser);
`./openiq --dev` uses the development form. Run these commands from the
repository root for the individual steps.

- `openiq-app fetch` (or `make fetch`) downloads the four pinned OMIB files
  the builder needs into `external/downloads/omib/`, verifying SHA-256. OSF asks
  for a sign-in as of December 2026, so this works only if access reopens.
  Files already present are skipped; an existing file that does not match
  is preserved and reported, never overwritten.
- `make test-forms` verifies the source files and builds the sealed, development
  and practice sets under `data/private/forms/`. The output contains aggregate
  summaries. An existing sealed form is preserved.
- `make iq-dev` starts the development form with its own session database.
  Use it for development and QA.
- `make iq` starts the sealed form by default. Open the loopback URL printed on startup
  (default `http://127.0.0.1:8765/`). Set `OPENIQ_PORT` to use a different port.
- `make app-test` runs the server tests with development items.
- `make form-check` checks the sealed form by hash and count, without showing items.

Without the puzzle files `./openiq` starts with the reasoning test and extra tasks off and
everything else on. The development form still needs them.

Each person gets a profile, and sessions and results belong to one profile.
Sessions resume from local SQLite. The assessment handles consent and instructions,
practice, versioned forms and stems, response capture and deterministic scoring
with the published OMIB model. The report includes the ability estimate, an
estimated IQ (matrix reasoning) with a 95% range and its stated assumptions,
reference sample, version hashes and limitations. The estimate is not normed on
a general population and is not Full Scale IQ. Time, device, input and focus are recorded
as descriptive metadata. Item content and session data stay under the gitignored
local paths.

The assessment does not turn percent correct into IQ, apply time-based ability
penalties, silently alter stimulus geometry, hide the calibration sample or
claim to measure Full Scale IQ. The sealed form is reserved for the personal
baseline. Develop and test with the disjoint development and practice sets.
