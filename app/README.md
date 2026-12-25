# Local matrix assessment

Install Python 3.12 or newer and uv. Keep the checksum-pinned OMIB files in
`external/downloads/omib/`. Run these commands from the repository root.

- `make test-forms` verifies the source files and builds the sealed, development
  and practice sets under `data/private/forms/`. The output contains aggregate
  summaries. An existing sealed form is preserved.
- `make iq-dev` starts the development form with its own session database.
  Use it for development and QA.
- `make iq` starts the sealed form by default. Open the loopback URL printed on startup
  (default `http://127.0.0.1:8765/`). Set `OPENIQ_PORT` to use a different port.
- `make app-test` runs the server tests with development items.
- `make form-check` checks the sealed form by hash and count, without showing items.

Sessions resume from local SQLite. The assessment handles consent and instructions,
practice, versioned forms and stems, response capture and deterministic scoring
with the published OMIB model. The report includes theta, uncertainty, reference
sample, version hashes and limitations. Time, device, input and focus are recorded
as descriptive metadata. Item content and session data stay under the gitignored
local paths.

The assessment does not turn percent correct into IQ, apply time-based ability
penalties, silently alter stimulus geometry, hide the calibration sample or
claim to measure Full Scale IQ. The sealed form is reserved for the personal
baseline. Develop and test with the disjoint development and practice sets.
