"""Photo quality check on small synthetic pages and signals (no photos, no patient data)."""
import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")
from quality import check_photo, check_signal  # noqa: E402
from quality import thresholds as T  # noqa: E402
from quality.result import REASONS  # noqa: E402

FS = 500
CORNERS = np.float32([[400, 250], [2650, 330], [2700, 2020], [330, 1950]])  # sheet in the photo


# --- photo -----------------------------------------------------------------------------------------

def ecg_page():
    """Sheet of 2400 x 1900 px with a 2200 x 1700 grid (5 mm = 40 px) and four traces."""
    page = np.full((1700, 2200, 3), 250, np.uint8)
    page[::8], page[:, ::8] = (225, 225, 250), (225, 225, 250)
    for k in range(3):
        page[k::40], page[:, k::40] = (110, 110, 225), (110, 110, 225)
    t = np.arange(100, 2100)
    for y0 in (650, 930, 1210, 1490):
        y = y0 - 130 * np.exp(-0.5 * (((t % 165) - 80) / 4.0) ** 2) - 20 * np.exp(-0.5 * (((t % 165) - 125) / 11.0) ** 2)
        cv2.polylines(page, [np.stack([t, y], 1).round().astype(np.int32)], False, (20, 20, 20), 4)
    return cv2.copyMakeBorder(page, 100, 100, 100, 100, cv2.BORDER_CONSTANT, value=(250,) * 3)


def shoot(sheet, corners=CORNERS, size=(3000, 2250), light=0.85):
    h, w = sheet.shape[:2]
    m = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), corners)
    im = cv2.warpPerspective(sheet, m, size, flags=cv2.INTER_AREA, borderValue=(25, 25, 25))
    return (im * light).astype(np.uint8)


def folded(sheet, amount=0.015):
    """Lines bend at the two folds of a sheet folded in four."""
    h, w = sheet.shape[:2]
    x, y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    dy = 2 * amount * w * (1 - np.abs(x / w - 0.5) * 2)
    return cv2.remap(sheet, x, y + dy, cv2.INTER_LINEAR, borderValue=(250,) * 3)


@pytest.fixture(scope="module")
def sheet():
    return ecg_page()


@pytest.fixture(scope="module")
def photo(sheet):
    return shoot(sheet)


def test_a_clear_photo_is_good(photo):
    q = check_photo(photo)
    assert q.verdict == "good" and q.reasons == [], q
    assert all(isinstance(v, float) for v in q.metrics.values())


def test_a_portrait_photo_of_the_page_is_good(photo):
    assert check_photo(cv2.rotate(photo, cv2.ROTATE_90_CLOCKWISE)).verdict == "good"


def glare(im):
    y, x = np.mgrid[:im.shape[0], :im.shape[1]]
    spot = 500 * np.exp(-(((x - 1500) / 300.0) ** 2 + ((y - 1200) / 220.0) ** 2) ** 2)
    return np.clip(im + spot[..., None], 0, 255).astype(np.uint8)


@pytest.mark.parametrize("reason, damage", [
    ("blurry", lambda im: cv2.GaussianBlur(im, (0, 0), 6)),
    ("too_dark", lambda im: (im * 0.1).astype(np.uint8)),
    ("glare", glare),
    ("cut_off", lambda im: im[:, :2300].copy()),
    ("too_small", lambda im: cv2.resize(im, None, fx=0.2, fy=0.2, interpolation=cv2.INTER_AREA)),
])
def test_each_defect_asks_for_a_new_photo(photo, reason, damage):
    q = check_photo(damage(photo))
    assert q.verdict == "retake" and reason in q.reasons, q


def test_a_folded_page_asks_for_a_new_photo(sheet):
    q = check_photo(shoot(folded(sheet)))
    assert q.verdict == "retake" and "folded" in q.reasons, q


@pytest.mark.parametrize("im", [
    np.full((900, 1200, 3), 200, np.uint8),
    np.full((40, 30, 3), 200, np.uint8),
    cv2.copyMakeBorder(np.full((900, 1200, 3), 230, np.uint8), 300, 300, 300, 300, cv2.BORDER_CONSTANT),
    np.random.default_rng(0).integers(0, 255, (900, 1200, 3)).astype(np.uint8),
], ids=["blank", "tiny", "white sheet", "noise"])
def test_no_ecg_page_is_never_good(im):
    q = check_photo(im)
    assert q.verdict != "good" and q.reasons[0] == "no_page", q


def test_a_black_picture_is_too_dark():
    assert check_photo(np.zeros((900, 1200, 3), np.uint8)).reasons == ["too_dark"]


def test_wrong_input_type_is_an_error():
    with pytest.raises(ValueError):
        check_photo(np.zeros((900, 1200), np.uint8))


# --- signal ----------------------------------------------------------------------------------------

def beat_train(amps, fs=FS, seconds=10, rr=0.83):
    """P, Q, R, S, T as Gaussians, amplitudes in mV."""
    t = np.arange(int(seconds * fs)) / fs
    x = np.zeros_like(t)
    for r in np.arange(0.4, seconds + 1, rr):
        for a, d, s in zip(amps, (-0.16, -0.03, 0.0, 0.03, 0.25), (0.022, 0.009, 0.011, 0.009, 0.045)):
            x += a * np.exp(-0.5 * ((t - r - d) / s) ** 2)
    return x


def twelve_leads(fs=FS):
    """What the digitiser returns for a clean 3x4 page: 2.5 s per lead, 10 s for lead II."""
    i = beat_train((0.08, -0.05, 0.9, -0.05, 0.2), fs)
    ii = beat_train((0.12, -0.10, 0.8, -0.40, 0.3), fs)
    full = {"I": i, "II": ii, "III": ii - i, "aVR": -(i + ii) / 2, "aVL": i - ii / 2, "aVF": ii - i / 2}
    for k in range(6):
        full[f"V{k + 1}"] = beat_train((0.05, 0, 0.2 + 0.25 * k, -1.2 + 0.2 * k, 0.3), fs)
    n = int(2.5 * fs)
    rng = np.random.default_rng(0)
    out = {k: v[c * n:(c + 1) * n] for c, ks in enumerate((("I", "III"), ("aVR", "aVL", "aVF"), ("V1", "V2", "V3"),
                                                            ("V4", "V5", "V6"))) for k in ks for v in [full[k]]}
    out["II"] = ii
    return {k: (v + rng.normal(0, 0.01, len(v))).astype(np.float32) for k, v in out.items()}


@pytest.mark.parametrize("fs", [250, 500])
def test_consistent_leads_are_good(fs):
    q = check_signal(twelve_leads(fs), fs)
    assert q.verdict == "good" and q.metrics["leads_usable"] == 12, q


def test_small_gaps_and_padding_are_tolerated():
    s = twelve_leads()
    s["V2"][300:330] = np.nan
    s["V3"] = np.concatenate([s["V3"], np.full(3750, np.nan, np.float32)])
    s["V4"] = np.concatenate([s["V4"], np.zeros(3750, np.float32)])
    assert check_signal(s, FS).verdict == "good"


def test_one_unusable_lead_is_flagged_but_does_not_refuse_the_page():
    s = twelve_leads()
    s["aVR"][:600] = np.nan
    q = check_signal(s, FS)
    assert q.verdict == "good" and q.metrics["usable_aVR"] == 0 and q.metrics["usable_V1"] == 1


def test_a_repaired_lead_far_from_its_row_is_still_usable():
    """The server repairs stretched short leads; they keep a constant offset of about 12 mV."""
    s = twelve_leads()
    s["aVR"] = s["aVR"] + 12
    q = check_signal(s, FS)
    assert q.verdict == "good" and q.metrics["usable_aVR"] == 1


def test_no_signal_is_rejected():
    for s in ({}, {"II": np.full(5000, np.nan)}):
        assert check_signal(s, FS).verdict == "reject"


def test_missing_leads_ask_for_a_new_photo():
    s = {k: v for k, v in twelve_leads().items() if not k.startswith("V")}
    assert check_signal(s, FS).reasons == ["leads_missing"]


def test_missing_rhythm_strip_asks_for_a_new_photo():
    s = twelve_leads()
    s["II"] = s["II"][:1250]
    assert "leads_missing" in check_signal(s, FS).reasons


def test_flat_leads_are_not_usable():
    s = {k: np.full_like(v, 0.01) for k, v in twelve_leads().items()}
    assert check_signal(s, FS).verdict == "retake"


def test_beats_that_do_not_match_the_strip_are_implausible():
    s = twelve_leads()
    s["II"] = beat_train((0.12, -0.10, 0.8, -0.40, 0.3), rr=0.55).astype(np.float32)
    assert "signal_implausible" in check_signal(s, FS).reasons


def test_strip_of_another_lead_is_not_taken_for_lead_ii():
    s = twelve_leads()
    s["II"] = beat_train((0.02, 0.08, 0.1, -0.9, -0.3)).astype(np.float32)
    s["V1"] = s["II"][2500:3750]
    assert check_signal(s, FS).reasons[0] == "unsupported_layout"


def test_traces_printed_elsewhere_mean_another_layout_or_an_upside_down_page():
    s = twelve_leads()
    names = ["I", "II", "III", "aVR", "aVL", "aVF", "V1", "V2", "V3", "V4", "V5", "V6"]
    rows = {k: 3 if k == "II" else names.index(k) % 3 for k in names}
    assert check_signal({k: v - 1.0 for k, v in s.items()}, FS).reasons[0] == "unsupported_layout"
    q = check_signal({k: v - 3.6 + 7.2 * rows[k] for k, v in s.items()}, FS)
    assert q.verdict == "retake" and q.reasons[0] == "upside_down"


def test_every_threshold_is_explained_and_every_reason_is_in_the_contract():
    import pathlib
    lines = pathlib.Path(T.__file__).read_text(encoding="utf-8").splitlines()
    for i, line in enumerate(lines):
        if line[:1].isupper() and " = " in line:
            assert "#" in line or lines[i - 1].startswith("#"), f"no reason given: {line}"
    assert {"blurry", "folded", "upside_down"} <= set(REASONS)
