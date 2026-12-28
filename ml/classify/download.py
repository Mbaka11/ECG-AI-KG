"""Download the PTB-XL 1.0.3 files the classifier needs (100 Hz signals and two tables).

    python -m classify.download [PTBXL_DIR]        (from ml/; default <data folder>/ptbxl)

Source: https://physionet.org/content/ptb-xl/1.0.3/ (CC BY 4.0). physionet.org redirects file
downloads to PhysioNet's own open bucket; every extracted file is checked against the
SHA256SUMS.txt that physionet.org serves itself. One 1.8 GB zip is far kinder to the server than
43,000 small requests. Re-running resumes a partial zip and skips finished work.
"""

from __future__ import annotations

import hashlib
import re
import shutil
import sys
import time
import zipfile
from pathlib import Path

import requests

from digitise.data_dir import DATA

BASE = "https://physionet.org"
ZIP_URL = f"{BASE}/content/ptb-xl/get-zip/1.0.3/"
SUMS_URL = f"{BASE}/files/ptb-xl/1.0.3/SHA256SUMS.txt"
WANTED = re.compile(r"^(ptbxl_database\.csv|scp_statements\.csv|records100/\d{5}/\d{5}_lr\.(?:dat|hea))$")
N_FILES = 2 + 2 * 21799


def fetch(url: str, dest: Path, tries: int = 20) -> None:
    """Download with resume: bytes go to `dest.part`, renamed when complete."""
    if dest.exists():
        return
    part = dest.with_name(dest.name + ".part")
    for attempt in range(tries):
        have = part.stat().st_size if part.exists() else 0
        try:
            with requests.get(url, headers={"Range": f"bytes={have}-"} if have else {}, stream=True, timeout=60) as r:
                if r.status_code != 416:  # 416 = nothing left to download
                    r.raise_for_status()
                    resumed = r.status_code == 206
                    total = int(r.headers.get("Content-Length", 0)) + (have if resumed else 0)
                    done, mark = have if resumed else 0, time.time()
                    with open(part, "ab" if resumed else "wb") as fh:
                        for chunk in r.iter_content(1 << 20):
                            fh.write(chunk)
                            done += len(chunk)
                            if time.time() - mark > 20:
                                mark = time.time()
                                print(f"  {dest.name}: {done / 1e6:,.0f} / {total / 1e6:,.0f} MB", flush=True)
                    if total and done < total:
                        raise requests.ConnectionError(f"stopped at {done} of {total} bytes")
            part.replace(dest)
            return
        except (requests.ConnectionError, requests.Timeout, requests.exceptions.ChunkedEncodingError) as e:
            print(f"  retry {attempt + 1}: {e}", flush=True)
            time.sleep(min(60, 3 * (attempt + 1)))
    raise RuntimeError(f"could not download {url}")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def download(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    done = root / "records100.complete"
    if done.exists():
        print(f"PTB-XL 100 Hz already complete in {root}")
        return
    if shutil.disk_usage(root).free < 6e9:
        raise RuntimeError("less than 6 GB of free disk space")
    sums_file = root / "SHA256SUMS.txt"
    fetch(SUMS_URL, sums_file)
    sums = {}
    for line in sums_file.read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        if WANTED.match(name):
            sums[name] = digest
    if len(sums) != N_FILES:
        raise RuntimeError(f"expected {N_FILES} checksums, found {len(sums)}")

    todo = [n for n, d in sums.items() if not (root / n).exists() or sha256(root / n) != d]
    print(f"{len(sums) - len(todo)} files verified, {len(todo)} to extract", flush=True)
    if todo:
        archive = root / "ptb-xl-1.0.3.zip"
        fetch(ZIP_URL, archive)
        with zipfile.ZipFile(archive) as z:
            members = {}
            for m in z.namelist():  # drop the archive's top folder; only whitelisted names are written
                members[m.split("/", 1)[-1]] = m
            for name in todo:
                data = z.read(members[name])
                if hashlib.sha256(data).hexdigest() != sums[name]:
                    raise RuntimeError(f"checksum mismatch: {name}")
                out = root / name
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(data)
        archive.unlink()  # everything needed is extracted and verified
    done.write_text("sha256 verified\n")
    print(f"done: {len(sums)} files verified in {root}")


if __name__ == "__main__":
    download(Path(sys.argv[1]) if len(sys.argv) > 1 else DATA / "ptbxl")
