import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")
from digitise import crop_page as C  # noqa: E402


def photo(margin=100):
    """Tilted sheet on a dark, slightly rough table -> (photo, true corners of the grid)."""
    page = np.full((1700, 2200, 3), 255, np.uint8)
    page[::20], page[:, ::20] = (170, 170, 255), (170, 170, 255)
    page[::100], page[:, ::100] = (40, 40, 220), (40, 40, 220)
    sheet = cv2.copyMakeBorder(page, margin, margin, margin, margin, cv2.BORDER_CONSTANT, value=(255,) * 3)
    h, w = sheet.shape[:2]
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    dst = np.float32([[700, 500], [3300, 700], [3400, 2700], [500, 2500]])
    m = cv2.getPerspectiveTransform(src, dst)
    out = cv2.warpPerspective(sheet, m, (4000, 3000), borderValue=(20, 20, 20))
    table = cv2.warpPerspective(np.full(sheet.shape[:2], 255, np.uint8), m, (4000, 3000)) == 0
    rough = np.random.default_rng(0).normal(30, 4, (*table.shape, 1))
    out[table] = np.clip(rough, 0, 255).astype(np.uint8)[table]
    want = np.float32([[[0, 0], [2200, 0], [2200, 1700], [0, 1700]]])
    return out, cv2.perspectiveTransform(want + margin, m)[0]


def shade(im, light, a=(1.0, 0.35), at=2100):
    """Hard straight shadow on one side of a line across the page."""
    y, x = np.mgrid[:im.shape[0], :im.shape[1]]
    k = np.where((x - at) * a[0] + (y - 1600) * a[1] > 0, light, 1.0)
    return (im * k[..., None]).astype(np.uint8)


def test_grid_is_found_on_a_tilted_sheet_over_a_dark_table():
    im, want = photo()
    quad, how = C.find_grid(im)
    assert how == "grid"
    assert np.linalg.norm(quad - want, axis=1).max() < 40
    assert C.rectify(im, quad).shape == (C.PAGE_H, C.PAGE_W, 3)


@pytest.mark.parametrize("light", [0.2, 0.4, 0.6])
def test_the_whole_grid_is_found_under_a_hard_shadow(light):
    im, want = photo()
    quad, how = C.find_grid(shade(im, light))
    assert how == "grid"
    assert np.linalg.norm(quad - want, axis=1).max() < 40


def test_half_a_grid_is_never_returned_as_the_grid():
    """No blank margin around the grid: its end cannot be seen in the dark, so say so."""
    im, want = photo(margin=0)
    quad, _ = C.find_grid(im)
    assert np.linalg.norm(quad - want, axis=1).max() < 40
    quad, how = C.find_grid(shade(im, 0.3))
    assert quad is None and how == "only a part of the grid"
