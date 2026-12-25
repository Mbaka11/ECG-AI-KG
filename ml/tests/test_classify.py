"""Split, leakage and photo-format tests for ml/classify. Needs torch (digitiser environment)."""

import numpy as np
import pandas as pd
import pytest

torch = pytest.importorskip("torch")
from classify import data  # noqa: E402
from classify.predict import NO_FINDING, describe  # noqa: E402

needs_ptbxl = pytest.mark.skipif(not (data.PTBXL / "scp_statements.csv").exists(), reason="PTB-XL not downloaded")


def toy_table():
    return pd.DataFrame({"patient_id": [1, 1, 2, 3, 4, 4], "strat_fold": [1, 1, 5, 9, 10, 10]},
                        index=[10, 11, 12, 13, 14, 15])


def test_photo_patients_leave_train_and_val_with_all_their_records():
    df = toy_table()
    df["split"] = data.make_split(df, photo_ids=(10, 13))
    assert df["split"].tolist() == ["excluded", "excluded", "train", "excluded", "test", "test"]
    data.check_no_leakage(df, photo_ids=(10, 13))


def test_leakage_check_fires():
    df = toy_table()
    df["split"] = ["train", "val", "train", "val", "test", "test"]  # patient 1 on both sides
    with pytest.raises(AssertionError):
        data.check_no_leakage(df, photo_ids=(14,))
    df["split"] = ["train", "train", "train", "val", "test", "test"]  # photo patient 1 in train
    with pytest.raises(AssertionError):
        data.check_no_leakage(df, photo_ids=(10,))


@needs_ptbxl
def test_real_split_has_no_patient_overlap():
    df = data.load_table()  # also runs check_no_leakage
    patients = [set(df.loc[df["split"] == s, "patient_id"]) for s in ("train", "val", "test")]
    assert not (patients[0] & patients[1] or patients[0] & patients[2] or patients[1] & patients[2])
    photo = set(df.loc[list(data.PHOTO_TEST_IDS), "patient_id"])
    assert not photo & (patients[0] | patients[1])
    assert set(df.loc[df["split"] == "test", "strat_fold"]) == {10}


def test_photo_ids_match_the_print_pack():
    pack = data.ROOT / "data" / "photo_pack" / "pack.csv"
    if not pack.exists():
        pytest.skip("print pack not on this machine")
    ids = {int(r[:5]) for r in pd.read_csv(pack)["base_record"]}
    assert ids == set(data.PHOTO_TEST_IDS)


def test_labels():
    statements = pd.DataFrame({"diagnostic": [1, 1, np.nan], "diagnostic_class": ["MI", "NORM", np.nan]},
                              index=["IMI", "NORM", "AFIB"])
    y = data.make_labels(pd.Series([{"IMI": 0.0}, {"AFIB": 0.0}, {"NORM": 100.0}]), statements)
    assert y.loc[0, "MI"] == 1 and y.loc[0, "NORM"] == 0  # likelihood 0 = not stated, still counted
    assert y.loc[1, ["NORM", "MI", "CD"]].isna().all() and y.loc[1, "AFIB"] == 1  # no diagnostic statement


def test_photo_mask_layout():
    m = data.photo_mask()
    seconds = {lead: (m[i].nonzero()[0].item() / 100, m[i].sum().item() / 100) for i, lead in enumerate(data.LEADS)}
    assert seconds["I"] == (0, 2.5) and seconds["III"] == (0, 2.5) and seconds["aVL"] == (2.5, 2.5)
    assert seconds["V2"] == (5, 2.5) and seconds["V6"] == (7.5, 2.5) and seconds["II"] == (0, 10)


def test_prepare_ignores_offset_keeps_amplitude_hides_masked_samples():
    mv, m = 0.5 * torch.randn(2, 12, 1000), data.photo_mask().expand(2, -1, -1)
    base = data.prepare(mv, m)
    assert torch.allclose(data.prepare(mv + 3 * torch.rand(2, 12, 1), m), base, atol=1e-4)
    assert base[:, :12].abs().max() < data.CLIP_MV / data.SCALE_MV
    assert torch.allclose(data.prepare(1.5 * mv, m)[:, :12], 1.5 * base[:, :12], atol=1e-4)
    leaked = torch.where(m, mv, torch.full_like(mv, 99.0))
    assert torch.equal(data.prepare(leaked, m), base)


def test_digitised_page_equals_true_signal_in_photo_format():
    t = np.arange(5000) / 500
    truth = np.stack([np.sin(2 * np.pi * (1 + 0.1 * i) * t) for i in range(12)])
    sig = {}
    for i, lead in enumerate(data.LEADS):
        a = 0 if lead == "II" else data.COLUMN_OF[lead] * 1250
        sig[lead] = truth[i, a : a + (5000 if lead == "II" else 1250)] + 0.2  # any offset
    del sig["V5"]
    sig["I"][100:400] = np.nan  # 0.6 s hole
    # stray-pixel artefact: 7.5 s of page stretched over 5000 samples, only the first 2.5 s known
    grid = np.arange(5000) * 0.75
    sig["aVR"] = np.where(grid < 1249, np.interp(grid, np.arange(1250), sig["aVR"]), np.nan)
    mv, mask = data.digitised_to_input(sig)
    want = data.photo_mask().numpy()
    want[data.LEADS.index("V5")] = False
    want[0, 20:80] = False
    assert (mask != want).sum() <= 4  # borders of the hole
    assert np.abs(mv - 0.2 - truth[:, ::5])[mask & want].max() < 0.12  # resampling edges


def test_augment_shapes_and_layout():
    x, m = data.augment(torch.randn(8, 12, 1000), torch.tensor([True, False] * 4))
    assert x.shape == m.shape == (8, 12, 1000) and torch.isfinite(x).all()
    assert not (m[::2] & ~data.photo_mask()).any()


def test_wording_is_cautious():
    p = dict(NORM=0.99, MI=0.9, STTC=0.1, CD=0.1, HYP=0.1, AFIB=0.1)
    thr = dict.fromkeys(p, 0.5)
    assert "suggestive" in describe(p, thr, 12)["findings"][0]
    assert not any("infarction" in f for f in describe(p, thr, 9)["findings"])  # leads missing
    assert describe({**p, "MI": 0.0}, thr, 12)["findings"] == [NO_FINDING]
    assert "normal" not in NO_FINDING.lower()
