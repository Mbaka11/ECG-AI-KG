"""Start the server: `uv run --project backend ecg-server` from the repository root."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

import uvicorn

from . import settings
from .app import create_app
from .digitiser import NetworkProcess


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="ecg-server", description="Local analysis server (proof of concept)", allow_abbrev=False)
    # On purpose a command-line option only: no environment variable or setting can turn it on by accident.
    ap.add_argument("--replay", type=Path, metavar="FOLDER",
                    help="TEST MODE without the network and the GPU: return the outputs saved in FOLDER (see replay.py)")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    if a.replay is not None:
        if not a.replay.is_dir():
            ap.error(f"{a.replay} is not a folder")
        logging.getLogger("ecg_server").warning("TEST MODE: saved network outputs from %s, no photo is really read", a.replay)
    uvicorn.run(create_app(NetworkProcess(replay=a.replay)), host=settings.HOST, port=settings.PORT, server_header=False)


if __name__ == "__main__":
    main()
