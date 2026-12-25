"""Fetch tests run against a local HTTP server with made-up bytes only."""

import hashlib
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import quote, unquote

import pytest

from openiq_app.fetch import FetchError, expected_files, fetch_files
from openiq_app.forms import INPUTS


PAYLOADS = {name: f"made-up bytes for {name}".encode() for name in INPUTS}


def make_server(payloads, hits):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(unquote(self.path))
            body = payloads.get(unquote(self.path).lstrip("/"))
            if body is None:
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


@pytest.fixture()
def served(tmp_path):
    hits = []
    server = make_server({name: PAYLOADS[name] for name in INPUTS}, hits)
    yield f"http://127.0.0.1:{server.server_port}", hits
    server.shutdown()


def expected_for(base):
    return {
        name: (f"{base}/{quote(name)}", hashlib.sha256(PAYLOADS[name]).hexdigest())
        for name in INPUTS
    }


def test_success_downloads_all(served, tmp_path):
    base, _ = served
    summaries = fetch_files(expected_for(base), tmp_path)
    assert [(s["file"], s["status"]) for s in summaries] == [(n, "downloaded") for n in INPUTS]
    for name in INPUTS:
        assert (tmp_path / name).read_bytes() == PAYLOADS[name]


def test_bad_checksum_discards_file(served, tmp_path):
    base, _ = served
    expected = expected_for(base)
    expected[INPUTS[0]] = (expected[INPUTS[0]][0], "0" * 64)
    with pytest.raises(FetchError, match="SHA-256"):
        fetch_files(expected, tmp_path)
    assert not (tmp_path / INPUTS[0]).exists()


def test_existing_mismatch_is_preserved(served, tmp_path):
    base, hits = served
    target = tmp_path / INPUTS[1]
    target.write_bytes(b"something else entirely")
    with pytest.raises(FetchError, match="preserved"):
        fetch_files(expected_for(base), tmp_path)
    assert target.read_bytes() == b"something else entirely"


def test_already_present_skips_download(tmp_path):
    for name in INPUTS:
        (tmp_path / name).write_bytes(PAYLOADS[name])
    expected = {
        name: ("http://127.0.0.1:1/unreachable", hashlib.sha256(PAYLOADS[name]).hexdigest())
        for name in INPUTS
    }
    summaries = fetch_files(expected, tmp_path)
    assert all(s["status"] == "present" for s in summaries)


def test_offline_error_is_clear(tmp_path):
    expected = {name: ("http://127.0.0.1:1/unreachable", "0" * 64) for name in INPUTS}
    with pytest.raises(FetchError, match="network connection"):
        fetch_files(expected, tmp_path)


def test_expected_files_comes_from_upstream_map():
    expected = expected_files()
    assert set(expected) == set(INPUTS)
    assert all(url.startswith("https://osf.io/download/") for url, _ in expected.values())


def test_sign_in_page_is_reported_as_closed(tmp_path):
    class Page(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html;charset=UTF-8")
            self.end_headers()
            self.wfile.write(b"<html>sign in</html>")

        def log_message(self, *_args):
            pass

    with HTTPServer(("127.0.0.1", 0), Page) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/x"
        with pytest.raises(FetchError, match="signing in"):
            fetch_files({name: (url, "0" * 64) for name in INPUTS}, tmp_path)
        server.shutdown()
    assert not list(tmp_path.iterdir())
