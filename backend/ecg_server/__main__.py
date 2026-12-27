"""Start the server: `uv run --project backend ecg-server` from the repository root."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

import uvicorn

from . import settings
from .access import CODE_FILE, CODE_VARIABLE, WEB_DIR, Access, AccessError
from .app import create_app
from .digitiser import NetworkProcess


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="ecg-server", description="Local analysis server (proof of concept)", allow_abbrev=False)
    # On purpose a command-line option only: no environment variable or setting can turn it on by accident.
    ap.add_argument("--replay", type=Path, metavar="FOLDER",
                    help="TEST MODE without the network and the GPU: return the outputs saved in FOLDER (see replay.py)")
    t = ap.add_argument_group("test-access mode", "a phone reaches this server through an HTTPS tunnel that you open "
                              "yourself; printed test pages only (backend/README.md)")
    t.add_argument("--public-host", metavar="NAME", help="turn the mode on, for this one exact host name")
    t.add_argument("--web", type=Path, metavar="FOLDER", help=f"web build of the app (default: {WEB_DIR})")
    t.add_argument("--access-code-file", type=Path, metavar="FILE",
                   help=f"file with the login code (default: ${CODE_VARIABLE}, then {CODE_FILE})")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    if a.replay is not None:
        if not a.replay.is_dir():
            ap.error(f"{a.replay} is not a folder")
        logging.getLogger("ecg_server").warning("TEST MODE: saved network outputs from %s, no photo is really read", a.replay)
    if a.public_host is None:
        if a.web or a.access_code_file:
            ap.error("--web and --access-code-file need --public-host")
        uvicorn.run(create_app(NetworkProcess(replay=a.replay)), host=settings.HOST, port=settings.PORT, server_header=False)
        return
    try:
        access = Access.load(a.public_host, a.web, a.access_code_file)
    except AccessError as e:
        ap.error(str(e))
    logging.getLogger("ecg_server").warning(
        "TEST ACCESS for one public host, with login. Printed test pages only. Close the tunnel after the session.")
    # No access log and no forwarded headers: a tunnel sends the visitor's address, and it must not reach the log.
    uvicorn.run(create_app(NetworkProcess(replay=a.replay), access=access), host=settings.HOST, port=settings.PORT,
                server_header=False, access_log=False, proxy_headers=False, limit_concurrency=100)


if __name__ == "__main__":
    main()
