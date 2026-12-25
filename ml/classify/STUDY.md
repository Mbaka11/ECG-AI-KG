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
