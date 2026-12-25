"""PTB-XL tables, labels, patient-safe split, and the input format shared by training and photos.

Everything that feeds the network goes through `prepare`, so a PTB-XL record and a digitised
photo look the same to it: 12 leads on a 10 s time axis at 100 Hz, plus 12 "is this sample known"
masks.
"""

from __future__ import annotations

import ast
import os
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from scipy.signal import resample_poly

from digitise.metrics import COLUMN_OF  # lead -> 2.5 s column of the 3x4 page

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("ECG_DATA_DIR", ROOT / "data"))  # a git worktree has no data/ of its own
PTBXL = DATA / "ptbxl"
OUT = DATA / "classifier"  # current model, used by the server
OUT_V2 = DATA / "classifier_v2"  # age/sex and hyperparameter study (STUDY.md)

LEADS = ["I", "II", "III", "aVR", "aVL", "aVF", "V1", "V2", "V3", "V4", "V5", "V6"]
SUPERCLASSES = ["NORM", "MI", "STTC", "CD", "HYP"]
CLASSES = [*SUPERCLASSES, "AFIB"]
FS, N = 100, 1000  # 10 s at 100 Hz
SEG = N // 4  # one 2.5 s column
SCALE_MV = 0.25  # fixed for everyone: dividing by each record's own std would erase voltage (HYP)
CLIP_MV = 5.0

# PTB-XL ecg_ids printed for the phone-photo test (48 records on 54 pages, data/photo_pack/pack.csv).
# Kept here because data/ is git-ignored: without the list, a fresh clone would train on them.
PHOTO_TEST_IDS = (
    9, 38, 40, 57, 172, 180, 210, 218, 240, 318, 336, 449, 452, 512, 569, 581, 598, 611, 892, 943,
    1014, 1157, 1391, 1853, 3805, 4893, 6231, 6295, 7075, 7443, 7967, 8153, 8215, 8450, 8504, 8981,
    9108, 10806, 11664, 12235, 13913, 14653, 15834, 15865, 16046, 17419, 17866, 20406,
)


# --- tables, labels, split ------------------------------------------------------------------
def make_labels(scp_codes: pd.Series, statements: pd.DataFrame) -> pd.DataFrame:
    """Multi-label targets, one column per class.

    Rule: a statement counts whenever it is listed, whatever its likelihood. In PTB-XL likelihood 0
    means "not stated", not "absent"; this is also the rule of the official example code. A record
    without any diagnostic statement gets NaN for the five superclasses (unknown, not negative).
    AFIB is a rhythm statement; atrial flutter (AFLT) is not counted as AFIB.
    """
    diag = statements[statements["diagnostic"] == 1]["diagnostic_class"].to_dict()
    rows = []
    for codes in scp_codes:
        supers = {diag[c] for c in codes if c in diag}
        row = {c: float(c in supers) if supers else np.nan for c in SUPERCLASSES}
        rows.append({**row, "AFIB": float("AFIB" in codes)})
    return pd.DataFrame(rows, index=scp_codes.index)[CLASSES]


def load_table(root: Path = PTBXL) -> pd.DataFrame:
    """ptbxl_database.csv + label columns + `split` (train / val / test / excluded)."""
    df = pd.read_csv(root / "ptbxl_database.csv", index_col="ecg_id")
    df["patient_id"] = df["patient_id"].astype(int)
    codes = df["scp_codes"].map(ast.literal_eval)
    df = df.join(make_labels(codes, pd.read_csv(root / "scp_statements.csv", index_col=0)))
    df["split"] = make_split(df)
    check_no_leakage(df)
    return df


def make_split(df: pd.DataFrame, photo_ids=PHOTO_TEST_IDS) -> pd.Series:
    """Official folds: 1-8 train, 9 val, 10 test. Photo-test patients never enter train or val."""
    split = df["strat_fold"].map(lambda f: "train" if f <= 8 else "val" if f == 9 else "test")
    photo_patients = set(df.loc[list(photo_ids), "patient_id"])
    split[df["patient_id"].isin(photo_patients) & (split != "test")] = "excluded"
    return split


def check_no_leakage(df: pd.DataFrame, photo_ids=PHOTO_TEST_IDS) -> None:
    who = {s: set(df.loc[df["split"] == s, "patient_id"]) for s in ("train", "val", "test")}
    who["photo"] = set(df.loc[list(photo_ids), "patient_id"])
    for a, b in [("train", "val"), ("train", "test"), ("val", "test"), ("train", "photo"), ("val", "photo")]:
        both = who[a] & who[b]
        if both:
            raise AssertionError(f"{len(both)} patients in both {a} and {b}")


# --- age and sex --------------------------------------------------------------------------------
AGE_BANDS = {"<40": 30.0, "40-64": 55.0, "65+": 74.0}  # band -> its median age in the training folds
DEMO_UNKNOWN = (0.0, 0.0, 0.0, 0.0)


def clean_age(age):
    """PTB-XL stores every age above 89 as 300 (privacy rule). They all become 90."""
    return np.minimum(age, 90.0)


def age_band(age: float) -> str:
    return "<40" if age < 40 else "40-64" if age < 65 else "65+"


def encode_demo(age: float | None = None, sex: str | None = None, band: str | None = None) -> tuple[float, ...]:
    """(scaled age, age known, sex, sex known). Everything is optional; `band` is used when `age` is missing.

    sex: "male", "female" or None.
    """
    if age is None and band is not None:
        age = AGE_BANDS[band]
    if age is not None and not 0 <= age:  # also refuses NaN
        raise ValueError(f"age: {age}")
    a = (0.0, 0.0) if age is None else ((float(clean_age(age)) - 60) / 17, 1.0)
    s = (0.0, 0.0) if sex is None else ({"male": -1.0, "female": 1.0}[sex], 1.0)
    return (*a, *s)


def demo_table(df: pd.DataFrame, mode: str = "exact") -> np.ndarray:
    """(records, 4) for PTB-XL rows. mode: exact, band, unknown, age (sex hidden) or sex (age hidden)."""
    rows = []
    for age, sex in zip(df["age"], df["sex"]):
        age = None if pd.isna(age) or mode in ("unknown", "sex") else float(clean_age(age))
        sex = None if pd.isna(sex) or mode in ("unknown", "age") else ("male", "female")[int(sex)]  # 0 = male
        rows.append(encode_demo(None, sex, age_band(age)) if mode == "band" and age is not None else encode_demo(age, sex))
    return np.array(rows, np.float32)


def augment_demo(exact: torch.Tensor, band: torch.Tensor, g: torch.Generator | None = None) -> torch.Tensor:
    """Training versions of the demographics: exact age or band, each of age and sex sometimes hidden."""
    r = lambda: torch.rand(len(exact), 1, device=exact.device, generator=g)  # noqa: E731
    d = torch.where(r() < 0.5, exact, band)
    both = r() >= 0.25
    age_on, sex_on = both & (r() >= 0.15), both & (r() >= 0.15)
    return d * torch.cat([age_on, age_on, sex_on, sex_on], dim=1)


# --- signals ----------------------------------------------------------------------------------
def load_signals(df: pd.DataFrame, root: Path = PTBXL, cache: Path | None = None) -> np.ndarray:
    """All 100 Hz records as int16 microvolts, shape (records, 12, 1000), in the order of `df`."""
    cache = cache or OUT / "ptbxl_100hz_uv.npy"
    if cache.exists():
        x = np.load(cache)
        if x.shape == (len(df), 12, N):
            return x
    x = np.empty((len(df), 12, N), dtype=np.int16)
    for i, name in enumerate(df["filename_lr"]):
        head = (root / f"{name}.hea").read_text().splitlines()
        if i == 0 or i % 500 == 0:  # format is constant in this dataset; spot-check it
            assert head[0].split()[1:4] == ["12", "100", "1000"], head[0]
        assert all(line.split()[1:3] == ["16", "1000.0(0)/mV"] for line in head[1:13]), name
        assert [line.split()[-1].upper() for line in head[1:13]] == [c.upper() for c in LEADS], name
        x[i] = np.fromfile(root / f"{name}.dat", dtype="<i2").reshape(N, 12).T
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.save(cache, x)
    return x


# --- input format -----------------------------------------------------------------------------
def photo_mask() -> torch.Tensor:
    """(12, 1000) bool: what a 3x4 page with a lead II rhythm strip shows."""
    m = torch.zeros(12, N, dtype=torch.bool)
    for i, lead in enumerate(LEADS):
        c = COLUMN_OF[lead]
        m[i, c * SEG : (c + 1) * SEG] = True
    m[LEADS.index("II")] = True
    return m


def prepare(mv: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
    """(B, 12, 1000) mV + bool mask -> (B, 24, 1000) network input.

    The median of each lead's known samples is removed (the baseline on paper is arbitrary) and the
    result is divided by one fixed constant, so real amplitudes survive. Unknown samples are 0 with
    mask 0.
    """
    x = torch.where(mask, mv, torch.nan)
    x = torch.nan_to_num(x - torch.nanmedian(x, dim=-1, keepdim=True).values)
    return torch.cat([x.clamp(-CLIP_MV, CLIP_MV) / SCALE_MV, mask.to(x.dtype)], dim=1)


def _to_100hz(x: np.ndarray, max_gap: int = 50) -> tuple[np.ndarray, np.ndarray]:
    """500 Hz with NaN holes -> (100 Hz signal, known mask). Holes up to 0.1 s are interpolated."""
    ok = np.isfinite(x)
    if ok.sum() < 2:
        n = len(x) // 5
        return np.zeros(n), np.zeros(n, bool)
    filled = np.interp(np.arange(len(x)), np.flatnonzero(ok), x[ok])
    known = ok.copy()
    edges = np.flatnonzero(np.diff(np.concatenate([[1], ok.astype(int), [1]])))
    for a, b in zip(edges[::2], edges[1::2]):  # [a, b) is a hole
        if b - a <= max_gap:
            known[a:b] = True
    y = resample_poly(filled, 1, 5, padtype="line")  # default zero padding would add a step at the edges
    return y, known[::5][: len(y)]


def digitised_to_input(sig: dict[str, np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    """Digitiser output ({lead: mV at 500 Hz}, 3x4 page) -> (mV, mask) on the 10 s axis.

    Known digitiser artefact: one stray pixel of a short lead far to the right makes upstream treat
    the lead as a 10 s strip, and it comes back as 5000 stretched samples, mostly NaN. The plotted
    part is one 2.5 s column by construction of the page, so it is squeezed back to 1250 samples.
    """
    mv, mask = np.zeros((12, N), np.float32), np.zeros((12, N), bool)
    for i, lead in enumerate(LEADS):
        x = sig.get(lead)
        if x is None or not np.isfinite(x).any():
            continue
        x, start = np.asarray(x, float), COLUMN_OF[lead] * SEG
        if lead != "II" and len(x) > 1300:
            ok = np.flatnonzero(np.isfinite(x))
            parts = np.split(ok, np.flatnonzero(np.diff(ok) > 500) + 1)
            part = max(parts, key=len)  # drops the stray pixels
            x = x[part[0] : part[-1] + 1]
            x = x[np.linspace(0, len(x) - 1, 1250).round().astype(int)]
        y, known = _to_100hz(x)
        n = min(len(y), N - start)
        mv[i, start : start + n], mask[i, start : start + n] = y[:n], known[:n]
    return np.where(mask, mv, 0), mask


# --- augmentation -----------------------------------------------------------------------------
def augment(mv: torch.Tensor, is_photo: torch.Tensor, g: torch.Generator | None = None):
    """Digitiser-like errors on a batch of true signals. Returns (mV, mask).

    mv: (B, 12, 1000); is_photo: (B,) bool, which samples get the 3x4 page mask. Ranges were set by
    hand from the kind of errors a digitiser makes; they were NOT tuned on the photo test set.
    """
    B, dev = len(mv), mv.device
    rand = lambda *s: torch.rand(*s, device=dev, generator=g)  # noqa: E731
    randn = lambda *s: torch.randn(*s, device=dev, generator=g)  # noqa: E731
    t = torch.arange(N, device=dev, dtype=mv.dtype)

    # time: paper-speed error up to 5 %, plus up to 0.1 s start error, separate for each lead
    speed = 1 + (rand(B, 1, 1) - 0.5) * 0.1 * (rand(B, 1, 1) < 0.5)
    where = t * speed + (rand(B, 12, 1) - 0.5) * 0.2 * FS
    mask = (where >= 0) & (where <= N - 1)
    where = where.clamp(0, N - 1)
    lo = where.floor().long().clamp(max=N - 2)
    frac = where - lo
    x = mv.gather(2, lo) * (1 - frac) + mv.gather(2, lo + 1) * frac

    # smoothing by the pixel grid
    k = torch.exp(-0.5 * (torch.arange(-4, 5, device=dev, dtype=mv.dtype) / 1.2) ** 2)
    soft = torch.nn.functional.conv1d(x.reshape(-1, 1, N), (k / k.sum())[None, None], padding=4).view_as(x)
    w = rand(B, 1, 1) * (rand(B, 1, 1) < 0.5)
    x = x * (1 - w) + soft * w

    # amplitude: calibration error of the page (about 7 %) and of each lead (3 %)
    x = x * torch.exp(0.07 * randn(B, 1, 1)) * (1 + 0.03 * randn(B, 12, 1))
    # baseline wander (paper not flat) and noise
    for _ in range(2):
        freq = 0.05 + 0.65 * rand(B, 12, 1)
        x = x + 0.08 * rand(B, 12, 1) * torch.sin(2 * torch.pi * (freq * t / FS + rand(B, 12, 1)))
    x = x + 0.03 * rand(B, 1, 1) * randn(B, 12, N)

    # page layout, then what a bad photo loses: holes in a lead, whole leads, the rhythm strip
    mask &= photo_mask().to(dev) | ~is_photo[:, None, None]
    gap_at, gap_len = rand(B, 12, 1) * N, 10 + 90 * rand(B, 12, 1)
    has_gap = (rand(B, 1, 1) < 0.3) & (rand(B, 12, 1) < 0.3)
    mask &= ~(has_gap & (t >= gap_at) & (t < gap_at + gap_len))
    mask &= ~((rand(B, 1, 1) < 0.25) & (rand(B, 12, 1) < 0.2))
    strip_lost = (is_photo & (rand(B) < 0.1))[:, None] & (t >= SEG)
    mask[:, LEADS.index("II")] &= ~strip_lost
    return x, mask
