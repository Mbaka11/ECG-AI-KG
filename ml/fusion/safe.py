"""Rules that keep credentialed data private: where files may live, and what may be printed.

Everything this package prints goes through here: counts are rounded, small counts are hidden, and an unexpected
error shows its type and place but never its message, because the message can quote a patient's row.
"""

from __future__ import annotations

import functools
import os
import sys
import traceback
from pathlib import Path

MIN_CELL = 10


class FusionError(Exception):
    """A message written by us, without any data in it: safe to print."""


# --- folders ------------------------------------------------------------------------------------
def outside_git(path: Path) -> Path:
    """The resolved path, or an error if it is inside any git checkout or worktree."""
    path = Path(path).expanduser().resolve()
    for folder in (path, *path.parents):
        if (folder / ".git").exists():
            raise FusionError("refused: this folder is inside a git repository. Keep MIMIC files elsewhere.")
    return path


def data_dir() -> Path:
    """MIMIC_DIR, with the sub-folders ed/, hosp/ and ecg/ (see README.md)."""
    if not os.environ.get("MIMIC_DIR"):
        raise FusionError("set MIMIC_DIR to your local MIMIC folder (outside the repository)")
    path = outside_git(os.environ["MIMIC_DIR"])
    if not path.is_dir():
        raise FusionError("MIMIC_DIR is not a folder")
    return path


def out_dir() -> Path:
    """MIMIC_OUT, by default MIMIC_DIR/fusion_out. Holds row-level files: same protection as the data."""
    path = outside_git(os.environ.get("MIMIC_OUT") or data_dir() / "fusion_out")
    path.mkdir(parents=True, exist_ok=True)
    return path


# --- printing -----------------------------------------------------------------------------------
def count(n: int) -> str:
    """Rounded to tens, so that two printed counts cannot be subtracted to find a small one."""
    return f"<{MIN_CELL}" if n < MIN_CELL else f"~{int(n / 10 + 0.5) * 10}"


def rate(k: int, n: int) -> str:
    """k / n, with a bound instead of the value when k or n - k is a small count."""
    if n < 2 * MIN_CELL:
        return "hidden"
    if k < MIN_CELL:
        return f"<{MIN_CELL / n:.2f}"
    if n - k < MIN_CELL:
        return f">{1 - MIN_CELL / n:.2f}"
    return f"{k / n:.2f}"


def guarded(main):
    """Wrap a command: our own messages are shown, any other error is reduced to its type and place."""
    @functools.wraps(main)
    def run(*args, **kwargs):
        try:
            return main(*args, **kwargs)
        except FusionError as e:
            sys.exit(f"error: {e}")
        except Exception as e:  # noqa: BLE001
            here = Path(__file__).parent
            ours = [f for f in traceback.extract_tb(e.__traceback__) if Path(f.filename).parent == here]
            place = f"{Path(ours[-1].filename).name}:{ours[-1].lineno}" if ours else "unknown place"
            sys.exit(f"error: {type(e).__name__} at {place}. The message is hidden because it may contain patient data.")
    return run
