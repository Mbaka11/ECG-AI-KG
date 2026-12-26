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
Run on 2026-12-26. **No gain: rule 1 is not met, the study stops there and fold 10 stays closed.** The present model is kept.

70,032 ECGs downloaded, 69,122 kept (786 with missing samples, 124 with a flat lead): 65,687 to learn, 3,435 to watch, 71 statements.
The three pre-trainings reached a mean AUROC of 0.968 to 0.969 on the statements.

Fold 9, photo format, three-seed ensembles, difference with the present model [paired 95 % interval over patients]:

| | Present | `pre_lr1` | `pre_lr3` (candidate) |
|---|---|---|---|
| Mean of macro and MI AUROC | 0.9411 | 0.9396, -0.0015 [-0.0043, +0.0015] | 0.9407, -0.0004 [-0.0030, +0.0020] |
| Macro AUROC | 0.9433 | 0.9441, +0.0008 [-0.0009, +0.0024] | 0.9440, +0.0007 [-0.0010, +0.0026] |
| MI AUROC | 0.9390 | 0.9351, -0.0039 [-0.0084, +0.0010] | 0.9374, -0.0016 [-0.0057, +0.0023] |

The gain needed was +0.003. For the candidate, the upper end of the interval (+0.0020) is below it.

The pre-trained weights were really used: after one epoch of fine-tuning, `pre_lr3` had a macro AUROC of 0.875 to 0.883, against 0.818 to 0.828
for the same recipe from scratch. The head start is gone by the end of training. Looked at after the decision, this suggests a gain might exist
with fewer PTB-XL labels, or fewer epochs; neither was tested. The result holds for this network, these machine statements and this recipe only.

The photos were not scored either: they belong to step 2.

## Deviations
None.
