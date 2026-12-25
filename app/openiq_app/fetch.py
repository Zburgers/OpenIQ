"""Download the pinned OMIB inputs from OSF. Standard library only."""

from hashlib import sha256
import os
from pathlib import Path
import shutil
import tempfile
import urllib.error
import urllib.request

from .config import UPSTREAM, UPSTREAM_MAP
from .forms import INPUTS


class FetchError(ValueError):
    pass


# Seen on 2026-12-25: every OMIB link led to a sign-in page. The licence of the data
# files is unresolved, so OpenIQ does not mirror them or look for another route.
CLOSED = (
    "The OMIB project on OSF no longer offers these files without signing in. "
    "If you already have the original files, put them in external/downloads/omib/ and start again. "
    "Otherwise ask the authors for access: https://osf.io/4km79/"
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


def _download(url, temp_file):
    try:
        with urllib.request.urlopen(url, timeout=60) as response, open(temp_file, "wb") as out:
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


def fetch_all(dest=UPSTREAM, map_path=UPSTREAM_MAP):
    return fetch_files(expected_files(map_path), dest)
