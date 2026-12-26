# Pre-training on MIMIC-IV-ECG: the plan

Written 2026-12-26, **before any network has seen a MIMIC signal**. Not edited after the first run: results go below, changes under
*Deviations*. Numbers fixed here are study choices, not clinical thresholds.

## Question
Our classifier learned from about 17,000 PTB-XL records. Does it get better if it first learns to repeat the statements an ECG machine
printed on about 65,000 other ECGs? "No" is an acceptable answer.

## Data
[MIMIC-IV-ECG 1.0](https://physionet.org/content/mimic-iv-ecg/1.0/), open access, ODbL 1.0. Boston, 12 leads, 10 s, 500 Hz. We downloaded a
random sample of 100,000 patients, one random ECG each.
- **Left out: the 30 % of patients reserved** for validation and test by the fusion study (same hash as `split_of` in `ml/fusion/cohort.py`).
- Of the others, 5 % only watch the pre-training. No setting is chosen on them.
- Labels: every machine statement present in at least 300 training ECGs, wording unchanged except for case and final full stop. Remarks about
  the recording or the patient form are dropped (list in `data.py`). **They are a machine's opinion, often "possible", not a diagnosis.**
- Dropped: records that differ from their header (format, first value, checksum), with missing samples or a flat lead.

## Runs
| Step | Fixed settings |
|---|---|
| Pre-training, seeds 0, 1, 2 | present architecture, 20 epochs, batch 128, peak learning rate 3e-3, 70 % in photo format, same distortions; last epoch kept |
| Fine-tuning on PTB-XL, `pre_lr3` | exactly the present recipe (`combined`: 40 epochs, 3e-3, MI counted three times), only the start differs |
| Fine-tuning on PTB-XL, `pre_lr1` | the same with a peak learning rate of 1e-3, gentler with what was learned before |

Nine runs, no other search. The reference is the present three-seed ensemble (`combined`, `data/classifier_v2/`), which is never written to.

## Decision rule
1. **Fold 9, photo format.** Candidate = the better arm by the mean of macro and MI AUROC (three-seed ensembles). If its gain is below 0.003 or the
   paired 95 % interval over patients touches 0, the study stops there and fold 10 stays closed.
2. **Fold 10 and the phone photos, one look.** The candidate is worth proposing only if
   - macro or MI AUROC on fold 10 gains with an interval above 0, and neither has an interval entirely below 0;
   - MI sensitivity in women does not fall by more than 0.05, both models set on fold 9 to the present model's MI specificity;
   - macro AUROC on the phone photos is not lower by more than 0.01 (their intervals are wide: this only catches a clear loss).

Passing only allows a proposal: the server keeps its model until the maintainer decides.

## What this study cannot show
- Fold 10 and the photos have already been used for two earlier models: they are not a fresh test. Two arms are compared on fold 9, so the winner's
  score there is slightly flattering.
- Fold 9 is also used to pick the best epoch of each fine-tuning, as for the present model.
- Nothing here measures acute infarction: that is the study in `ml/acute/`.

## Results
None yet.

## Deviations
None yet.
