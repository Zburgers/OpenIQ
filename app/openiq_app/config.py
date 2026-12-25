"""Locations and identifiers for the local research app."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# uv installs the app editable. Use the invoking worktree, never the cwd.
PRIVATE = ROOT / "data" / "private"
FORMS = PRIVATE / "forms"
UPSTREAM = ROOT / "external" / "downloads" / "omib"
UPSTREAM_MAP = ROOT / "studies" / "002-omib-replication" / "UPSTREAM_MAP.md"
BUNDLE_URL = "https://github.com/Zburgers/OpenIQ/releases/download/omib-files-1/omib-2022-original-files.zip"
BUNDLE_SHA256 = "c82cfdcc9171db12f1c81ba8030467645c9c73667d544f4a45058e97ec30f6f2"
WEB = ROOT / "app" / "web"

SEALED = "gf-omib-v0.1"
DEV = "dev"
# Served when the puzzle files are missing: everything except the reasoning test works.
NO_PUZZLES = "none"
FORM_VERSION = "0.1"
MODEL_ID = "omib-2pl"
MODEL_VERSION = "2022-2pl-logistic-n01-v1"
