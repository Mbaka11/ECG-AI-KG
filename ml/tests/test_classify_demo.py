"""Age/sex input and the network options of ml/classify. Needs torch, no data."""

import json

import numpy as np
import pandas as pd
import pytest

torch = pytest.importorskip("torch")
from classify import compare, data, evaluate, predict, train  # noqa: E402
from classify.model import ECGNet  # noqa: E402
from classify.study import CHANGES, DEMO, merge  # noqa: E402


def test_encoding_of_age_sex_and_missing_values():
    assert data.encode_demo() == data.DEMO_UNKNOWN
    assert data.encode_demo(300, "male") == data.encode_demo(90, "male")  # PTB-XL code for "above 89"
    assert data.encode_demo(60, None) == (0.0, 1.0, 0.0, 0.0)  # age 60 scales to 0 but is known
    assert data.encode_demo(None, "female")[1:] == (0.0, 1.0, 1.0)
    assert data.encode_demo(band="65+") == data.encode_demo(data.AGE_BANDS["65+"])
    assert data.encode_demo(20, band="65+") == data.encode_demo(20)  # the exact age wins
    for bad in (-1, float("nan")):
        with pytest.raises(ValueError):
            data.encode_demo(bad)


def test_demo_table_uses_the_ptbxl_sex_code():
    df = pd.DataFrame({"age": [300.0, 39.0, np.nan], "sex": [0, 1, 1]})
    want = lambda *rows: np.array(rows, np.float32)  # noqa: E731
    enc = data.encode_demo
    assert np.array_equal(data.demo_table(df), want(enc(90, "male"), enc(39, "female"), enc(None, "female")))
    assert np.array_equal(data.demo_table(df, "band"),
                          want(enc(band="65+", sex="male"), enc(band="<40", sex="female"), enc(None, "female")))
    assert not data.demo_table(df, "unknown").any()
    assert not data.demo_table(df, "age")[:, 2:].any() and not data.demo_table(df, "sex")[:, :2].any()


def test_random_hiding_clears_value_and_flag_together():
    exact = torch.tensor([data.encode_demo(20, "male")]).repeat(4000, 1)
    d = data.augment_demo(exact, torch.tensor([data.encode_demo(band="<40", sex="male")]).repeat(4000, 1))
    age_off, sex_off = d[:, 1] == 0, d[:, 3] == 0
    assert (d[age_off, 0] == 0).all() and (d[sex_off, 2] == 0).all()
    assert 0.24 < (age_off & sex_off).float().mean() < 0.30
    assert 0.32 < age_off.float().mean() < 0.41
    assert len(d[~age_off, 0].unique()) == 2  # exact age or band


@pytest.mark.parametrize("change", [*CHANGES, "all"])
def test_every_variant_gives_six_outputs(change):
    opt = merge(*CHANGES.values(), DEMO) if change == "all" else CHANGES[change]
    x = torch.randn(2, 24, 1000)
    assert ECGNet(**opt.get("net", {})).eval()(x).shape == (2, 6)


def test_lead_stem_keeps_leads_apart():
    stem = ECGNet(per_lead=True).eval().features[0].body[:2]
    order = lambda x: x.unflatten(1, (2, 12)).transpose(1, 2).flatten(1, 2)  # noqa: E731
    x = torch.randn(1, 24, 1000)
    y = x.clone()
    y[:, 3] += 1  # signal of aVR
    y[:, 15] += 1  # mask of aVR
    changed = (stem(order(x)) != stem(order(y))).any(-1)[0].view(12, 8).any(1)
    assert changed.nonzero().flatten().tolist() == [3]


def test_missing_demographics_equal_the_unknown_code_and_signal_only_models_ignore_them():
    mv, mask, d = torch.randn(3, 12, 1000), data.photo_mask(), np.array([data.encode_demo(70, "male")] * 3)
    torch.manual_seed(0)
    m = ECGNet(demo=True)
    assert np.array_equal(train.predict(m, mv, mask), train.predict(m, mv, mask, demo=0 * d))
    assert not np.array_equal(train.predict(m, mv, mask), train.predict(m, mv, mask, demo=d))
    plain = ECGNet()
    assert np.array_equal(train.predict(plain, mv, mask), train.predict(plain, mv, mask, demo=d))


def test_class_weight_of_one_changes_nothing():
    z, y = torch.randn(8, 6), torch.randint(0, 2, (8, 6)).float()
    y[0, :5] = torch.nan
    assert torch.allclose(train.masked_bce(z, y), train.masked_bce(z, y, torch.ones(6)))


def test_server_interface_old_checkpoint_and_optional_arguments(tmp_path):
    """The server calls load_model(name, folder) and predict(model, mv, mask); old files have no `net`."""
    thr = {"photo": {"f1": dict.fromkeys(data.CLASSES, 0.5)}}
    for name, net in (("old", None), ("new", {"demo": True, "n_aux": 4})):
        (tmp_path / name).mkdir()
        saved = {"model": ECGNet(**(net or {})).state_dict(), "epoch": 0, "cfg": {}}
        torch.save(saved | ({"net": net} if net else {}), tmp_path / name / "best.pt")
        model = train.load_model(name, tmp_path)
        assert train.predict(model, torch.zeros(1, 12, 1000), torch.ones(1, 12, 1000, dtype=torch.bool)).shape == (1, 6)
        (tmp_path / "decision.json").write_text(json.dumps({"models": [name], "thresholds": thr}))
        sig = {lead: np.zeros(5000 if lead == "II" else 1250) for lead in data.LEADS}
        a = predict.predict_page(sig, out=tmp_path)
        b = predict.predict_page(sig, age_band="65+", sex="female", out=tmp_path)
        assert a["leads_read"] == 12 and (name == "new" or a == b)
    assert evaluate.usable_leads(np.ones((12, 1000), bool)).all()


def test_threshold_rules_and_trade_off():
    rng = np.random.default_rng(0)
    y = np.zeros((400, 6))
    y[:200, 0] = 1  # NORM
    y[200:300, 1] = 1  # MI
    p = rng.random((400, 6)).astype(np.float32)
    p[:, 1] = np.clip(p[:, 1] + 0.4 * y[:, 1], 0, 1)
    y[300:, 2:] = 1
    spec = compare.thresholds(y, p, "spec90")
    assert 0.90 <= (p[y[:, 1] == 0, 1] < spec["MI"]).mean() <= 0.91
    sens = compare.thresholds(y, p, "sens95")
    assert 0.95 <= (p[y[:, 1] == 1, 1] >= sens["MI"]).mean() <= 0.96
    strict, loose = (compare.trade_off(y, p, t) for t in (spec, sens))
    assert strict["MI specificity"] > loose["MI specificity"] and strict["MI sensitivity"] < loose["MI sensitivity"]
    assert strict["NORM records with an abnormal flag"] < loose["NORM records with an abnormal flag"]


def test_subgroups_cover_everyone_once_and_differences_are_paired():
    df = pd.DataFrame({"age": [39, 40, 64, 65, 300, 45] * 20, "sex": [0, 1, 0, 1, 1, 1] * 20})
    g = compare.groups_of(df)
    cells = [f"{w} {a}" for w in ("men", "women") for a in ("under 40", "40-64", "65+")]
    assert (sum(g[c].astype(int) for c in cells) == 1).all()
    assert g["women under 50"].sum() == 40 and g["women 65+"].sum() == 40
    y = np.zeros((120, 6))
    y[::2, 1] = 1
    p = np.random.default_rng(0).random((120, 6))
    t = compare.subgroup_table(df, y, np.arange(120), {"a": (p, 0.5), "b": (p, 0.5)}, n=20)
    assert t.loc["all", "sens b - a"] == "+0.000 [+0.000, +0.000]" and t.loc["all", "MI records"] == 60


def test_fast_auroc_equals_sklearn_with_ties_and_unknown_labels():
    from sklearn.metrics import roc_auc_score
    rng = np.random.default_rng(1)
    y, p = rng.integers(0, 2, (300, 6)).astype(float), rng.random((300, 6)).round(1).astype(np.float32)
    y[:20, 1] = np.nan
    assert compare.mi_auc(y, p) == pytest.approx(roc_auc_score(y[20:, 1], p[20:, 1]))
