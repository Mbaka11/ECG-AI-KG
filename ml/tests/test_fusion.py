"""ml/fusion on invented tables: no MIMIC data, no trained weights. Needs torch (digitiser environment)."""

import json
import re

import numpy as np
import pandas as pd
import pytest

torch = pytest.importorskip("torch")
wfdb = pytest.importorskip("wfdb")
from sklearn.metrics import roc_auc_score  # noqa: E402

from classify import data as cdata  # noqa: E402
from classify.model import ECGNet  # noqa: E402
from fusion import cohort, ecg, explore, joint, model, safe, select, study, synthetic, tables  # noqa: E402
from fusion.complaint import flag_table, flags  # noqa: E402


# --- privacy ------------------------------------------------------------------------------------
def test_refuses_any_folder_inside_a_git_tree(tmp_path, monkeypatch):
    (tmp_path / "repo" / ".git").mkdir(parents=True)
    (tmp_path / "tree").mkdir()
    (tmp_path / "tree" / ".git").write_text("gitdir: elsewhere")  # a worktree has a file, not a folder
    for bad in (tmp_path / "repo", tmp_path / "repo" / "data" / "mimic", tmp_path / "tree" / "x"):
        with pytest.raises(safe.FusionError):
            safe.outside_git(bad)
    good = tmp_path / "mimic"
    good.mkdir()
    monkeypatch.setenv("MIMIC_DIR", str(good))
    assert safe.out_dir() == (good / "fusion_out").resolve()
    monkeypatch.setenv("MIMIC_OUT", str(tmp_path / "repo" / "out"))
    with pytest.raises(safe.FusionError):
        safe.out_dir()
    assert not (tmp_path / "repo" / "out").exists()


def test_small_counts_are_hidden():
    assert [safe.count(n) for n in (0, 9, 10, 14, 15, 1234)] == ["<10", "<10", "~10", "~10", "~20", "~1230"]
    assert safe.rate(50, 100) == "0.50"
    assert safe.rate(4, 100) == "<0.10" and safe.rate(97, 100) == ">0.90" and safe.rate(5, 12) == "hidden"


def test_unexpected_errors_do_not_show_their_message(capsys):
    @safe.guarded
    def boom():
        raise ValueError("could not convert 'JOHN 52 chest pain'")

    with pytest.raises(SystemExit) as e:
        boom()
    assert "JOHN" not in str(e.value) and "ValueError" in str(e.value)
    assert "JOHN" not in "".join(capsys.readouterr())


# --- complaint ----------------------------------------------------------------------------------
@pytest.mark.parametrize("text, yes, no", [
    ("Chest pain", {"chest_pain"}, set()),
    ("CP, SOB", {"chest_pain", "dyspnoea"}, set()),
    ("SOB, denies CP", {"dyspnoea"}, {"chest_pain"}),
    ("no cp/sob, dizziness", {"weak_dizzy"}, {"chest_pain", "dyspnoea"}),
    ("denies CP, SOB", {"dyspnoea"}, {"chest_pain"}),  # the denial stops at the comma
    ("s/p Fall, -LOC", set(), {"syncope"}),
    ("chest pain - sob", {"chest_pain", "dyspnoea"}, set()),  # a dash used as a separator
    ("PRESYNCOPE", {"syncope"}, set()),
    ("Epigastric pain", {"pain_equivalent"}, set()),
    ("L Arm pain", {"pain_equivalent"}, set()),
    ("Abd pain", set(), set()),
    ("Knee injury", set(), set()),
])
def test_complaint_flags(text, yes, no):
    f = flags(text)
    assert {k for k, v in f.items() if v == 1} == yes and {k for k, v in f.items() if v == 0} == no


def test_silence_is_unknown_not_no():
    assert all(np.isnan(v) for t in (None, "", np.nan, "Rash") for v in flags(t).values())


def test_complaints_that_give_the_answer_away():
    t = flag_table(pd.Series(["NSTEMI", "ABNORMAL EKG", "Chest pain, Transfer", "elevated troponin", "Migraine", None]))
    assert t["gives_away"].tolist() == [True, True, False, True, False, False]


# --- cohort -------------------------------------------------------------------------------------
def test_outcome_codes():
    dx = pd.DataFrame([("I21.4", 10, 1), ("I21A1", 10, 2), ("41071", 9, 2), ("41072", 9, 1), ("I252", 10, 1), ("412", 9, 1),
                       ("I200", 10, 1), ("4111", 9, 1), ("I2510", 10, 1), ("41071", 10, 1), (None, 9, 1)],
                      columns=["icd_code", "icd_version", "seq_num"])
    g = cohort.code_groups(dx)
    where = lambda c: list(np.flatnonzero(g[c]))  # noqa: E731
    assert where("ami") == [0, 1, 2]  # not 410.x2, not an old infarction, not an ICD-9 code labelled ICD-10
    assert where("ami_first") == [0] and where("ami_not_type2") == [0, 2]
    assert where("acs") == [0, 1, 2, 6, 7] and where("old_mi") == [4, 5]


def test_unknown_outcome_is_not_a_negative():
    stays = pd.DataFrame({"stay_id": [1, 2, 3, 4], "hadm_id": pd.array([pd.NA, pd.NA, 9, pd.NA], "Int64"),
                          "disposition": ["HOME", "HOME", "ADMITTED", "ELOPED"]})
    ed = pd.DataFrame({"stay_id": [1, 3, 4], "seq_num": 1, "icd_code": "R079", "icd_version": 10})
    hosp = pd.DataFrame({"hadm_id": [8], "seq_num": 1, "icd_code": "I214", "icd_version": 10})
    y = cohort.outcomes(stays, ed, hosp)
    assert y["known"].tolist() == [True, False, False, False]  # no code; admission without codes; left
    assert not y["ami"].any()  # admission 8 belongs to somebody else


def test_only_the_first_ecg_near_arrival():
    t0 = pd.Timestamp("2150-01-01 12:00")
    stays = pd.DataFrame({"subject_id": [1, 1, 2], "stay_id": [10, 11, 20],
                          "intime": [t0, t0 + pd.Timedelta(minutes=100), t0], "outtime": [t0 + pd.Timedelta(minutes=95)] + [t0 + pd.Timedelta(hours=9)] * 2})
    minutes = {100: (1, 20), 101: (1, 40), 102: (1, 85), 200: (2, -31), 201: (2, 91), 300: (3, 5)}
    e = pd.DataFrame([{"subject_id": s, "study_id": k, "path": "x", "ecg_time": t0 + pd.Timedelta(minutes=m)}
                      for k, (s, m) in minutes.items()])
    got = cohort.first_ecg(stays, e).set_index("stay_id")["study_id"].to_dict()
    assert got == {10: 100, 11: 102}  # 102 fits both visits: nearest arrival; patient 2 has nothing in the window


def test_split_depends_on_the_patient_only():
    s = pd.Series(range(10_000_000, 10_020_000)).map(cohort.split_of)
    assert s.value_counts(normalize=True).round(2).to_dict() == {"train": 0.70, "val": 0.15, "test": 0.15}
    assert cohort.split_of(np.int64(10_000_001)) == cohort.split_of(10_000_001)


def test_tables_keep_codes_as_text_and_name_missing_columns(tmp_path):
    synthetic.write(tmp_path, visits=20, signals=False)
    f = tmp_path / "hosp" / "diagnoses_icd.csv.gz"
    pd.DataFrame({"hadm_id": [1], "seq_num": [1], "icd_code": ["0010"], "icd_version": [9]}).to_csv(f, index=False)
    assert tables.load(tmp_path, "hosp/diagnoses_icd")["icd_code"].tolist() == ["0010"]
    pd.DataFrame({"hadm_id": [1]}).to_csv(f, index=False)
    with pytest.raises(safe.FusionError, match="icd_code"):
        tables.load(tmp_path, "hosp/diagnoses_icd")


# --- ECG ----------------------------------------------------------------------------------------
def write_record(folder, x, names=synthetic.LEAD_ORDER, fs=500, units="mV"):
    wfdb.wrsamp("1", fs=fs, units=[units] * x.shape[1], sig_name=names, p_signal=x, fmt=["16"] * x.shape[1], write_dir=str(folder))
    return folder / "1"


def test_leads_are_matched_by_name_and_keep_their_voltage(tmp_path):
    t = np.arange(5000) / 500
    freq = {n: 1 + 0.2 * i for i, n in enumerate(synthetic.LEAD_ORDER)}
    x = np.stack([np.sin(2 * np.pi * f * t) for f in freq.values()], axis=1)
    x[1000:1200, 0] = np.nan  # 0.4 s hole in lead I
    x[:, 11] = 0  # V6 not connected
    mv, known = ecg.read_record(write_record(tmp_path, x))
    for i, lead in enumerate(cdata.LEADS[:-1]):
        want = np.sin(2 * np.pi * freq[lead] * np.arange(1000) / 100)
        assert np.abs(mv[i] - want)[known[i]][5:-5].max() < 0.05, lead
    assert not known[11].any() and not known[0, 201:239].any() and known[1:11].all()


def test_wrong_rate_or_unit_is_refused(tmp_path):
    x = np.random.default_rng(0).normal(size=(5000, 12))
    for kw in ({"fs": 250}, {"units": "uV"}):
        with pytest.raises(ecg.BadRecord):
            ecg.read_record(write_record(tmp_path, x, **kw))


def test_photo_format_shows_only_the_page():
    mv, known = torch.randn(2, 12, 1000), torch.ones(2, 12, 1000, dtype=torch.bool)
    assert torch.equal(ecg.to_format(mv, known, "photo")[1][0], cdata.photo_mask())
    assert ecg.to_format(mv, known, "full")[1].all()
    noisy, mask = ecg.to_format(mv, known, "photo_noisy")
    assert not (mask & ~cdata.photo_mask()).any() and torch.isfinite(noisy).all()


def test_ecg_path_cannot_leave_the_folder(tmp_path):
    assert ecg.ecg_path(tmp_path, "files/p1/1").is_relative_to(tmp_path.resolve())
    with pytest.raises(safe.FusionError):
        ecg.ecg_path(tmp_path, "../../secret")


# --- model --------------------------------------------------------------------------------------
def invented(n=9000, seed=0, clinical=1.5):
    """Study table without files. `clinical`: how much the complaint really matters."""
    rng = np.random.default_rng(seed)
    d = pd.DataFrame({"subject_id": np.sort(rng.integers(0, n * 2 // 3, n)), "study_id": range(n), "gives_away": False,
                      "age": rng.integers(18, 91, n), "sex": rng.choice(["male", "female"], n), "sbp": rng.normal(130, 20, n),
                      "dbp": rng.normal(75, 10, n), "pulse": rng.normal(85, 15, n), "spo2": rng.normal(97, 2, n), "resp": rng.normal(18, 3, n),
                      "temp": rng.normal(36.8, 0.5, n), "pain": rng.integers(0, 11, n)})
    for s in model.SYMPTOMS:
        d[s] = np.where(rng.random(n) < 0.3, 1.0, np.nan)
    sick = rng.normal(size=n)
    for c in cdata.CLASSES:
        d[f"p_{c}"] = 1 / (1 + np.exp(-(rng.normal(size=n) + (1.2 * sick if c == "MI" else 0) - 1)))
    z = -3 + 1.2 * sick + clinical * (d["chest_pain"] == 1)
    d["ami"] = rng.random(n) < 1 / (1 + np.exp(-z))
    d["ami_first"] = d["ami_not_type2"] = d["acs"] = d["ami"]
    d["old_mi"] = False
    d["split"] = d["subject_id"].map(cohort.split_of)
    return d


THR = dict.fromkeys(cdata.CLASSES, 0.6)


def test_unknown_answers_are_flagged_and_neutral():
    d = invented(50).assign(sbp=np.nan, sex=np.nan)
    x = model.features(d, ["ecg", *model.CANDIDATES])
    assert (x["sbp"] == 0).all() and (x["bp_unknown"] == 1).all() and (x["female"] == 0).all()
    assert not x.isna().any().any()
    assert (x["chest_pain_no"] == 0).all()  # silence in the complaint is not a "no"
    assert not [c for c in model.features(d, ["ecg"]) if not c.startswith("ecg_")]
    hidden = model.hide_some(invented(4000))
    assert 0.27 < hidden["sbp"].isna().mean() < 0.33 and (hidden["sbp"].isna() == hidden["dbp"].isna()).all()


def test_fusion_never_removes_an_ecg_alert_and_respects_the_budget():
    rng = np.random.default_rng(0)
    flag, s = rng.random(2000) < 0.2, rng.random(2000).round(2)  # with ties
    for extra in (0.0, 0.05, 1.0):
        a = model.raise_only(flag, s, model.threshold_for(flag, s, extra))
        assert (a | ~flag).all() and a.mean() - flag.mean() <= extra + 1e-9


def test_auroc_and_weights_match_sklearn():
    rng = np.random.default_rng(0)
    y, p, who = rng.integers(0, 2, 500), rng.random(500).round(1), rng.integers(0, 200, 500)
    for w in study.bootstrap_weights(who, 3):
        assert study.auroc(y, p, w) == pytest.approx(roc_auc_score(y, p, sample_weight=w))
        assert all(len(set(w[who == k])) == 1 for k in set(who))  # a patient is drawn as a whole


def test_study_finds_a_real_gain_and_rejects_a_missing_one():
    for clinical, word in ((2.5, "RESULT: positive|RESULT: gain seen"), (0.0, "RESULT: negative")):
        d = invented(12000, clinical=clinical)
        fitted = study.do_fit(d, THR, model.SHORT_LIST)
        text = "\n".join(study.do_test(d, fitted, n_boot=100))
        assert re.search(word, text), text


def test_too_few_events_gives_no_conclusion():
    res = {"gain over ecg": {"value": 0.5, "ci": [0.4, 0.6]}}
    assert study.verdict(res, {}, 99)[0].startswith("NO CONCLUSION")


# --- cleaning, exploration, selection -----------------------------------------------------------
def test_vital_signs_units_and_impossible_values():
    t = pd.DataFrame({"temperature": [98.6, 37.0, 60.0, np.nan], "heartrate": [80, 0, 999, np.nan], "resprate": [18, 18, 18, 180],
                      "o2sat": [97, 0.97, 101, 88], "sbp": [120, 80, 1200, 130], "dbp": [80, 120, 70, np.nan], "pain": [0, 10, 13, np.nan]})
    c = cohort.clean_vitals(t)
    assert c["temp"].round(1).tolist()[:2] == [37.0, 37.0] and c["temp"][2:].isna().all()
    assert c["pulse"].notna().tolist() == [True, False, False, False] and c["odd_pulse"].tolist() == [False, True, True, False]
    assert c["spo2"].notna().tolist() == [True, False, False, True]
    assert c["sbp"].notna().tolist() == [True, False, False, True]  # row 1: diastolic above systolic
    assert c["dbp"].notna().tolist() == [True, False, True, False] and c["pain"].notna().tolist() == [True, True, False, False]


def test_exploration_prints_no_extreme_value():
    d = invented(3000).assign(ecg_delay_min=20.0, **{f"odd_{v}": False for v in cohort.VITALS})
    d.loc[0, ["age", "sbp"]] = [90, 287]
    assert "287" not in "\n".join(explore.report(d)) and explore.quantiles(d["sbp"][:100]) == "too few values"


def test_selection_keeps_what_matters_and_the_form_short():
    d = invented(5000, clinical=2.5)
    freq = select.stability(d, select.penalty(d), 10)
    useless = [f for f in model.CANDIDATES if f != "chest_pain" and freq[f] >= select.STABLE]
    assert freq["chest_pain"] == 1.0 and len(useless) <= 2  # chance finds a few: hence the check on unseen patients
    everything = select.within_budget(dict.fromkeys(model.CANDIDATES, 1.0))
    assert sum(model.SECONDS[f] for f in everything) <= select.BUDGET
    assert sum(model.SECONDS[f] for f in model.SHORT_LIST) <= select.BUDGET
    assert select.within_budget({"age": 0.79, "sex": 0.8}) == ["sex"]
    assert {select.field_of(c) for c in model.features(d, ["ecg", *model.CANDIDATES])} == {"", *model.CANDIDATES}


def test_selection_is_judged_on_unseen_patients():
    d = invented(3000, clinical=2.5)
    for a, b in select.folds(d):
        assert not set(d["subject_id"].iloc[a]) & set(d["subject_id"].iloc[b])
    r = select.run(d, n=8)
    assert r["fields"] == (r["selected"] if r["use"] == "selected" else model.SHORT_LIST)
    with pytest.raises(safe.FusionError):
        select.run(d.assign(ami=False))


# --- joint network (comparison arm) -------------------------------------------------------------
def test_joint_network_starts_as_the_present_one_and_patients_cannot_change_the_patterns():
    torch.manual_seed(0)
    old = ECGNet(per_lead=True).eval()
    d = invented(8).assign(sbp=np.nan)  # unknown answers are allowed
    x, who = cdata.prepare(torch.randn(8, 12, 1000), cdata.photo_mask().expand(8, -1, -1)), joint.patient_inputs(d, model.CANDIDATES)
    want = old(x).detach()
    net = joint.JointNet(old, who.shape[1]).eval()
    patterns, outcome = net(x, who)
    other_patterns, other_outcome = net(x, who.flip(0))
    assert patterns.shape == (8, 6) and outcome.shape == (8,) and torch.isfinite(outcome).all()
    assert torch.equal(patterns, want) and torch.equal(other_patterns, want)
    assert not torch.allclose(outcome, other_outcome)
    with pytest.raises(ValueError):
        joint.JointNet(ECGNet(demo=True), who.shape[1])


def test_joint_network_learns_from_two_sources():
    """Half the rows know only the patterns (PTB-XL), half only the outcome (MIMIC). Invented data, a few steps."""
    torch.manual_seed(0)
    d = invented(64)
    x, who = cdata.prepare(torch.randn(64, 12, 1000), cdata.photo_mask().expand(64, -1, -1)), joint.patient_inputs(d, model.CANDIDATES)
    y_patterns, y_outcome = torch.randint(0, 2, (64, 6)).float(), torch.tensor(d["chest_pain"].eq(1).to_numpy()).float()
    y_patterns[32:], y_outcome[:32] = torch.nan, torch.nan
    net = joint.JointNet(ECGNet(widths=(8, 8), blocks=1), who.shape[1], drop=0.0)
    opt, losses = torch.optim.AdamW(net.parameters(), lr=1e-2), []
    for _ in range(30):
        loss = joint.joint_loss(*net(x, who), y_patterns, y_outcome)
        opt.zero_grad()
        loss.backward()
        opt.step()
        losses.append(loss.item())
    assert np.isfinite(losses).all() and losses[-1] < 0.7 * losses[0]
    assert all(p.grad.abs().sum() > 0 for p in (net.patient[0].weight, net.ecg.head[-1].weight, net.outcome[-1].weight))
    assert joint.known_bce(torch.zeros(3), torch.full((3,), torch.nan)) == 0


# --- everything together ------------------------------------------------------------------------
def test_commands_end_to_end(tmp_path, monkeypatch, capsys):
    """Four commands on invented files with an untrained network. Nothing printed may identify a visit."""
    root, weights = tmp_path / "mimic", tmp_path / "weights"
    synthetic.write(root, visits=600, signals=False)
    df, _ = cohort.build(tables.load_all(root))
    rng = np.random.default_rng(0)
    for p in df["path"].iloc[:30]:  # a few real files are enough here; the others are counted as missing
        folder = (root / "ecg" / p).parent
        folder.mkdir(parents=True)
        wfdb.wrsamp(folder.name[1:], fs=500, units=["mV"] * 12, sig_name=synthetic.LEAD_ORDER,
                    p_signal=synthetic.fake_ecg(rng, 0.0), fmt=["16"] * 12, write_dir=str(folder))
    (weights / "toy").mkdir(parents=True)
    torch.save({"model": ECGNet().state_dict()}, weights / "toy" / "best.pt")
    (weights / "decision.json").write_text(json.dumps({"models": ["toy"], "thresholds": {"photo": {"f1": THR}}}))
    monkeypatch.setenv("MIMIC_DIR", str(root))
    monkeypatch.delenv("MIMIC_OUT", raising=False)
    monkeypatch.setenv("ECG_CLASSIFIER_DIR", str(weights))
    out = root / "fusion_out"

    cohort.main()
    saved = pd.read_csv(out / "cohort.csv")
    monkeypatch.setattr("sys.argv", ["explore", "--complaints"])
    explore.main()
    assert set(pd.read_csv(out / "PRIVATE_complaints.csv").columns) == {"chiefcomplaint", "gives_away", *model.SYMPTOMS}
    assert not {"chiefcomplaint", "hadm_id", "intime", "icd_code"} & set(saved.columns)
    wanted = (out / "ecg_files.txt").read_text()
    assert wanted.count("url = ") == wanted.count("output = ") == 2 * (len(saved) - 30)  # not those already on disk
    monkeypatch.setattr("sys.argv", ["ecg"])
    ecg.main()
    assert len(pd.read_csv(out / "ecg_photo.csv")) == 30
    ecg.main()  # resumable: nothing is scored twice
    assert len(pd.read_csv(out / "ecg_photo.csv")) == 30

    fake = pd.DataFrame(rng.random((len(saved), 6)), columns=[f"p_{c}" for c in cdata.CLASSES])
    fake.insert(0, "study_id", saved["study_id"])
    fake.to_csv(out / "ecg_photo.csv", index=False)
    monkeypatch.setattr(study, "MIN_CELL", 1)  # 600 visits only
    monkeypatch.setattr("sys.argv", ["study", "fit"])
    (out / "ecg_photo.done").unlink()
    with pytest.raises(SystemExit, match="until it finishes"):  # an interrupted ECG step
        study.main()
    (out / "ecg_photo.done").write_text("")
    with pytest.raises(SystemExit, match="fusion.select"):
        study.main()
    (out / "fields_photo.json").write_text(json.dumps({"fields": model.SHORT_LIST}))
    for step in ("fit", "test"):
        monkeypatch.setattr("sys.argv", ["study", step])
        study.main()
    with pytest.raises(SystemExit, match="already used"):
        study.main()
    text = capsys.readouterr().out
    assert "NO CONCLUSION" in text
    ids = set(saved["study_id"]) | set(saved["stay_id"]) | set(saved["subject_id"])
    assert not any(str(i) in text for i in ids)
