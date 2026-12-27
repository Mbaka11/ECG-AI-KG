import numpy as np
import pandas as pd
import pytest

cv2 = pytest.importorskip("cv2")
pytest.importorskip("wfdb")
pytest.importorskip("torch")

from digitise import qr_index, select_fresh_pack as S  # noqa: E402


def acute_table():
    rows = [(s, n, g, p, v) for s, n in ((1, 0), (0, 1), (0, 0)) for g in (0, 1) for p, v in ((0, 0),) * 6 + ((1, 0), (0, 1))]
    t = pd.DataFrame(rows, columns=["STEMI", "NSTEMI", "gender", "Paced", "VF_VT"])
    t["AMI"], t["UA"], t["split"] = t["STEMI"] | t["NSTEMI"], 0, "test"
    t["Patient_id"] = [f"P{i // 2}" for i in range(len(t))]  # two ECGs each
    t["ecg_row_record"] = [f"{i:05d}.dat" for i in range(len(t))]
    return t


def test_acute_pages_are_distinct_usable_test_patients():
    t = acute_table()
    train = t.assign(split="train", Patient_id="X" + t["Patient_id"])
    both = pd.concat([t, train], ignore_index=True)
    flat = np.zeros(len(both), bool)
    flat[0] = True
    p = S.pick_acute(both, flat)
    assert len(p) == 12 and p["Patient_id"].is_unique and set(p["split"]) == {"test"}
    assert p["Paced"].sum() == p["VF_VT"].sum() == 0 and 0 not in p.index
    assert p["cls"].value_counts().to_dict() == {"STEMI": 4, "NSTEMI": 4, "none": 4} and p["gender"].sum() == 6


@pytest.mark.parametrize("text, record", [("ECGAIKG:ptbxl:00180_hr_norhythm", "00180_hr_norhythm"), ("ECGAIKG:chongqing:cq04825", "cq04825"),
                                          ("https://example.com", None), ("ECGAIKG:other:1", None)])
def test_qr_text(text, record):
    m = qr_index.PREFIX.fullmatch(text)
    assert (m.group(1) if m else None) == record
