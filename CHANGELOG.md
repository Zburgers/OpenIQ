# Changelog

## Unreleased

- `OPENIQ_PUBLIC_URL` lets you reach OpenIQ from your other devices through a private proxy such as Tailscale Serve.
- Links to OpenIQ from chats and other sites now open instead of showing an error.

## 0.4.0 (26 December 2026)

### Added

- The puzzle files now download by themselves, so a fresh copy has a working reasoning test.
- Sixteen personality types with strengths, weak points, friendship, love, work and best matches.
- People page: leaderboards, match rates for love, friendship and work, and ratings of each other.
- Codes for comparing with friends on other computers, without a server.
- Six more cognitive tests: block span, two-back, reaction time, colour words, trails and number series.

### Changed

- Cognitive tests no longer need the reasoning test first, and each result is kept in the history. Results of extra tasks from 0.3.0 stay in that sitting's report.
- System moved from the menu to the bottom of the page.

### Known gaps

- Match rates and types rest on weak evidence. [`docs/METHOD.md`](docs/METHOD.md) explains it.
- The cognitive tests have no comparison group.
- Tested on Fedora with Chrome only.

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
