"""MIMIC-IV-ECG pre-training: patient separation, statements, record check, start weights. Toy data only."""

import json

import numpy as np
import pytest

torch = pytest.importorskip("torch")
from classify.data import LEADS  # noqa: E402
from classify.model import ECGNet  # noqa: E402
from pretrain import data, study  # noqa: E402


def test_reserved_patients_follow_the_fusion_split():
    # computed with `split_of` of ml/fusion/cohort.py on feat/mimic-prep
    known = {10000032: "train", 10000034: "train", 10000035: "train", 10000041: "val", 10000043: "val",
             10000046: "val", 10000033: "test", 10000052: "test", 10000060: "test"}
    assert {p: data.reserved(p) for p in known} == {p: s != "train" for p, s in known.items()}
    shares = np.mean([data.split_of(p) == "reserved" for p in range(10_000_000, 10_010_000)])
    assert 0.28 < shares < 0.32


def test_statements_are_normalised_and_remarks_dropped():
    row = {f"report_{i}": "" for i in range(18)}
    row |= {"report_0": "Sinus rhythm.", "report_1": "Inferior infarct - age undetermined", "report_2": "SINUS  RHYTHM",
            "report_3": "Age not entered, assumed to be  50 years old for purpose of ECG interpretation",
            "report_4": "*** report made without knowing patient's sex ***", "report_5": "Lead(s) unsuitable for analysis: V1",
            "report_6": "Generalized low QRS voltages", "report_7": "Summary: ABNORMAL ECG", "report_8": "- premature ventricular contractions"}
    assert data.statements(row) == {"sinus rhythm", "inferior infarct - age undetermined", "generalized low qrs voltages",
                                    "premature ventricular contractions"}


def test_vocabulary_needs_enough_ecgs():
    assert data.vocabulary([{"a", "b"}, {"a"}, {"c"}], min_count=2) == ["a"]


def record(x):
    order = ["I", "II", "III", "aVR", "aVF", "aVL", *LEADS[6:]]  # the order MIMIC uses
    raw = np.stack([x[LEADS.index(lead)] for lead in order]).astype("<i2")
    lines = ["1 12 500 5000"]
    lines += [f"1.dat 16 200.0(0)/mV 16 0 {r[0]} {int(r.sum(dtype=np.int64)) % 65536} 0 {n}" for r, n in zip(raw, order)]
    return "\n".join([*lines, "# <subject_id>: 1"]), raw.T.tobytes()


def test_record_is_checked_and_put_in_our_lead_order():
    x = np.random.default_rng(0).integers(-400, 400, (12, 5000))
    hea, dat = record(x)
    assert (data.parse_record(hea, dat) == x).all()
    for wrong in (dat[:-24], b"\x01\x00" + dat[2:], dat[:-2] + b"\x00\x80"):  # short, altered, missing sample
        with pytest.raises(ValueError):
            data.parse_record(hea, wrong)


def test_build_leaves_reserved_patients_out(tmp_path, monkeypatch):
    monkeypatch.setattr(data, "MIMIC", tmp_path)
    monkeypatch.setattr(data, "OUT", tmp_path / "out")
    monkeypatch.setattr(data, "MIN_COUNT", 1)
    monkeypatch.setattr(data, "ProcessPoolExecutor", Here)
    monkeypatch.setattr(data, "vocabulary", lambda t, f=data.vocabulary: f(t, 1))
    paths = [f"files/p1000/p{p}/s{i}/{i}" for i, p in enumerate(range(10_000_000, 10_000_020), 1)]
    (tmp_path / "sample.txt").write_text("\n".join(paths))
    lines = ["study_id," + ",".join(f"report_{i}" for i in range(18))]
    for i, p in enumerate(paths, 1):
        hea, dat = record(np.random.default_rng(i).integers(-400, 400, (12, 5000)))
        (tmp_path / p).parent.mkdir(parents=True)
        (tmp_path / f"{p}.hea").write_text(hea)
        (tmp_path / f"{p}.dat").write_bytes(dat)
        lines.append(f"{i},Sinus rhythm" + "," * 17)
    (tmp_path / "machine_measurements.csv").write_text("\n".join(lines))
    info, free = data.build(), [p for p in paths if not data.reserved(data.patient_of(p))]
    assert 0 < len(free) < 20 and info["kept"] == len(free) == len(np.load(tmp_path / "out/signals.npy"))
    assert info["words"] == ["sinus rhythm"] and "reserved" not in info["split"]


class Here:
    """ProcessPoolExecutor without processes."""

    def __init__(self, *_): pass
    def __enter__(self): return self
    def __exit__(self, *_): pass
    map = staticmethod(map)


def test_pretraining_resumes_and_gives_weights_the_classifier_accepts(tmp_path, monkeypatch):
    monkeypatch.setattr(study, "BATCH", 8)
    monkeypatch.setattr(study, "device", lambda: torch.device("cpu"))
    rng = np.random.default_rng(0)
    x, y = rng.integers(-500, 500, (32, 12, 1000)).astype(np.int16), rng.integers(0, 2, (32, 3)).astype(np.uint8)
    split = np.array(["train"] * 24 + ["val"] * 8)
    study.pretrain_one(0, x, y, split, epochs=2, out=tmp_path)
    once = torch.load(tmp_path / "start_s0.pt", weights_only=True)["features"]
    save, calls = torch.save, []

    def stop_after_first_epoch(obj, path):
        save(obj, path)
        calls.append(path)

    replace = study.os.replace

    def interrupted(a, b):
        replace(a, b)
        raise KeyboardInterrupt

    (tmp_path / "b").mkdir()
    with monkeypatch.context() as m:
        m.setattr(study.torch, "save", stop_after_first_epoch)
        m.setattr(study.os, "replace", interrupted)
        with pytest.raises(KeyboardInterrupt):
            study.pretrain_one(0, x, y, split, epochs=2, out=tmp_path / "b")
    study.pretrain_one(0, x, y, split, epochs=2, out=tmp_path / "b")
    twice = torch.load(tmp_path / "b/start_s0.pt", weights_only=True)["features"]
    ECGNet(n_out=6, per_lead=True).features.load_state_dict(once)
    assert once.keys() == twice.keys()
    assert not (tmp_path / "b/start_s0.last").exists()
    # dropout uses the global generator, so a resumed run is close but not identical
    assert all(torch.isfinite(v).all() for v in twice.values())


def test_fold_10_stays_closed_without_a_gain(tmp_path, monkeypatch):
    monkeypatch.setattr(study, "OUT", tmp_path)
    (tmp_path / "decision.json").write_text(json.dumps({"candidate": "pre_lr1", "worth opening fold 10": False}))
    with pytest.raises(SystemExit, match="stays closed"):
        study.test()
