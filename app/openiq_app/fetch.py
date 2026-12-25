"""Download the pinned OMIB inputs from OSF. Standard library only."""

from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import shutil
import tempfile
import urllib.error
import urllib.request
import zipfile

from .config import BUNDLE_SHA256, BUNDLE_URL, UPSTREAM, UPSTREAM_MAP
from .forms import INPUTS


class FetchError(ValueError):
    pass


# Seen on 2026-12-25: every OMIB link led to a sign-in page. OpenIQ hosts a copy of the
# files under the licence the authors gave in the paper (GPLv3). See external/OMIB_NOTICE.md.
CLOSED = (
    "Could not download the puzzle files. OpenIQ's own copy was not reachable, and the authors' site asks for a sign-in. "
    "Check your connection and start again, or put the original files in external/downloads/omib/."
)


def digest(data):
    return sha256(data).hexdigest()


def expected_files(map_path=UPSTREAM_MAP):
    """Read pinned (url, sha256) pairs for the builder inputs from the map."""
    expected = {}
    for line in Path(map_path).read_text().splitlines():
        columns = [column.strip() for column in line.split("|")[1:-1]]
        if columns and columns[0].strip("`") in INPUTS:
            expected[columns[0].strip("`")] = (columns[2].strip("`"), columns[5].strip("`"))
    missing = [name for name in INPUTS if name not in expected]
    if missing:
        raise FetchError(f"Upstream map lists no pinned file for {', '.join(missing)}")
    return expected


# Per address and per read, not for the whole file. A host with one dead address moves on to the next quickly.
TIMEOUT = 6


def _download(url, temp_file):
    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT) as response, open(temp_file, "wb") as out:
            if response.headers.get_content_type() == "text/html":
                raise FetchError(CLOSED)
            shutil.copyfileobj(response, out)
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        raise FetchError(f"Could not download {url}; check your network connection") from exc


def fetch_files(expected, dest=UPSTREAM):
    """Fetch each pinned file into dest. Returns [{file, status}]."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    summaries = []
    for name in INPUTS:
        url, sha = expected[name]
        target = dest / name
        if target.is_file() and digest(target.read_bytes()) == sha:
            summaries.append({"file": name, "status": "present"})
            continue
        if target.exists():
            raise FetchError(
                f"Existing file {name} does not match the pinned SHA-256; "
                "it was preserved. Remove or replace it manually, then retry"
            )
        handle, temp_name = tempfile.mkstemp(dir=dest, prefix=".fetch-", suffix=".part")
        os.close(handle)
        try:
            _download(url, temp_name)
            data = Path(temp_name).read_bytes()
            if digest(data) != sha:
                raise FetchError(f"Downloaded {name} does not match the pinned SHA-256; it was discarded")
            Path(temp_name).replace(target)
        except BaseException:
            try:
                Path(temp_name).unlink()
            except OSError:
                pass
            raise
        summaries.append({"file": name, "status": "downloaded"})
    return summaries


def fetch_bundle(expected, dest=UPSTREAM, url=BUNDLE_URL, sha=BUNDLE_SHA256):
    """Fetch every missing file from OpenIQ's copy of the item bank. Files already present are never touched."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    if all((dest / name).is_file() for name in INPUTS):
        return fetch_files(expected, dest)  # only verifies
    with tempfile.TemporaryDirectory(dir=dest, prefix=".fetch-") as folder:
        packed = Path(folder) / "bundle.zip"
        _download(url, packed)
        data = packed.read_bytes()
        if digest(data) != sha:
            raise FetchError("The downloaded puzzle files do not match the pinned SHA-256; they were discarded")
        with zipfile.ZipFile(BytesIO(data)) as bundle:
            for name in INPUTS:
                if not (dest / name).exists():
                    part = Path(folder) / "part"
                    part.write_bytes(bundle.read(name))
                    part.replace(dest / name)
    return fetch_files(expected, dest)


def fetch_all(dest=UPSTREAM, map_path=UPSTREAM_MAP):
    expected = expected_files(map_path)
    try:
        return fetch_bundle(expected, dest)
    except FetchError:
        return fetch_files(expected, dest)
