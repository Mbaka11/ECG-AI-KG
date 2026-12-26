import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")
from digitise import crop_page as C  # noqa: E402


def table(kind, shape):
    """Tables that are as bright as the paper, or nearly."""
    h, w = shape
    y, x = np.mgrid[:h, :w]
    noise = np.random.default_rng(1).normal(0, 1, shape).astype(np.float32)
    if kind == "wood":  # grain in one direction
        t = 200 + 60 * cv2.GaussianBlur(noise, (0, 0), sigmaX=60, sigmaY=3) * 10
    elif kind == "cloth":  # threads in two directions, much closer than ECG squares
        t = 215 + 8 * np.sin(x * 2 * np.pi / 12) * np.sin(y * 2 * np.pi / 12) + 4 * noise
    elif kind == "tiles":  # joints in two directions, much wider apart than ECG squares
        t = np.where((x % 640 < 10) | (y % 640 < 10), 175, 240) + 2 * noise
    else:
        t = 245 + 2 * noise
    return np.repeat(np.clip(t, 0, 255).astype(np.uint8)[..., None], 3, 2)


def photo(margin=100, on=None, grey=False):
    """Tilted sheet on a table (dark, slightly rough, unless `on` is given) -> (photo, true corners of the grid)."""
    page = np.full((1700, 2200, 3), 255, np.uint8)
    page[::20], page[:, ::20] = (170, 170, 255), (170, 170, 255)
    page[::100], page[:, ::100] = (40, 40, 220), (40, 40, 220)
    sheet = cv2.copyMakeBorder(page, margin, margin, margin, margin, cv2.BORDER_CONSTANT, value=(255,) * 3)
    h, w = sheet.shape[:2]
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    dst = np.float32([[700, 500], [3300, 700], [3400, 2700], [500, 2500]])
    m = cv2.getPerspectiveTransform(src, dst)
    out = cv2.warpPerspective(sheet, m, (4000, 3000), borderValue=(20, 20, 20))
    table_area = cv2.warpPerspective(np.full(sheet.shape[:2], 255, np.uint8), m, (4000, 3000)) == 0
    rough = np.random.default_rng(0).normal(30, 4, (*table_area.shape, 1))
    out[table_area] = np.clip(rough, 0, 255).astype(np.uint8)[table_area]
    if on is not None:
        out[table_area] = on[table_area]
    if grey:
        out = C.to_gray(out)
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


def test_half_a_grid_is_never_returned_as_the_grid(monkeypatch):
    """No blank margin around the grid: brightness and texture do not show its end in the dark."""
    im, want = photo(margin=0)
    quad, _ = C.find_grid(im)
    assert np.linalg.norm(quad - want, axis=1).max() < 40
    dark = shade(im, 0.3)
    with monkeypatch.context() as m:  # the first method alone cannot tell, and says so
        m.setattr(C, "find_lattice", lambda _: None)
        quad, how = C.find_grid(dark)
        assert quad is None and how == "only a part of the grid"
    quad, _ = C.find_grid(dark)  # the lines themselves show the whole grid
    assert quad is None or np.linalg.norm(quad - want, axis=1).max() < 40


LIGHT = ["white", "tiles", "wood", "cloth"]


@pytest.mark.parametrize("grey", [False, True])
@pytest.mark.parametrize("kind", LIGHT)
def test_grid_is_found_on_a_light_table(kind, grey):
    im, want = photo(on=table(kind, (3000, 4000)), grey=grey)
    quad, how = C.find_grid(im)
    assert quad is not None, how
    assert np.linalg.norm(quad - want, axis=1).max() < 40


@pytest.mark.parametrize("kind", LIGHT)
def test_a_table_without_a_page_has_no_grid(kind):
    assert C.find_grid(table(kind, (3000, 4000)))[0] is None


def test_the_first_method_is_kept_on_a_dark_table(monkeypatch):
    def never(_):
        raise AssertionError("the second method must not run")

    monkeypatch.setattr(C, "find_lattice", never)
    assert C.find_grid(photo()[0])[1] == "grid"


@pytest.mark.parametrize("light", [0.3, 0.6])
def test_a_shadow_on_a_white_table_never_gives_a_part_of_the_grid(light):
    im, want = photo(on=table("white", (3000, 4000)))
    quad, _ = C.find_grid(shade(im, light))
    assert quad is None or np.linalg.norm(quad - want, axis=1).max() < 40


def test_a_grid_cut_by_the_photo_is_refused_on_a_white_table():
    im, _ = photo(on=table("white", (3000, 4000)))
    assert C.find_grid(im[:, 1200:])[0] is None
    assert C.find_grid(im[:2000])[0] is None


def test_a_white_band_across_the_grid_is_not_its_end():
    """Glare: the lines stop, then come back in step. The part before the band is not the whole grid."""
    im, want = photo(on=table("white", (3000, 4000)))
    im[:, 2300:2500] = 245
    quad, _ = C.find_grid(im)
    assert quad is None or np.linalg.norm(quad - want, axis=1).max() < 40
