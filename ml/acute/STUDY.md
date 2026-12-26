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
Run on 2026-12-26: six networks, about 8 minutes of GPU time. Candidate on validation: `finetuned` (AUROC 0.888; `scratch` 0.874, `refit` 0.802,
`current` 0.792, `age_sex` 0.625). The test patients were then scored once.

### Test patients (2,718 ECGs, 413 acute infarctions)
| Model | AUROC [95 % interval] | Gain of `finetuned` |
|---|---|---|
| **`finetuned`** | **0.881 [0.864, 0.901]** | |
| `scratch` | 0.863 [0.840, 0.884] | +0.019 [+0.010, +0.028] |
| `refit` | 0.793 [0.770, 0.814] | +0.088 [+0.070, +0.106] |
| `current` | 0.786 [0.763, 0.808] | +0.095 [+0.076, +0.114] |
| `age_sex` | 0.641 [0.613, 0.668] | +0.240 [+0.207, +0.273] |

Recognised infarctions, every threshold set for 90 % specificity on validation:

| | `current` | `refit` | `finetuned` |
|---|---|---|---|
| Acute infarction | 209/413 (51 %) | 215/413 (52 %) | **294/413 (71 %)** |
| - STEMI | 161/223 (72 %) | 163/223 (73 %) | **193/223 (87 %)** |
| - NSTEMI | 47/189 (25 %) | 51/189 (27 %) | **100/189 (53 %)** |
| Blocked artery (OMI) | 93/162 (57 %) | 98/162 (60 %) | **126/162 (78 %)** |
| Men | 167/321 (52 %) | 171/321 (53 %) | 231/321 (72 %) |
| Women | 42/92 (46 %) | 44/92 (48 %) | 63/92 (68 %) |
| Women under 50 | 0/4 | 0/4 | 1/4 |
| 75 and over | 53/119 (45 %) | 54/119 (45 %) | 80/119 (67 %) |
| False alerts, unstable angina | 11.8 % | 12.6 % | 12.3 % |
| False alerts, no acute syndrome | 12.8 % | 12.4 % | 9.8 % |

Without paced and VF/VT records (275/383) or without earlier stents (280/391) `finetuned` gives the same picture.

### Outside this hospital (thresholds unchanged)
| Alerts | `current` | `finetuned` |
|---|---|---|
| PTB-XL fold 10, normal ECGs | 2/963 | 10/963 (1.0 %) |
| - infarction, stage I (acute) | 8/14 | 9/14 |
| - infarction, stage II-III or III (old) | 88/207 | 63/207 |
| - abnormal without infarction | 7/645 (1 %) | **88/645 (14 %)** |
| Phone photos of normal ECGs | not computed | 3/32 |
| Phone photos of infarctions, mostly old | not computed | 20/60 |

### Decision rule
1. Gain: **met**. 2. Women: **met**, sensitivity +0.207 [+0.109, +0.309] against `refit`. 3. Normal ECGs: **met**, 1.0 %.

### Reading
- Training on confirmed acute infarctions helps clearly, and age and sex do not explain it. Starting from PTB-XL adds a little.
- **Still 29 % of the infarctions are missed, and 47 % of the NSTEMI.** A silent alert must never be read as "no infarction".
- There is no evidence for women under 50: four infarctions.
- Outside Chongqing the picture is incomplete: 14 acute records in PTB-XL prove nothing, and alerts on other abnormal ECGs rise from 1 % to 14 %.
- On photos nothing is proven about acute infarction: the printed ECGs show mostly old ones.
- Next, if the maintainer agrees: a second hospital with acute infarctions, printed and photographed Chongqing test ECGs, then a cardiologist's review.
  Nothing changes in the app or the server.

## Deviations
- Two of the 17,960 records are truncated (14262 in validation, 03228 in training; neither is an infarction). They stayed in as an empty signal.
  The plan did not say what to do with them; no test patient is concerned.
