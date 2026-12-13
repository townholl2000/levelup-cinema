"""Launch on loopback. External PostgreSQL is used only when requested."""

import argparse
import os
import threading
import webbrowser
from contextlib import nullcontext

from waitress import serve

from server.database import ROOT, initialize, local_database


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--external", action="store_true", help="Use CINEMA_DATABASE_URL"
    )
    parser.add_argument(
        "--init", action="store_true", help="Prepare an empty external DB"
    )
    parser.add_argument(
        "--open", action="store_true", help="Open the application in a browser"
    )
    args = parser.parse_args()
    if args.external and not os.getenv("CINEMA_DATABASE_URL"):
        parser.error("Set CINEMA_DATABASE_URL first.")
    # Continue using the original local cluster on an in-place upgrade.
    legacy = ROOT / ".levelup"
    folder = legacy if (legacy / "pgdata" / "PG_VERSION").exists() else ROOT / ".cinny"
    source = (
        nullcontext(os.environ["CINEMA_DATABASE_URL"])
        if args.external
        else local_database(folder)
    )
    with source as dsn:
        if not args.external or args.init:
            initialize(dsn)
        from server.app import create_app

        app = create_app(dsn)
        url = "http://127.0.0.1:5000"
        print(f"Cinny   {url}   Ctrl+C to stop", flush=True)
        if args.open:
            threading.Timer(1, lambda: webbrowser.open(url)).start()
        serve(app, host="127.0.0.1", port=5000, threads=6)


if __name__ == "__main__":
    main()
