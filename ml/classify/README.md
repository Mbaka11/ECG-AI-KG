# ml/classify - disease-pattern classifier (proof of concept)

12-lead signal, or a digitised 3x4 page, -> six independent probabilities: NORM, MI, STTC, CD, HYP
(PTB-XL superclasses) and AFIB. It complements the rhythm rules in `ml/ecg_rules`, which cannot see
an infarction with a regular rhythm.

**Research output, decision support only, not a diagnosis.** No cardiologist has reviewed it. "No
finding" never means the ECG is normal. Walkthrough: `notebooks/05_disease_classifier.ipynb`.

## Run (from `ml/`, digitiser environment `data/third_party/venv-digitiser`)
```
python -m classify.download                                  # PTB-XL 1.0.3, 100 Hz, checksummed, resumable
python -m classify.train --name mixed_s0 --seed 0            # also mixed_s1 (--seed 1), mixed_s2 (--seed 2)
python -m classify.train --name full_s0 --p-photo 0          # reference: complete signals only
python -m classify.evaluate select                           # fold 9: model choice and thresholds
python -m classify.evaluate test                             # fold 10 and the phone photos
python -m classify.predict ../data/photo_work/sig/crop/IMG_9046.npz
python -m pytest tests/test_classify.py tests/test_classify_demo.py
```
In a git worktree, `data/` is missing: set `ECG_DATA_DIR=<main checkout>/data`.
Everything is written to `data/classifier/` (git-ignored). Training takes 6-9 minutes per run on an
RTX 3060 Ti.

## Second study: age, sex and hyperparameters
Plan, all results and deviations: [STUDY.md](STUDY.md). Walkthrough: `notebooks/06_classifier_age_sex.ipynb`.
- **Age and sex as inputs: no gain** (MI AUROC +0.002 [-0.001, +0.006] on fold 9), and MI sensitivity in women under 50 falls from
  11 to 6 of 17. The code accepts them (`age`, `sex`, `age_band`, all optional), but the proposed model does not use them.
- **Reading each lead alone in the first layers: a clear gain.** Fold 10, photo format: MI AUROC 0.903 -> 0.931, difference
  +0.028 [+0.020, +0.037]; MI specificity 0.85 -> 0.90 at the same sensitivity (0.79). Phone photos: MI AUROC 0.73 -> 0.80, difference
  +0.071 [-0.016, +0.162], not conclusive, and NORM photos with an abnormal flag do not decrease (14 against 12 of 32).
- The new model is in `data/classifier_v2/`, with the same files as `data/classifier/`. **The server uses it by default since
  2026-12-25**; set `ECG_CLASSIFIER_DIR` to `data/classifier` to go back to the first one.
```
python -m classify.study screen                              # 17 runs
python -m classify.study one leads 2
python -m classify.study combine leads mi3                   # 6 runs
python -m classify.compare screen
python -m classify.compare candidates demo leads combined combined_demo
python -m classify.compare candidates combined --against leads
python -m classify.compare subgroups mixed demo              # MI by sex and age
python -m classify.compare freeze combined                   # thresholds, fold 9
python -m classify.compare test                              # fold 10 and photos, refuses to run twice
```
Everything below describes the **first** model, `data/classifier/`.

## Method
- **Labels.** A listed SCP statement counts whatever its likelihood (0 means "not stated" in PTB-XL).
  Records without a diagnostic statement are *unknown* for the five superclasses and ignored there.
  Atrial flutter is not counted as AFIB.
- **Split.** Official folds: 1-8 train (17,418 records), 9 validation (2,183), 10 test (2,198). Patients of
  the 48 photographed records are barred from train and validation; all 48 are in fold 10 already, so
  no record had to be removed. The photo set is therefore a subset of the test fold.
- **Input.** 100 Hz, 10 s axis, 12 leads + 12 "known sample" masks. Photo format: 2.5 s per lead in page
  order plus lead II for 10 s (31 % of the samples). Per-lead median removed, then one fixed scale, so
  voltages survive.
- **Model.** 1D ResNet, 3.3 M parameters, from scratch, masked BCE, 40 epochs; 70 % of training samples in
  photo format, with digitiser-like distortions. Mean of three seeds (chosen on fold 9).
- **Thresholds**, from fold 9: `f1` (best F1) and `sens90` (catches 90 % of fold 9 positives).

## Results
Brackets: 95 % bootstrap intervals over patients (fold 10) or printed records (photos).

Fold 10, photo-format input, `f1` thresholds. Macro AUROC **0.932 [0.926, 0.939]**:

| Class | Positives | AUROC | Sensitivity | Specificity | PPV | F1 |
|---|---|---|---|---|---|---|
| NORM | 963 / 2158 | 0.94 [0.93, 0.95] | 0.91 [0.89, 0.92] | 0.83 [0.81, 0.85] | 0.81 [0.79, 0.84] | 0.86 [0.84, 0.87] |
| MI | 550 / 2158 | 0.90 [0.89, 0.92] | 0.79 [0.76, 0.83] | 0.85 [0.83, 0.86] | 0.64 [0.60, 0.68] | 0.71 [0.68, 0.74] |
| STTC | 521 / 2158 | 0.94 [0.92, 0.95] | 0.82 [0.78, 0.85] | 0.90 [0.88, 0.92] | 0.72 [0.69, 0.76] | 0.77 [0.74, 0.80] |
| CD | 496 / 2158 | 0.92 [0.91, 0.94] | 0.73 [0.69, 0.77] | 0.94 [0.93, 0.95] | 0.79 [0.75, 0.83] | 0.76 [0.73, 0.79] |
| HYP | 262 / 2158 | 0.90 [0.88, 0.92] | 0.66 [0.60, 0.71] | 0.93 [0.92, 0.94] | 0.57 [0.51, 0.62] | 0.61 [0.56, 0.65] |
| AFIB | 152 / 2198 | 0.99 [0.97, 1.00] | 0.93 [0.88, 0.97] | 0.99 [0.99, 1.00] | 0.90 [0.85, 0.95] | 0.92 [0.88, 0.95] |

With `sens90`, MI sensitivity is 0.90 [0.87, 0.92] at specificity 0.73 and PPV 0.54.

Complete 10 s input: macro AUROC 0.923 [0.916, 0.930]. The reference trained on complete signals only gets
0.919 there, but 0.904 on photo format: training on the photo format gains 0.028 [0.024, 0.032].

Phone photos (`crop`, 141 photos of 48 records; 44 records have superclass labels):

| | Macro AUROC |
|---|---|
| digitised photo | 0.885 [0.827, 0.933] |
| true signal, same records and format | 0.888 [0.835, 0.936] |
| difference | -0.004 [-0.018, +0.007] |

The yes/no answer is the same from the photo and from the true signal in 95-99 % of the photos, depending on
the class (86 % over the 6 folded photos). On this set MI is weak from **either** source: AUROC 0.73
[0.58, 0.87], sensitivity 0.77, specificity 0.54.

MI photos that the rhythm rules coloured GREEN: 30 (11 records); 24 get the MI flag (27 with `sens90`). The cost:
12 of the 32 photos of NORM records get at least one abnormal flag (24 with `sens90`).

## Limits
- MI means an infarction pattern, recent **or old**. This is not a STEMI or acute-occlusion detector.
- One German dataset (1989-1996). Not tested on another hospital, nor on Kyrgyz ECGs.
- 48 printed records, chosen to be rich in disease: wide intervals, and PPV there is not a real-life PPV.
- False MI flags on the photo set come mostly from AF, bundle branch block, tachycardia and WPW records.
- The complete signal scores slightly *below* the photo format. Checked on fold 9: no leak (hidden samples have
  no effect, shuffled records give chance), and reading the complete signal as four photo-like views recovers the
  gap. Likely cause: 12 simultaneous leads are squeezed too early in the first layer. The second study supports it (0.939 for
  both formats once each lead is read alone first).
- Only 3x4 pages at 25 mm/s and 10 mm/mV. VT/VF and complete AV block are not outputs.
- `digitised_to_input` repairs one digitiser artefact (a short lead returned as 5000 stretched samples; lead aVR in
  23 of the 141 photos). It was found by comparing photo signals with the true ones, without looking at labels
  or predictions, but it was developed on the photo set.
- Protocol differences ([PROTOCOL](../../docs/eval/PROTOCOL.md)): PTB-XL superclasses instead of the final finding
  list, no external test set, no abstention rule. Results by sex and age: STUDY.md.
