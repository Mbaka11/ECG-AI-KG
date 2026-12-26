# Acute infarction study on the Chongqing dataset: the plan

Written 2026-12-26, after reading the patient table but **before any model has seen a signal**. The plan is not edited after the first
run: results go below, changes go under *Deviations*. Numbers fixed here are study choices, **not clinical thresholds**.

## Question
Our network's MI output means "recent *or old* infarction" (PTB-XL). Can a network trained on infarctions confirmed in hospital recognise an
**acute** one better, from what a 3x4 paper page shows? "No" is an acceptable answer.

## Data
[Du et al., Scientific Data 2026](https://pmc.ncbi.nlm.nih.gov/articles/PMC13347058/),
[Figshare 29925314](https://doi.org/10.6084/m9.figshare.29925314), CC0 according to the Figshare record. One hospital (Chongqing, China),
12 leads, 10 s, 500 Hz, ECG at most 7 days before a coronary angiography.
- The official test file (1,995 ECGs) comes **without diagnoses**: it is not used.
- Official training file, counted by us: 17,960 ECGs, 17,018 patients; acute infarction (`AMI`) 2,679, STEMI 1,442, NSTEMI 1,235, blocked
  artery (`OMI`) 1,151, unstable angina (`UA`) 6,213.
- Target: `AMI`. Everything else is negative, unstable angina included. Unstable angina is urgent too, so alerts there are counted apart.

## Split
Our own, by patient (hash of the patient number): 70 % train, 15 % validation, 15 % test. The test patients are scored **once**;
`study.py test` refuses to run twice.

## Models (photo format: 2.5 s per lead plus lead II)
| Name | What |
|---|---|
| `current` | MI output of the present ensemble (`classifier_v2`), as it is |
| `refit` | logistic regression on its six outputs: what does recalibration alone bring? |
| `finetuned` | present network, all layers trained further, one new output, three seeds |
| `scratch` | same network from random weights: does PTB-XL help? |
| `age_sex` | logistic regression without any ECG: how much do age and sex alone explain? |

Fixed: 15 epochs, batch 128, peak learning rate 1e-3 (`finetuned`) and 3e-3 (`scratch`), 70 % of samples in photo format, same distortions
as before, best epoch by validation AUROC. No search. Age and sex are **not** inputs: they harmed young women in the
[previous study](../classify/STUDY.md).

## Measures
AUROC for acute infarction, with 95 % bootstrap intervals by patient, paired differences. Sensitivity for AMI, STEMI, NSTEMI and OMI at the
threshold that gives **90 % specificity on validation**, the same rule for every model. By sex and age (women under 50 watched), without paced and VF/VT
records, without earlier stents.

**Outside this hospital** (no threshold is changed): alerts on normal ECGs of PTB-XL fold 10, on its acute (stage I) and old infarctions, and on
our phone photos.

## Decision rule
Candidate = the better of `finetuned` and `scratch` on validation. It is worth using only if, on the test patients:
1. AUROC gain over `current` **and** over `refit` of at least 0.02, intervals above 0;
2. sensitivity in women not lower than with `refit` by more than 0.05;
3. at most 10 % alerts on the normal ECGs of PTB-XL fold 10.

Passing only allows a proposal. Showing it in the app needs a separate PR and a cardiologist's review.

## What this study cannot show
- All patients were ill enough for an angiography. Percentages will not carry over to a village clinic.
- An ECG up to 7 days before the angiography may have been recorded before or long after the start of the infarction.
- One hospital and one ECG machine; diagnoses reviewed by one expert; some totals in the article disagree with each other.
- Clean signals. Only real photos can confirm.

## Results
None yet.

## Deviations
None yet.
