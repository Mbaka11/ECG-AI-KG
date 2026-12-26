# Late-fusion study on MIMIC: the plan

Written 2026-12-25, **before any access to the data and before any result**. The plan is not edited after the first run on real
data: results go in a new section below, and every change of plan goes under *Deviations* with its reason. The numbers fixed here
(windows, budgets, limits) are study choices, **not clinical thresholds**.

Background: [ADR 0008](../../docs/adr/0008-clinical-profile-fusion.md), [research 17](../../docs/research/17-clinical-risk-fusion.md),
access and rules: [research 18](../../docs/research/18-mimic-access.md).

## 1. Question
Among adults who get an ECG near arrival in an emergency department: does adding what a feldsher can ask or measure (age, sex,
main symptom, blood pressure, pulse, SpO2) to the outputs of our existing ECG network find more acute infarctions
**than the ECG network alone, for the same number of alerts**?

"No" is an acceptable answer. The ECG network is not retrained. A positive answer allows the next study, not use on patients.

## 2. Data
| Need | Table | Used for |
|---|---|---|
| Visits | MIMIC-IV-ED 2.2 `edstays`, `triage` | arrival time, sex, complaint, vital signs |
| Outcome | MIMIC-IV-ED `diagnosis`, MIMIC-IV 2.2 `hosp/diagnoses_icd` | diagnosis codes |
| Age | MIMIC-IV 2.2 `hosp/patients` | age at the visit |
| ECG | MIMIC-IV-ECG 1.0 `record_list.csv` and the signal files | network input |

Version 2.2 of MIMIC-IV, not 3.1: the ECG module was derived from 2.2, and 2.2 was released together with MIMIC-IV-ED 2.2.

## 3. Cohort
1. Every emergency visit of an adult (18 or over).
2. With an ECG from **30 minutes before to 90 minutes after** arrival; the **first** one only. The machine's clock is not synchronised
   with the hospital's, hence the margin before arrival. An ECG that fits two visits goes to the nearest arrival.
3. Outcome known: at least one diagnosis code; for admitted patients, codes of that admission. Patients who left before the end of
   care are excluded: no code does not mean no infarction.
4. The complaint must not give the diagnosis away ("STEMI", "abnormal EKG", "elevated troponin"). Those visits are often transfers
   from another hospital. They are left out of the main analysis and added back in a robustness check.
5. All complaints are kept, not only chest pain: infarction without chest pain is the case where help is most needed.
6. A patient may have several visits. All are kept; intervals and the split are by patient.

The number of visits left after each step is reported (rounded).

## 4. Inputs
**Candidates**: everything a feldsher can know without a laboratory **and** that MIMIC has. Section 8 says how the final list is chosen.

| Input | Source | Form |
|---|---|---|
| Six network outputs, always used | first ECG, **photo format** (2.5 s per lead plus lead II) | log-odds |
| Age, sex | `patients`, `edstays` | number, two groups |
| Six symptoms: chest pain, breathlessness, fainting, palpitations, weakness or dizziness, pain equivalent (upper belly, arm, jaw) | `chiefcomplaint`, by local written rules | yes / no / not known |
| Blood pressure (two numbers), pulse, SpO2, breathing rate, temperature, pain from 0 to 10 | `triage` | number / not measured |

**Not used, on purpose**

| Left out | Reason |
|---|---|
| Troponin and any laboratory value | not available at a FAP |
| Triage level (`acuity`) | judgement of a trained nurse who may have seen the ECG; "STEMI" is itself a level 1 criterion |
| Diagnosis codes as medical history, old infarction included | codes are written after the visit |
| Treatment, disposition, later vital signs, later ECGs | happen after the decision we want to help |
| Machine ECG report | another algorithm's answer |
| Race, arrival by ambulance | not relevant for Kyrgyzstan, or describes the Boston system |
| Onset time, pain type, radiation, sweating, earlier disease | would be useful, but MIMIC has them at best in free text |

## 5. Outcome
**Main: acute infarction** = any ED or hospital code of the visit: ICD-10 I21 or I22; ICD-9 410, except 410.x2 (later episode of care).

Weaknesses, all accepted and reported:
- Billing codes, not a review of troponin and angiography by experts. Some cases are wrong both ways.
- An infarction that started **after** admission is counted too: the tables have no "present on arrival" mark.
- ICD-10 calls an infarction acute for up to four weeks: a recent, already treated one can be counted.
- Type 2 infarction (from fast AF, bleeding, sepsis) has its own code only in recent years and hides in I21 before.
- **Old infarction** (I25.2, 412) is not an event. But our network's MI output means "recent *or old*", so these patients are expected
  false alarms. They are analysed separately.
- An infarction sent home without a code is a hidden negative. Troponin was not measured in everyone.

Robustness outcomes: first-listed code only; without I21.A; with unstable angina added (I20.0, 411.1).

## 6. Traps and how each one is closed
| Trap | Measure |
|---|---|
| Same patient in two groups | split by a hash of the patient number; the code stops if it finds one on two sides |
| Codes, treatment or later facts among the inputs | those columns are never loaded, or are removed from the study table |
| Diagnosis written as the complaint | excluded from the main analysis (3.4) |
| Later ECG, after the diagnosis or the stent | first ECG in the window only |
| **"Missing" that means "too ill to be measured"** in Boston, but "no cuff" in a village | every training visit is also shown with answers removed at random |
| Complaint does not mention a symptom | "not known", never "no". Real "no" answers are rare in MIMIC, so their weight will be poorly learned |
| Network trained on the test patients | the present network learned from PTB-XL, another hospital. **If a network pre-trained on MIMIC-IV-ECG is used instead, the validation and test patients of this study (`split_of`) must be left out of its pre-training** |
| Choosing after looking | constants are in the code before the data; `study.py test` refuses to run twice |

## 7. Split
By patient: 70 % train, 15 % validation (regularisation strength, alert thresholds), 15 % test (opened once).

## 8. Pipeline and choice of the fields

| Step | What is done | On which patients | Command |
|---|---|---|---|
| Data checks and exploration | missing and impossible values, ranges (5-95 %, never minimum or maximum), symptoms, infarction by age and sex, time of the ECG | train | `fusion.explore` |
| Units and outliers | impossible values become "not measured"; temperatures of 86-110 read as Fahrenheit; diastolic at or above systolic: both dropped; the rest is held within 4 scales, so that one wrong number cannot decide | fixed rules | `fusion.cohort` |
| Missing values | never guessed: neutral value plus an "unknown" flag, and random gaps added in training | fixed rules | `model.py` |
| Complaints to symptoms | local written rules; 300 complaints read by the maintainer alone; the rules may be corrected **before** `fusion.select`, and each correction is noted under Deviations | train | `fusion.explore --complaints` |
| Choice of the fields | below | train | `fusion.select` |
| Tuning, alert thresholds, study of errors | L2 strength, number of trees | validation | `fusion.study fit` |
| Final measures, calibration, error table | once | test | `fusion.study test` |

**Choice of the fields.** The unit is a field of the form, not a column.
1. **Knowledge first**: only the candidates of section 4.
2. **By hand**: the short list = the app's quick form of [research 17](../../docs/research/17-clinical-risk-fusion.md) (age, sex, chest pain, breathlessness, fainting, palpitations,
   weakness or dizziness; 13 s).
3. **By the data**: L1 logistic regression. The ECG outputs are nearly free of the penalty, so a field survives only for what it adds to the ECG. The penalty is the strongest one within one standard
   error of the best in 5-fold cross-validation by patient. A field is kept if it survives in **at least 80 % of 100 random halves of the patients**.
   (Halves, not bootstrap samples: on four invented tables, bootstrap kept 6 useless fields and halves kept 1.)
4. **Size of the form**: **14 seconds at most**, plus one for "none of these", using the seconds per field of research 17 (chest pain 3, age 4, blood pressure 6...). In practice 4 to 7 fields. The most stable enter first.
   Seconds are estimates, and the time to *take* a blood pressure is not in them.
5. **Which list wins**: the data-chosen list replaces the short list only if its log loss is better by more than one standard error, in 5 folds where the whole selection is
   repeated without the patients used to judge it. Otherwise the short list stays.

Elastic net is not used: its main advantage is with groups of similar inputs, and the only such group here (the two pressures) is already one field.
All of this happens inside the training patients. Validation and test patients play no part in it.

## 9. Models
L2-regularised logistic regressions (20 to 40 numbers, no interaction), except the last two.

| Name | Inputs |
|---|---|
| ECG alone | six network outputs, refitted to this outcome, so that a gain cannot come from recalibration only |
| Age and sex alone | |
| Clinical alone | the chosen fields |
| **Fusion** | six network outputs and the chosen fields |
| Fusion, long form | six network outputs and all candidates: what would a longer form bring? |
| Fusion, trees | same inputs as the fusion, gradient boosting: what do straight lines cost? |
| Simple score | 0-6 points, nothing fitted: age 45+/65+, main symptom, ECG flags. In the spirit of HEAR but **not** HEAR |

HEAR itself cannot be computed: risk factors and the quality of the pain are missing.

The trees are a **check, not a candidate**. If they beat the fusion by 0.02 of AUROC or more, interval above 0, straight lines cost something real: the next plan would add a few bends
(slow *and* fast pulse, low pressure) and test them on new patients. The product does not switch to trees because of this study.

**Alert policies.** The fusion may only add alerts: `alert = ECG flag OR fusion above its threshold`. The ECG flag is the network's MI output
above its present threshold. The fusion threshold is set on validation so that it adds **at most 5 alerts per 100 visits**. Because adding alerts always
raises sensitivity, the fair opponent is the ECG alone allowed the **same number of extra alerts**.

## 10. Measures
AUROC of each model and paired differences; sensitivity and alert rate of each policy; calibration (observed/expected, slope,
predicted against observed in five groups of risk). If the slope is outside 0.8-1.25, the score may be used to order patients only.
**Error analysis**: who is missed and who is alerted for nothing, by sex, age, symptom, old-infarction code and ECG finding. Validation errors may be studied to improve the model before the
test; test errors are only described.
95 % intervals: 1000 bootstrap samples of whole patients. One main comparison (fusion against ECG alone); the rest is descriptive.

Subgroups: **women under 50**, women 50 and over, men, **75 and over**, chest pain, no chest pain mentioned. The two in bold are watched: age and sex inside
the network lowered MI sensitivity in women under 50 from 11 to 6 of 17 ([STUDY](../classify/STUDY.md)). The same harm is likely here,
because age and sex push young women down.

Robustness: no vital signs; no SpO2 (altitude lowers it in Kyrgyzstan, Boston is at sea level); first visit only; complaints that give the
answer away; other outcomes; complete 10 s ECG (`--format full`); simulated digitiser errors (`--format photo_noisy`).

## 11. Decision rules
Applied by code (`verdict` in `study.py`), on the photo format.

0. Fewer than 100 infarctions in the test group: **no conclusion**.
1. AUROC gain over the ECG alone of at least **0.02**, with an interval above 0.
2. Better than age+sex alone, clinical alone and the simple score, intervals above 0.
3. More infarctions caught than by the ECG alone with the same extra alerts, interval above 0.
4. In each watched group, sensitivity against that same opponent: a loss above **0.05** = harmed; the lower end of the interval below
   -0.05 = not decided. "Not decided" is never read as "safe".

| Result | Meaning |
|---|---|
| 1, 2, 3 and 4 hold | positive: go on to external validation, then silent mode in Kyrgyzstan with ethics approval |
| 1, 2, 3 hold, 4 does not | a gain whose safety is not shown: not used; more data for that group |
| any of 1-3 fails | **negative** |

**What a negative result looks like.** The gain is below 0.02, or its interval touches 0; or the fusion only equals "clinical alone", which would mean that the ECG
network brings nothing here; or the gain disappears without vital signs, which FAPs may not have. Then the product keeps the ECG network and the written rules, the
fusion is not added, and the result is published in this file. No second attempt on the same test patients.

## 12. What this study cannot show
- **PTB-XL to MIMIC.** The network learned from German ECGs of 1989-1996 read by cardiologists; here it meets other machines, filters and patients, and another
  target (a discharge code, not an ECG pattern). A drop of its AUROC is expected and is itself a useful result.
- **Boston to a Kyrgyz village.** Other frequency of infarction, ages, altitude, delays and treatment. Percentages will not carry over: only an order of cases might,
  after local recalibration. No percentage is shown to users.
- **Hospital nurse to feldsher.** The complaint is a short English note, not answers to our form. "No" is almost never recorded.
- **Selection.** These patients got an ECG because somebody was worried.
- **Digital signal to photo.** The photo format hides samples but the signal stays clean. `photo_noisy` imitates digitiser errors; only real photos can confirm.
- **Infarction only.** The study says nothing on rhythm, where the written rules stay in charge.

## 13. Optional comparison arm: one joint network with two outputs
Added 2026-12-25 at the maintainer's request, also before any data. It is one idea to compare, **optional and not the default**. The study is complete without it:
[ADR 0008](../../docs/adr/0008-clinical-profile-fusion.md) accepts it only if it clearly beats the late fusion.

**Network** (`joint.py`). ECG branch = the present network, starting from its weights. Patient branch = two small layers on the same answers and
"unknown" flags as the late fusion. They are joined just before the last layer. Two outputs: the six ECG patterns, and acute infarction.
The patterns are read from the ECG features **before** the join, so that age and sex cannot change them (section 10 gives the reason).

**Training.** Same visits, split, first ECG, photo format and outcome. MIMIC has no labels of the PTB-XL kind and PTB-XL has no outcome, so batches mix both sources
and each row trains the output it knows; without PTB-XL the network would forget the patterns. PTB-XL folds 1-8 only. Answers are removed at random, as in 6.
Fixed: 10 epochs, learning rate 1e-4 for the ECG branch and 1e-3 for the new layers, equal loss weights, three seeds averaged, best epoch by validation log loss.
No search over settings. The raise-only policy and the budget of 5 extra alerts per 100 visits are the same.

**What it needs**
| | Late fusion | Joint network |
|---|---|---|
| Tables | section 2 | the same |
| MIMIC ECG signals | yes, read once to get six numbers per ECG | **yes, the same files, but read at every epoch** |
| Other data | none | PTB-XL, already here |
| Disk | about 16 GB if there are 130,000 ECGs (120 kB each) | the same, plus about 3 GB for a copy at 100 Hz |
| Graphics card | not needed | about 10-15 min per seed, so 30-45 min for three |

These are estimates. 130,000 is the order of size of MDS-ED (129,095 ECGs); our cohort is not counted yet. The time is extrapolated from our own runs (17,418 records x 40 epochs in 6-9 min
on the RTX 3060 Ti, so about 1,300-1,900 ECGs per second) for 91,000 + 17,418 ECGs x 10 epochs, without the time to prepare the files.
**Local graphics card only**: a cloud notebook such as Colab would send protected data to a third party.

**Order.** The joint network must be trained, and its comparison added to `study.py`, **before** the test patients are opened, so that all models are read in the same single look.
If it is not ready, the test waits or this arm is dropped; the test patients are not reused for it.

**Decision rule, fixed now.** Opponent: the late fusion, same test patients, photo format, paired bootstrap by patient. The joint network is a candidate only if **all** hold:
1. At least 100 infarctions in the test group.
2. AUROC gain over the late fusion of at least **0.02**, interval above 0.
3. More infarctions caught than by the late fusion with the same extra alerts, interval above 0.
4. **Women under 50**, and 75 and over: sensitivity against the late fusion not lower by more than 0.05, and the lower end of the interval not below -0.05. Too few cases to tell = **fails**.
5. The six patterns are not damaged: on PTB-XL fold 9, macro and MI AUROC not worse than the present network by more than 0.005 (lower end of the interval).
6. The gain does not vanish (stays above 0) with simulated digitiser errors, and without vital signs.

Any failure: the late fusion stays, being smaller, readable and able to run on the phone without a new network. If all hold, the joint network still needs the same win on
**external** data, as ADR 0008 asks: MIMIC's own test patients are not external. In both cases it may only raise the urgency.

What we expect: the ECG branch may adapt to the discharge diagnosis, which the late fusion cannot do. That is a possible gain, and also the danger: it can learn Boston's machines and habits.

## Results
None yet.

## Deviations
None yet.
