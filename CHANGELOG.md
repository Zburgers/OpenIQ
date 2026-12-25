# Changelog

## 0.3.0 (26 December 2026)

First public release.

### Added

- Profiles: add, switch and delete people, each with their own tests, results and drafts. Results from older versions move into a profile called "Me".
- History page with every finished test in the current profile.
- A plain verdict on the result, with a table of IQ ranges and how common each one is.
- OpenIQ now starts without the puzzle files. The personality profile works, and the reasoning test explains what is missing.
- [`docs/METHOD.md`](docs/METHOD.md): how the numbers are made, what was checked and what failed.

### Changed

- The combined results page is now called Summary, so it is not confused with profiles.
- The development copy is labelled "OpenIQ test copy".

### Known gaps

- The puzzle files are not included and currently cannot be downloaded without the authors' access. See the README.
- Tested on Fedora with Chrome only.
- The IQ step has not been validated against a full IQ test.

## 0.2.0 (25 December 2026)

Not published as a release.

- 24-puzzle reasoning test with an estimated IQ, its range, reasons and a full trace.
- IPIP-NEO-120 personality profile compared with 339,977 adults.
- Extra tasks, summary and system pages, exports, and the `./openiq` launcher.
