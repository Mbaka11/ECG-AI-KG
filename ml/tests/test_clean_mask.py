import numpy as np
import pytest

from digitise.clean_mask import STRIP, drop_stray_pixels

COL = {1: 0, 3: 0, 4: 1, 5: 1, 6: 1, 7: 2, 8: 2, 9: 2, 10: 3, 11: 3, 12: 3}  # class -> column of the 3x4 page


def page(w=480):
    """Class mask of a clean 3x4 page with a 10 s strip, traces 3 px thick."""
    m = np.zeros((1700, 2200), np.uint8)
    for c, col in COL.items():
        y = 600 + 250 * (list(COL).index(c) % 3)
        m[y:y + 3, 130 + col * w:130 + col * w + w - 8] = c
    m[1500:1503, 130:130 + 4 * w - 8] = STRIP
    return m


def test_a_clean_page_is_returned_unchanged():
    m = page()
    assert drop_stray_pixels(m) is m
    empty = np.zeros((50, 60), np.uint8)
    assert drop_stray_pixels(empty) is empty


def test_stray_pixels_far_from_a_short_lead_are_removed():
    clean, m = page(), page()
    m[100, 2030] = 4  # what the network does with the corner of a QR code
    m[140:143, 2050:2056] = 4
    m[90, 20] = 12
    assert np.array_equal(drop_stray_pixels(m), clean)


def test_a_long_strip_of_another_lead_is_kept():
    m = page()
    m[m == STRIP] = 7  # V1 printed as the 10 s strip
    m[1500:1503, 700:900] = 0  # with a hole
    assert np.array_equal(drop_stray_pixels(m), m)


def test_a_hole_inside_a_lead_and_the_strip_are_kept():
    m = page()
    m[:, 750:900] = 0
    m[100, 2030] = STRIP
    assert np.array_equal(drop_stray_pixels(m), m)


def test_an_unreadable_page_is_left_alone():
    m = page()
    for c in (1, 4, 7, 10):  # too many wide leads: the layout is not the expected one
        m[100 + c, 5 if c > 6 else 2190] = c
    assert np.array_equal(drop_stray_pixels(m), m)


def upstream(mask, c):
    """The part of upstream's vectorise that matters here: 10 s if the cropped lead looks wider than 5 s."""
    x = np.flatnonzero((mask == c).any(axis=0))
    y = [np.flatnonzero(mask[:, i] == c).mean() if (mask[:, i] == c).any() else np.nan
         for i in range(x[0], x[-1] + 1)]
    n = 5000 if len(y) * 2.5 / 472 > 5 else 1250
    at = (np.arange(n) + 0.5) * len(y) / n - 0.5
    return np.interp(at, np.arange(len(y)), -np.array(y) / 100).astype(np.float32)


def test_the_later_repair_changes_nothing_on_clean_leads():
    pytest.importorskip("torch")
    from classify.data import LEADS, SEG, digitised_to_input
    m = page()
    m[100, 2030] = 4
    assert len(upstream(m, 4)) == 5000  # the defect
    m = drop_stray_pixels(m)
    sig = {lead: upstream(m, i + 1) for i, lead in enumerate(LEADS)}
    assert all(len(v) == (5000 if k == "II" else 1250) for k, v in sig.items())
    _, known = digitised_to_input(sig)
    assert known[LEADS.index("aVR")].sum() == SEG and known[LEADS.index("II")].all()
