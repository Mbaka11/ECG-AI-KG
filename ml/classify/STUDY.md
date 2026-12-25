# Classifier v2 study: age, sex and hyperparameters

The **plan** was written and committed before the first training run. Results are added below it and the plan is not
edited afterwards; any deviation is listed under *Deviations*.

## Plan

### Questions
1. Does giving the network the patient's age and sex help?
2. Do better hyperparameters help, above all for the specificity of MI?

"No" is an acceptable answer to both.

### Data and fairness rules
- Same folds, labels, input format and augmentation as the current model (`mixed_s0..2`).
- Every choice (change, epoch, model, thresholds) uses fold 9 in photo format. Fold 10 and the phone photos are scored
  once, at the end, for the final model against the current one. Both were already looked at for the current model, so
  fold 10 is **no longer a fresh test**.
- Baseline: the three existing seeds of the current model. On fold 9 they give (mean, seed standard deviation): macro
  AUROC 0.9347 (0.0005), MI AUROC 0.9097 (0.0014), MI specificity at 90 % sensitivity 0.731 (0.014). The last one is
  too noisy to compare single runs, so MI AUROC is the selection metric and the specificity is only reported.

### Age and sex
- PTB-XL: `sex` 0 = male, 1 = female. The PhysioNet page does not print the coding, but it says 52 % male, and 0 is
  52.1 % of the records; mean height is 174 cm for 0 and 161 cm for 1. Ages above 89 are stored as 300: read as 90.
- Four numbers: scaled age, "age known", sex (-1 / +1), "sex known". A missing value is 0 with flag 0. A small MLP joins
  them to the ECG features just before the last layer.
- Training: both hidden for 25 % of the samples; otherwise each one hidden with probability 0.15. Half of the known
  ages are replaced by the typical age of their band (under 40, 40-64, 65+), because the app may only know the band.
- Reference without any ECG: gradient boosting on age and sex alone, same folds.
- Safety check: MI sensitivity and specificity by sex and age, with thresholds that give the **same overall MI
  specificity** on fold 9 as the current model, so that a threshold shift is not mistaken for bias. In women under 50
  there are only 17 MI records in fold 9 and 13 in fold 10: only a very large harm can be seen there.

### Hyperparameter ideas (one change at a time, seeds 0 and 1)
| Run | Change | Reason |
|---|---|---|
| `leads` | first two layers process each lead alone (8 filters per lead), then mix | the current first layer squeezes 12 leads into 32 filters |
| `k15` | kernel 15 instead of 7 | 7 samples = 70 ms, shorter than a QRS; ST shape needs more context |
| `wide` | 1.5 times more filters | capacity |
| `lr10` | peak learning rate 1e-2 instead of 3e-3 | common for this kind of network; may generalise better |
| `photo90` | 90 % of samples in photo format instead of 70 % | the product only sees photos |
| `mi3` | MI counts three times in the loss | MI is the weak class |
| `aux` | also predict every SCP statement with at least 50 training records (training only) | false MI flags come from AF, bundle branch block, WPW: name them instead of lumping them together |

### Runs: 23 planned, 25 at most
3 (current settings + age/sex) + 14 (table) + up to 6 (accepted changes together, three seeds without and three with
age/sex). 40 epochs each, best epoch on fold 9 macro AUROC (for age/sex models: mean of "known" and "unknown").

### Decision rules
1. A change is **accepted** if, against the baseline runs with the same seeds, both seeds improve and either
   MI AUROC gains at least 0.003 on average with macro AUROC no more than 0.001 lower, or macro AUROC gains at least
   0.002 with MI AUROC not lower. At most the three best are combined.
2. Final candidates are three-seed ensembles: current, current + age/sex, combined, combined + age/sex. The score is the
   mean of macro and MI AUROC on fold 9.
3. A difference is called a gain only if its paired bootstrap interval over patients excludes 0. Without a gain, the
   simpler model stays.
4. An age/sex model is admissible only if, with both unknown, macro and MI AUROC are not worse than the current model by
   more than 0.005 (lower end of the interval).
5. Thresholds are shown as a table; no operating point is recommended.

## Results

### Step 1, fold 9, one change at a time (17 runs)
Gain against the baseline run with the same seed, photo format. AUROC.

| Change | Macro, seeds 0 / 1 | MI, seeds 0 / 1 | Rule 1 |
|---|---|---|---|
| `leads` | +0.0060 / +0.0058 | +0.0222 / +0.0203 | accepted |
| `mi3` | +0.0005 / -0.0010 | +0.0068 / +0.0004 | accepted, barely (mean MI gain 0.0036) |
| `aux` | +0.0008 / -0.0003 | +0.0055 / -0.0012 | rejected |
| `photo90` | +0.0005 / +0.0002 | +0.0028 / +0.0023 | rejected (mean MI gain below 0.003) |
| `wide` | -0.0007 / +0.0002 | +0.0009 / 0.0000 | rejected |
| `lr10` | -0.0011 / -0.0015 | -0.0024 / +0.0001 | rejected |
| `k15` | -0.0048 / -0.0040 | -0.0163 / -0.0107 | rejected, harmful |

### Deviations
- Written before step 2: `mi3` passes the rule by a gain that seed noise could explain. The plan is followed (combined =
  `leads` + `mi3`, 6 runs), and one of the two spare runs gives `leads` its third seed, so that `leads` alone is a
  candidate too. By rule 3 it stays unless the combination is clearly better. Total: 24 runs.

### Step 2, fold 9, three-seed ensembles (7 more runs, 24 in total)
Photo format. Differences from the current model (macro 0.9360, MI 0.9124), 95 % paired bootstrap intervals over patients.

| Ensemble | Macro AUROC | MI AUROC |
|---|---|---|
| age and sex alone, no ECG | 0.703 | 0.682 |
| current + age/sex, both known | +0.0004 [-0.0007, +0.0014] | +0.0021 [-0.0014, +0.0056] |
| current + age/sex, both hidden | +0.0007 [-0.0002, +0.0015] | +0.0025 [-0.0006, +0.0054] |
| `leads` | +0.0072 [+0.0047, +0.0097] | +0.0233 [+0.0150, +0.0312] |
| combined = `leads` + `mi3` | +0.0072 [+0.0047, +0.0096] | +0.0266 [+0.0179, +0.0347] |
| combined + age/sex, both known | +0.0075 [+0.0050, +0.0099] | +0.0262 [+0.0173, +0.0347] |

- Combined against `leads`: MI +0.0033 [+0.0009, +0.0057], score +0.0017 [+0.0001, +0.0032]. Rule 3 is met, narrowly.
- Combined + age/sex against combined: MI -0.0004 [-0.0028, +0.0020], macro +0.0002 [-0.0007, +0.0011]. No gain.

**Decision, before opening fold 10: the final model is `combined` without age and sex.**

### Age and sex: the danger is visible (fold 9)
MI sensitivity when every model has the same overall MI specificity (0.852, the current `f1` point). Bootstrap intervals.

| Group | MI records | Current | Current + age/sex | Difference | Age and sex alone |
|---|---|---|---|---|---|
| all | 540 | 0.81 | 0.80 | -0.007 [-0.024, +0.009] | 0.26 |
| men | 310 | 0.82 | 0.83 | +0.006 [-0.013, +0.026] | 0.40 |
| women | 230 | 0.80 | 0.77 | -0.026 [-0.055, +0.000] | 0.08 |
| women 40-64 | 51 | 0.65 | 0.55 | **-0.098 [-0.192, -0.020]** | 0.00 |
| everyone under 50 | 43 | 0.67 | 0.53 | **-0.140 [-0.244, -0.047]** | 0.00 |
| **women under 50** | 17 | 0.65 (11) | 0.35 (6) | **-0.294 [-0.529, -0.059]** | 0.00 |

With an age band instead of the age: women under 50 -0.176 [-0.353, 0.000]. With age and sex hidden the same network
returns to 0.65. On top of the combined model the harm is smaller and uncertain (women under 50: 12 to 10 of 17,
-0.118 [-0.294, 0.000]). There is no overall gain to pay for either.

### Step 3, the single look at fold 10 and the photos (final = combined, current = `mixed`)
**Fold 10 is no longer a fresh test** (it was already used for the current model), and the photos are a subset of it.

| AUROC | Final | Current | Difference |
|---|---|---|---|
| fold 10, photo format, macro | 0.939 | 0.932 | **+0.007 [+0.004, +0.009]** |
| fold 10, photo format, MI | 0.931 | 0.903 | **+0.028 [+0.020, +0.037]** |
| fold 10, complete 10 s, macro | 0.939 | 0.923 | **+0.015 [+0.012, +0.019]** |
| 141 phone photos (48 records), macro | 0.910 | 0.885 | +0.025 [-0.003, +0.062] |
| 141 phone photos, MI | 0.801 | 0.730 | +0.071 [-0.016, +0.162] |
| fold 10, age and sex alone, macro | 0.693 | 0.932 | -0.239 [-0.256, -0.224] |

NORM (+0.008) and CD (+0.008) also improve on fold 10; STTC, HYP and AFIB do not change. On the photos no interval excludes 0.

MI by sex and age on fold 10, thresholds matched on fold 9 (overall specificity 0.845 current, 0.851 final):

| Group | MI / other | Sensitivity current -> final | Difference | Specificity current -> final |
|---|---|---|---|---|
| all | 550 / 1608 | 0.80 -> 0.86 | +0.064 [+0.034, +0.092] | 0.84 -> 0.85 |
| men under 40 | 6 / 128 | 0.17 -> 0.67 | too few | 0.96 -> 0.95 |
| men 40-64 | 111 / 426 | 0.77 -> 0.85 | +0.072 [+0.025, +0.125] | 0.91 -> 0.91 |
| men 65+ | 180 / 259 | 0.87 -> 0.91 | +0.044 [+0.011, +0.084] | 0.71 -> 0.73 |
| women under 40 | 1 / 149 | 0 -> 0 | too few | 0.99 -> 0.97 |
| women 40-64 | 53 / 270 | 0.58 -> 0.74 | +0.151 [+0.019, +0.283] | 0.89 -> 0.89 |
| women 65+ | 199 / 376 | 0.82 -> 0.86 | +0.040 [-0.005, +0.087] | 0.74 -> 0.76 |
| women under 50 | 13 / 233 | 0.54 -> 0.62 | +0.077 [-0.154, +0.308] | 0.97 -> 0.97 |

Both models, although blind to age and sex, still miss more infarction patterns in women and in younger people.

### Trade-off, final model (current model in brackets)
Thresholds from fold 9: `sensNN` / `specNN` = NN % sensitivity / specificity **for each class** there. Not a recommendation: the
operating point belongs to the cardiologist and the maintainer.

Fold 10, photo format:

| Rule | MI sensitivity | MI specificity | NORM records with an abnormal flag | Abnormal records with a flag |
|---|---|---|---|---|
| `sens95` | 0.93 (0.94) | 0.75 (0.63) | 0.49 (0.59) | 0.97 (0.97) |
| `sens90` | 0.89 (0.90) | 0.81 (0.73) | 0.32 (0.36) | 0.94 (0.94) |
| `spec90` | 0.80 (0.72) | 0.89 (0.89) | 0.18 (0.18) | 0.88 (0.85) |
| `f1` | 0.79 (0.79) | 0.90 (0.85) | 0.12 (0.15) | 0.84 (0.85) |
| `spec95` | 0.67 (0.61) | 0.94 (0.94) | 0.10 (0.08) | 0.78 (0.76) |

Phone photos (141 photos, 32 of NORM records; intervals are 0.2 to 0.6 wide):

| Rule | MI sensitivity | MI specificity | NORM photos with an abnormal flag | Abnormal photos with a flag |
|---|---|---|---|---|
| `sens95` | 0.91 (0.86) | 0.52 (0.44) | 23 (24) of 32 | 0.97 (0.98) |
| `sens90` | 0.91 (0.86) | 0.52 (0.44) | 21 (24) of 32 | 0.95 (0.95) |
| `spec90` | 0.88 (0.62) | 0.58 (0.68) | 18 (12) of 32 | 0.94 (0.86) |
| `f1` | 0.82 (0.77) | 0.59 (0.54) | **14 (12) of 32** | 0.92 (0.87) |
| `spec95` | 0.62 (0.52) | 0.75 (0.80) | 11 (9) of 32 | 0.85 (0.77) |

- With `f1` on fold 10, MI specificity gains 0.052 [0.039, 0.065] at equal sensitivity.
- **The phone photos do not show fewer false alarms**: 14 instead of 12 of 32 NORM photos, difference +0.06 [-0.10, +0.30].
- `spec90` / `spec95` are too loose for AFIB, which already has 99 % specificity at `f1`: part of their NORM flags are AFIB flags.
- False MI flags still concentrate on the same records (matched thresholds, fold 10): 35 % of AFIB records without MI (40 %
  before), 33 % of CD (34 %), 28 % of STTC (34 %), 6 % of NORM (5 %).

### Cost
24 runs, 147 minutes of GPU time (RTX 3060 Ti), none interrupted.

### Conclusions
1. **Age and sex: no.** Nothing gained overall, and a measurable loss of MI sensitivity in women under 50 for the current recipe.
2. **Hyperparameters: yes, one of them.** Reading each lead alone in the first layers explains nearly all the gain. The MI loss weight adds
   a little on fold 9 and could be luck. Kernel size, width, learning rate, photo share and auxiliary labels do not help.
3. The complete 10 s signal now scores as high as the photo format, which supports the "leads mixed too early" explanation.
