"""Write backend/openapi.json from the code: `uv run --project backend python -m ecg_server.export_openapi`."""

from __future__ import annotations

import json
from pathlib import Path

from .app import create_app


def main() -> None:
    out = Path(__file__).resolve().parents[1] / "openapi.json"
    out.write_text(json.dumps(create_app().openapi(), indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
