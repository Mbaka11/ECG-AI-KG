# Second photo test: pages never seen before

Written 2026-12-26, **before any of these pages was photographed**. Not edited after the first photo: results go below, changes under *Deviations*.

## Why
No photo and no patient of the first pack was ever used for training. But the crop, the quality checks and the rhythm gates were adjusted while
looking at those 149 photos, so their scores may be flattering. New pages show whether they are.

## Pages
24 pages chosen by `select_fresh_pack.py`, with a fixed seed and without looking at any model output. The diagnosis is not printed; the order is mixed.
- 12 from PTB-XL, test fold, patients absent from the first pack: 3 normal, 2 atrial fibrillation, 1 flutter, 2 infarctions, 2 bundle blocks,
  1 hypertrophy, 1 ischaemia.
- 12 from the Chongqing ACS data (CC0), test patients of `ml/acute/`: 4 STEMI, 4 NSTEMI, 4 with neither infarction nor unstable angina; half women.
  Another hospital and another ECG machine, which the present classifier has never met.

## Photos
Three per page, 72 in all, kept even when they look bad. One folder each in `data/photos_2/`:
| Folder | How |
|---|---|
| `dark` | flat on a dark surface, as in the first session |
| `white` | flat on a **white or light** table |
| `free` | as in real life: in the hand or at an angle, ordinary room light |

If possible, some of the `free` photos with another phone.

## What is compared
The code is frozen at the commit that is on `main` on the day of the first photo, and written below. Nothing is adjusted between the photos and the score.

| Measure, `dark` photos | First pack | Alarm if |
|---|---|---|
| Leads read (r >= 0.9 with the true signal) | 79 % | below 69 % |
| Same rhythm urgency as the true signal | 93 % | below 83 % |
| Less urgent than the true signal | 2 of 149 | more than 1 of 24 |

`white` and `free` are reported with the same measures, without a limit: there is nothing to compare them with. A wrong crop accepted by the server is
always listed. Disease outputs are reported page by page, next to the output on the true signal.

After this test the pages are no longer fresh. If something is adjusted because of them, a third pack is needed.

## What it cannot show
- 24 pages: only a large drop is visible. Eight infarctions say almost nothing about sensitivity.
- PTB-XL fold 10 and the Chongqing test patients have already been scored once as digital signals. What is new here is paper, camera and reading.
- Same page style as the first pack, the one the digitiser was trained on. Another machine's layout is not tested.

## Make and score
From `ml/`, with the environments of `README.md`:
```
python -m digitise.select_fresh_pack ../data/photo_pack_2                                      (digitiser venv)
python digitise/make_print_pack.py ../data/photo_pack_2/selection.csv ../data/ptbxl ../data/photo_pack_2   (image-kit venv)
python -m digitise.crop_photos ../data/photos_2 ../data/photo_pack_2 ../data/photo_work_2       (digitiser venv)
```
Then `run_variants` and `score_variants` on the `crop` images as in `README.md`, section C, with these folders: same measures as the first pack.

Print in colour, one-sided, matte paper, Standard quality.

## Results
None yet.

## Deviations
None yet.
