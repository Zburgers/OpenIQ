"""Command line entry points for the local assessment."""

import argparse
import json
import os
import sys

from .config import DEV, FORMS, SEALED
from .fetch import FetchError, fetch_all
from .forms import BuildError, build_forms


def ensure_forms():
    """Build the private forms if any part is missing. Built forms need no source files."""
    needed = [f"{form}{suffix}" for form in (SEALED, DEV) for suffix in (".json", ".summary.json")]
    if not all((FORMS / name).is_file() for name in (*needed, "elements.json", "features.json")):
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

    if args.command == "prepare":
        try:
            ensure_forms()
        except (BuildError, FetchError) as exc:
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
    form_id = os.environ.get("OPENIQ_FORM", SEALED)
    if form_id not in (SEALED, DEV):
        parser.exit(1, "OPENIQ_FORM must be gf-omib-v0.1 or dev\n")

    import uvicorn

    from .api import create_app

    try:
        ensure_forms()
        app = create_app(form_id=form_id, port=port)
    except (BuildError, FetchError) as exc:
        parser.exit(1, f"{exc}\n")
    except Exception:
        parser.exit(1, "Could not open the local form or session store\n")
    # Uvicorn prints the bound URL after startup succeeds. Access logging is
    # disabled so session and per-item tokens never appear in server logs.
    uvicorn.run(app, host="127.0.0.1", port=port, access_log=False, proxy_headers=False)


if __name__ == "__main__":
    sys.exit(main())
