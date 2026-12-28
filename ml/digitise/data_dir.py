"""Where the datasets, models and photos are. They are never in git.

ECG_DATA_DIR wins. Otherwise `data/` beside the repository (ECG-AI_KG/project + ECG-AI_KG/data), so that editors do not
scan it, or `data/` inside the repository. The same rule is in backend/ecg_server/settings.py. Standard library only.
"""

from __future__ import annotations

import os
from pathlib import Path


def find_data_dir(repo: Path) -> Path:
    if os.environ.get("ECG_DATA_DIR"):
        return Path(os.environ["ECG_DATA_DIR"])
    beside = repo.parent / "data"
    # Only ours: another project's `data` folder has no `third_party/ECG-Digitiser`.
    return beside if not (repo / "data").is_dir() and (beside / "third_party/ECG-Digitiser").is_dir() else repo / "data"


DATA = find_data_dir(Path(__file__).resolve().parents[2])
