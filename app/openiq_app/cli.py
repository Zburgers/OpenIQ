"""Command line entry points for the local assessment."""

import argparse
import json
import os
import re
import sys

from .config import DEV, FORMS, NO_PUZZLES, SEALED
from .fetch import FetchError, fetch_all
from .forms import BuildError, build_forms


def ensure_forms(form_id):
    """Build the private forms if the chosen one is missing. Built forms need no source files."""
    needed = (f"{form_id}.json", f"{form_id}.summary.json", "elements.json", "features.json")
    if not all((FORMS / name).is_file() for name in needed):
        print("Getting the puzzle files and building the test. This happens once.", file=sys.stderr)
        fetch_all()
        build_forms()


def main():
    parser = argparse.ArgumentParser(prog="openiq-app")
    parser.add_argument("command", choices=("build-forms", "fetch", "prepare", "serve"))
    args = parser.parse_args()
    if args.command == "build-forms":
        try:
            for summary in build_forms():
                print(json.dumps(summary, sort_keys=True))
        except BuildError as exc:
            parser.exit(1, f"{exc}\n")
        except Exception:
            parser.exit(1, "Could not build forms from the verified local inputs\n")
        return
    if args.command == "fetch":
        try:
            for summary in fetch_all():
                print(json.dumps(summary, sort_keys=True))
        except FetchError as exc:
            parser.exit(1, f"{exc}\n")
        except Exception:
            parser.exit(1, "Could not download the OMIB inputs; check your network connection\n")
        return

    form_id = os.environ.get("OPENIQ_FORM", SEALED)
    if form_id not in (SEALED, DEV):
        parser.exit(1, "OPENIQ_FORM must be gf-omib-v0.1 or dev\n")
    if args.command == "prepare":
        try:
            ensure_forms(form_id)
        except FetchError as exc:
            if form_id == DEV:
                parser.exit(1, f"{exc}\n")
            print(f"{exc}\nStarting without the reasoning test and extra tasks. The personality profile works.", file=sys.stderr)
        except BuildError as exc:
            parser.exit(1, f"{exc}\n")
        except Exception:
            parser.exit(1, "Could not build forms from the verified local inputs\n")
        return

    try:
        port = int(os.environ.get("OPENIQ_PORT", "8765"))
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError:
        parser.exit(1, "OPENIQ_PORT must be an integer from 1 to 65535\n")

    public_url = os.environ.get("OPENIQ_PUBLIC_URL") or None
    if public_url and not re.fullmatch(r"https://[a-z0-9.-]+(:[0-9]{1,5})?", public_url):
        parser.exit(1, "OPENIQ_PUBLIC_URL must look like https://name.example.ts.net:8765, with no path\n")

    import uvicorn

    from .api import create_app

    try:
        try:
            ensure_forms(form_id)
        except FetchError:
            if form_id == DEV:
                raise
            form_id = NO_PUZZLES
        app = create_app(form_id=form_id, port=port, public_url=public_url)
    except (BuildError, FetchError) as exc:
        parser.exit(1, f"{exc}\n")
    except Exception:
        parser.exit(1, "Could not open the local form or session store\n")
    # Uvicorn prints the bound URL after startup succeeds. Access logging is
    # disabled so session and per-item tokens never appear in server logs.
    uvicorn.run(app, host="127.0.0.1", port=port, access_log=False, proxy_headers=False)


if __name__ == "__main__":
    sys.exit(main())
