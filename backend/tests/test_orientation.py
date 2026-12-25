import numpy as np
import pytest
from digitise import crop_page as C
from ecg_server.digitiser import Reading
from ecg_server.orientation import SURE, is_3x4, read_upright, reading_order
from ecg_server.page import flatten, landscape, turned
from ecg_server.safety import LEADS

from conftest import FakeNetwork, leads, page_mask

QUAD = np.float32([[100, 100], [900, 100], [900, 700], [100, 700]])
PHOTO = np.zeros((800, 1000, 3), np.uint8)
PHOTO[100:400, 100:500] = 200  # marks the top-left quarter of the page


def columns(rows: int) -> np.ndarray:
    """Leads placed column by column: 6 rows = 6x2, 12 rows = 12x1."""
    m = np.zeros((850, 1100), np.uint8)
    n = len(LEADS) // rows
    for i in range(len(LEADS)):
        y, x = 60 + (i % rows) * 780 // rows, 40 + (i // rows) * 1000 // n
        m[y:y + 6, x:x + 300] = i + 1
    return m


@pytest.mark.parametrize("mask", [page_mask(), columns(6), columns(12)])
def test_reading_order(mask):
    assert reading_order(mask) > 0.95
    assert reading_order(mask[::-1, ::-1]) < -0.95


def test_only_3x4_is_supported():
    assert is_3x4(page_mask()) and not is_3x4(page_mask(True))
    assert not is_3x4(columns(6)) and not is_3x4(columns(12))


def test_too_few_leads_cannot_tell():
    m = np.where(np.isin(page_mask(), (2, 7)), page_mask(), 0)
    assert reading_order(m) == 0 and reading_order(np.zeros((85, 110), np.uint8)) == 0


def test_upright_page_needs_one_pass():
    net = FakeNetwork(Reading(leads(), page_mask()))
    r = read_upright(net, PHOTO, QUAD)
    assert net.calls == 1 and r.layout_ok and np.allclose(r.corners, QUAD)


def test_upside_down_page_is_turned():
    net = FakeNetwork(Reading(leads(200), page_mask(True)), Reading(leads(60), page_mask()))
    r = read_upright(net, PHOTO, QUAD)
    assert net.calls == 2 and r.layout_ok
    assert np.allclose(r.corners[0], QUAD[2])  # the top-left of the page is the bottom-right of the photo
    assert np.array_equal(r.signals["II"], leads(60)["II"])


def test_unclear_page_is_not_sure():
    empty = np.zeros((850, 1100), np.uint8)
    r = read_upright(FakeNetwork(Reading({}, empty)), PHOTO, QUAD)
    assert not r.layout_ok and r.order < SURE


def test_flatten_matches_the_evaluated_code():
    """The published results come from crop_page.rectify: same page, pixel for pixel."""
    rng = np.random.default_rng(0)
    im = rng.integers(0, 255, (900, 1200, 3), np.uint8)
    for q in ([[90, 80], [1100, 120], [1080, 800], [60, 790]], [[300, 50], [800, 60], [790, 880], [310, 870]]):
        assert np.array_equal(flatten(im, landscape(np.float32(q))), C.rectify(im, np.float32(q)))
    assert np.array_equal(flatten(im, turned(landscape(np.float32(q))))[5:-5, 5:-5].shape, (1690, 2190, 3))
