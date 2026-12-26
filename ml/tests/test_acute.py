import numpy as np
import pandas as pd
import pytest

torch = pytest.importorskip("torch")

from acute import study  # noqa: E402
from acute.data import parse_record, split_of  # noqa: E402
from classify.data import LEADS  # noqa: E402


def record(order=LEADS):
    x = np.random.default_rng(0).integers(-900, 900, (5000, 12)).astype("<i2")
    lines = ["00001 12 500 5000"] + [f"00001.dat 16 1000.0(0)/mV 16 0 {x[:, i].max()} {x[:, i].min()} 0 {n}"
                                     for i, n in enumerate(order)]
    return x, "\n".join(lines)


def test_leads_are_matched_by_name():
    order = LEADS[::-1]
    x, hea = record(order)
    got = parse_record(hea, x.tobytes())
    assert (got[LEADS.index("V1")] == x[:, order.index("V1")]).all()


def test_damaged_record_is_refused():
    x, hea = record()
    with pytest.raises(ValueError):
        parse_record(hea, x.tobytes()[:-2])
    x[np.argmax(x[:, 0]), 0] = 5000
    with pytest.raises(ValueError):
        parse_record(hea, x.tobytes())


def test_split_is_stable_and_about_70_15_15():
    s = pd.Series([split_of(f"P{i:05d}") for i in range(20000)]).value_counts(normalize=True)
    assert abs(s["train"] - 0.70) < 0.02 and abs(s["val"] - 0.15) < 0.02
    assert split_of("P00001") == split_of("P00001")


def test_threshold_keeps_the_specificity():
    rng = np.random.default_rng(1)
    y, p = np.r_[np.zeros(1000), np.ones(100)], np.r_[rng.random(1000), rng.random(100) + 0.3]
    assert (p[y == 0] <= study.threshold(y, p)).mean() >= 0.90


def test_nothing_is_reopened(tmp_path, monkeypatch):
    monkeypatch.setattr(study, "OUT", tmp_path)
    (tmp_path / "test_done.json").write_text("{}")
    for step in (study.test, study.choose):
        with pytest.raises(SystemExit):
            step()


def test_training_never_uses_test_patients(tmp_path, monkeypatch):
    monkeypatch.setattr(study, "OUT", tmp_path)
    monkeypatch.setattr(study, "BATCH", 8)
    monkeypatch.setattr(study, "device", lambda: torch.device("cpu"))
    monkeypatch.setattr(study, "new_network", lambda k, s: study.ECGNet(n_out=1, per_lead=True, widths=(8, 8), blocks=1))
    df = pd.DataFrame({"AMI": [0, 1] * 20, "split": ["train"] * 24 + ["val"] * 8 + ["test"] * 8})
    x = torch.randint(-500, 500, (40, 12, 1000), dtype=torch.int16)
    seen = []
    real = study.predict
    monkeypatch.setattr(study, "predict", lambda m, a, b: seen.append(len(a)) or real(m, a, b))

    class Guard:
        def __getitem__(self, rows):
            assert max(rows) < 32, "a test row was read"
            return x[rows]

    assert 0 <= study.train_one("scratch", 0, Guard(), df, epochs=2) <= 1
    assert seen == [8, 8]
