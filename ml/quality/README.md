# ml/quality: is this photo good enough to analyse?

Protects against hazards H-02 and H-05: a reassuring answer computed from a bad photo. Interface:
[`docs/contracts/analysis-v1.md`](../../docs/contracts/analysis-v1.md), section 1. Classical image
processing, no training. Limits and the reason for each: [`thresholds.py`](thresholds.py).

```python
from quality import check_photo, check_signal
check_photo(bgr)               # before the network
check_signal(signals, fs)      # after it: upright page, stretched short leads already repaired
```

## Method

**Before the network.** The grid is found and flattened with `digitise/crop_page.py`, then:

| Reason | How it is measured |
|---|---|
| `folded` | The printed grid is used as a ruler. The local phase of the grid gives the position of its lines everywhere; after fitting a flat sheet, what remains is the bending of the paper. Shadows of a fold play no role. |
| `blurry` | Steepness of ink edges on the flattened page, the worse of the two directions (hand shake blurs one). |
| `too_small`, `cut_off` | Grid length in pixels; distance from the grid to the picture edge. |
| `too_dark`, `glare` | Brightness of the paper; share of the grid that is burnt out. |
| `no_page` | No sheet, or no regular grid on it. `retake` if fine lines are visible, else `reject`. |

**After the network.** No ground truth is needed:

| Reason | How it is measured |
|---|---|
| `upside_down` | The digitiser places each trace relative to its row on a 3x4 page. On an upside-down page this error grows by twice the row spacing from row to row. |
| `unsupported_layout` | Traces far from their expected rows, or the long strip is a copy of another lead (some machines print lead I or V1 there; the digitiser always calls it II). |
| `leads_missing` | Fewer than 10 usable leads, or no 10 s strip. |
| `signal_implausible` | Short leads do not beat together with the strip, or Einthoven's law fails. |

`metrics["usable_<lead>"]` is 0 for a single lead that should be ignored. NaN means "no trace seen".

## Results

**Bad photo = at most 6 of 12 leads read** (r >= 0.9 against the true signal, after the server's repair of
stretched leads). Reason: with half of the leads wrong, no statement about the 12-lead pattern holds; and
the clean page images of the hardest pages already read only 7 or 8, because traces overlap in print, which no
retake can fix. The rule was fixed after seeing the scores of all photos, but before choosing any limit. Even pages: tuning. Odd pages: test.

### Real photos (149; one phone, one session)

| | Tuning (even pages) | Test (odd pages) |
|---|---|---|
| Bad photos caught | 2 of 5 | 4 of 5 |
| - of these, folded | 2 of 2 | 4 of 4 |
| Usable photos wrongly refused | 0 of 61 | 0 of 69 |
| Unsupported layouts caught | 4 of 4 | 3 of 4 |
| Leads read, all scored photos | 643/792 (81 %) | 699/888 (79 %) |
| Leads read, answered photos | 639/768 (83 %) | 691/840 (82 %) |
| Fewest leads read in an answered photo | 5 | 6 |

Usable refused on test pages, by series: close 0/25, far 0/20, rotated 0/8, mixed light 0/6, flash 0/10.
IMG_9158 is left out: our test tool digitised it upside down, the photo is fine (`check_signal` says
`upside_down`).

- **The 4 missed bad photos** read 5 or 6 leads (pages 4, 7, 18 twice) and look fine. Pages 7 and 18 are
  also hard for the digitiser in other photos. No check here sees this.
- **The missed layout** is one of four photos with lead I as strip (gap just under the limit).
- **Overall, 135 of 148 photos are answered.** Rhythm urgency agreed with the truth in 138/148 before and
  128/135 after. The 6 folded photos had the right rhythm urgency anyway, and both "less urgent than the
  truth" cases (page 20) are still answered: this set shows a gain for the 12-lead patterns, **not** for
  the rhythm result.

### Degraded copies (synthetic: 6 good photos, 18 defects + 1 unchanged, really digitised)

| | Tuning (3 pages) | Test (3 pages) |
|---|---|---|
| Bad copies caught (both checks) | 21 of 21 | 20 of 21 |
| - by `check_photo` alone | 18 of 21 | 17 of 21 |
| Usable copies refused | 27 of 36 | 23 of 36 |

Leads read per photo, tuning / test, and photos refused by `check_photo`:

| Copy | Leads read | Refused | | Copy | Leads read | Refused |
|---|---|---|---|---|---|---|
| unchanged | 11 11 11 / 12 10 11 | 0/6 | | dark, 25 % light | 8 5 8 / 11 2 10 | 6/6 |
| blur 2 px | 11 11 11 / 12 10 11 | 4/6 | | dark, 12 % light | 7 6 7 / 10 1 9 | 6/6 |
| blur 3.5 px | 5 6 7 / 10 4 11 | 6/6 | | 2400 px wide | 9 10 10 / 12 9 11 | 0/6 |
| hand shake 10 px | 1 1 4 / 5 2 8 | 5/6 | | 1600 px wide | 7 9 8 / 10 4 11 | 4/6 |
| fold 0.4 % | 10 10 9 / 10 9 10 | 0/6 | | 1000 px wide | 1 0 3 / 2 1 9 | 6/6 |
| fold 0.8 % | 7 6 6 / 8 4 8 | 6/6 | | right side cut, 3 % | 9 8 10 / 11 9 7 | 6/6 |
| fold 1.6 % | 5 4 1 / 4 1 4 | 6/6 | | right side cut, 10 % | 8 7 8 / 8 6 7 | 6/6 |
| glare, small | 9 9 11 / 11 9 11 | 6/6 | | bottom cut, 10 % | 10 11 7 / 9 0 9 | 6/6 |
| glare, large | 9 8 8 / 10 6 10 | 6/6 | | hard shadow | 0 0 0 / 0 0 0 | 6/6 |
| | | | | upside down | 0 0 0 / 0 0 0 | 0/6 (`check_signal` 6/6) |

**Price:** two thirds of the usable copies are refused. Part is intended (a cut or glare hides signal even
when 9 leads read well), part is caution (blur 2 px, dark). None of the real usable photos was refused,
but dim rooms, where this would show, are not in the real set.

**Speed:** `check_photo` 0.8 s median, 0.9 s at worst, 24 megapixels, one CPU thread, four running at once.

## Left out

- **`uneven_light`**: never returned. Soft shadows and mixed light (darkest part at 0.71 of the brightest)
  did not separate bad photos from good ones. Hard shadows are caught, but as `no_page`: they break the crop.
- **Upside down before the network**: no reliable cue without our QR code.

## Limits

- Small sample: 10 bad real photos, 6 of them folded (5 pages). No real blurred, dim, cut or glaring photo.
- The test is not fully blind: ranges of all photos were seen while the measures were being designed, and
  all folded photos were looked at. The limits themselves were set on even pages.
- The lowest sharpness of a usable test photo is 0.234 for a limit of 0.215: little room for other phones.
- Folding was tested on 5 mm grid squares filling the page. On 27 LITFL web images (other papers, no truth)
  the grid was not readable on 5, and 2 more were wrongly measured as bent. **Check this on local paper
  first**: it could refuse good photos there.
- The two layout checks and `upside_down` rely on the digitiser's 3x4 template.
- Copies were digitised without test-time augmentation (CPU), the real photos with it.
- An unsupported layout gives `retake`, since the check cannot tell it from a very bad crop. If a second
  photo gets the same reason, the app should say that the layout is not supported.

## Reproduce

```bash
cd ml   # DATA = data/ of the main checkout, OUT = a git-ignored folder
$DIGITISER_PY -m quality.evaluate digitise $DATA $OUT 6   # about 1 h on CPU
python -m quality.evaluate check $DATA $OUT               # needs opencv, wfdb, scipy
python -m quality.evaluate report $OUT
```
