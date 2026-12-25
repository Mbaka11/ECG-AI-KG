"""Start the server: `uv run --project backend ecg-server` from the repository root."""

from __future__ import annotations

import logging

import uvicorn

from . import settings
from .app import create_app


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    uvicorn.run(create_app(), host=settings.HOST, port=settings.PORT, server_header=False)


if __name__ == "__main__":
    main()
