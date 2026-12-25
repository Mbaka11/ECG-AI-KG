import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")
from digitise import crop_page as C  # noqa: E402


def test_grid_is_found_on_a_tilted_sheet_over_a_dark_table():
    page = np.full((1700, 2200, 3), 255, np.uint8)
    page[::20], page[:, ::20] = (170, 170, 255), (170, 170, 255)
    page[::100], page[:, ::100] = (40, 40, 220), (40, 40, 220)
    sheet = cv2.copyMakeBorder(page, 100, 100, 100, 100, cv2.BORDER_CONSTANT, value=(255,) * 3)
    src = np.float32([[0, 0], [2400, 0], [2400, 1900], [0, 1900]])
    dst = np.float32([[700, 500], [3300, 700], [3400, 2700], [500, 2500]])
    h = cv2.getPerspectiveTransform(src, dst)
    photo = cv2.warpPerspective(sheet, h, (4000, 3000), borderValue=(20, 20, 20))
    quad, how = C.find_grid(photo)
    want = cv2.perspectiveTransform(np.float32([[[100, 100], [2300, 100], [2300, 1800], [100, 1800]]]), h)[0]
    assert how == "grid"
    assert np.linalg.norm(quad - want, axis=1).max() < 40
    assert C.rectify(photo, quad).shape == (C.PAGE_H, C.PAGE_W, 3)
