# ml/fusion - ECG network + patient answers (prepared, not yet run on real data)

Late fusion: a small logistic regression on the six outputs of the [ECG network](../classify/README.md), age, sex, symptoms and vital signs.
Prepared for MIMIC; the plan and the decision rules are in [STUDY.md](STUDY.md), access in [research 18](../../docs/research/18-mimic-access.md).

**Research only.** Nothing here is connected to the server or the app. It has only been run on invented data.

## Architecture
```mermaid
flowchart LR
    photo[Photo of the paper ECG] --> dig[Digitiser] --> sig[12-lead signal]
    sig --> rules[Rhythm rules<br/>ml/ecg_rules]
    sig --> net[ECG network<br/>ml/classify, unchanged]
    form[Patient answers<br/>age, sex, symptoms, perhaps<br/>blood pressure, pulse, SpO2<br/>yes / no / not known] --> written[Symptom-and-ECG rules<br/>ADR 0008, drafts, not built]
    form --> fusion[Late fusion<br/>ml/fusion<br/>small logistic regression]
    net -- 6 outputs --> fusion
    net -- findings --> written
    rules --> max{{Urgency =<br/>the highest level}}
    net --> max
    written -.-> max
    fusion -. later, only if the study is positive:<br/>can raise, never lower .-> max
    max --> result[Result, with its reasons]
```
Solid lines into the last step exist today; dotted lines do not. A photo that cannot be read stays grey. For this study MIMIC replaces the first two
boxes: its digital ECG is reduced to what a photographed page would show.

## How one training row is built
MIMIC is a set of tables from one Boston hospital. The ECGs are in it too, as a separate module, and **the same patient has the same number everywhere**. So each row joins, for one real person
on one day, the ECG, the answers and what the doctors concluded.

| Time order | What | Table | Joined by | Becomes |
|---|---|---|---|---|
| 1. arrival | visit, sex | `ed/edstays` | - (one row per visit, `stay_id`) | the row itself |
| 1. arrival | age | `hosp/patients` | `subject_id` (patient) | input |
| 2. first minutes | complaint, blood pressure, pulse, SpO2... | `ed/triage` | `stay_id` (visit) | inputs |
| 3. -30 to +90 min | first ECG | `ecg/record_list` + signal | `subject_id` **and time**: the ECG has no visit number | our network turns it into six inputs |
| 4. after the visit | diagnosis codes | `ed/diagnosis` | `stay_id` | **label** |
| 5. after the hospital stay | diagnosis codes | `hosp/diagnoses_icd` | `hadm_id` (admission) | **label** |

An invented row:

| age | sex | chest pain | sbp | pulse | p_MI | p_AFIB | ... | **ami** |
|---|---|---|---|---|---|---|---|---|
| 67 | female | yes | not measured | 96 | 0.41 | 0.02 | ... | **1** |

- **Label**: 1 if the doctors coded an acute infarction for that visit or the stay that followed, 0 if not. The label is not an urgency colour: MIMIC has none that fits our use.
- Steps 1-3 may be inputs, steps 4-5 never: they are the future at the moment of the ECG.
- **Two trainings, two data sets.** The ECG network learned ECG patterns on PTB-XL (ECGs, no symptoms) and does not change. The small model learns on MIMIC how much weight to give to each
  network output and each answer. PTB-XL patients and MIMIC patients are never mixed in one row.

## Before you start: privacy
- Keep MIMIC **outside** this repository and outside synchronised folders (OneDrive, Dropbox). The scripts refuse any folder inside a git tree.
- **Run the scripts yourself, in a terminal that no AI assistant can read.** Do not open the tables, `cohort.csv`, `ecg_*.csv`, `PRIVATE_complaints.csv` or notebooks on them with an
  assistant active. No assistant session should have the MIMIC folder in its reach.
- The scripts print rounded counts, hide counts under 10, and hide the text of unexpected errors. Read the output yourself before sharing it.

## Folder layout
```
MIMIC_DIR/                      e.g. E:/mimic, not in a git repository
  ed/    edstays.csv.gz  triage.csv.gz  diagnosis.csv.gz        MIMIC-IV-ED 2.2, folder ed/
  hosp/  patients.csv.gz  diagnoses_icd.csv.gz                  MIMIC-IV 2.2, folder hosp/
  ecg/   record_list.csv  files/p1000/...                       MIMIC-IV-ECG 1.0
  fusion_out/                   written by the scripts (or MIMIC_OUT)
```

## Run (from `ml/`, environment `data/third_party/venv-digitiser`)
```
$env:MIMIC_DIR = "E:/mimic"                  (PowerShell)
python -m fusion.cohort                      study table, and the list of ECG files to fetch
curl.exe --create-dirs --fail --remove-on-error --output-dir E:/mimic/ecg -K E:/mimic/fusion_out/ecg_files.txt
python -m fusion.explore --complaints        data checks, and a private sample of complaints to read alone
python -m fusion.ecg                         network outputs, resumable
python -m fusion.select                      which fields the form needs (training patients)
python -m fusion.study fit                   train and validation patients
python -m fusion.study test                  test patients, once
```
Weights: `data/classifier_v2` of the checkout, or `ECG_CLASSIFIER_DIR`. If the download stops, run `fusion.cohort` again: it lists only the files
still missing. Only the listed ECGs are needed, about 120 kB each, not the complete 90 GB.
The ECG step handled about 25 ECGs per second on four processor threads (invented signals); it uses the graphics card if there is one.

**Try it without any data** (invented tables and signals):
```
python -m fusion.synthetic C:/temp/fake_mimic --visits 3000
```
then the commands above with `MIMIC_DIR` set to that folder, without the `curl` line. Tests: `python -m pytest tests/test_fusion.py`.

## Files
| File | Role |
|---|---|
| `safe.py` | allowed folders, rounded counts, silent errors |
| `tables.py` | reads only the columns we need |
| `complaint.py` | complaint text to yes / no / not known, local rules |
| `cohort.py` | visits, first ECG, outcome, split |
| `ecg.py` | WFDB record to network input to six outputs |
| `explore.py` | missing and impossible values, ranges, symptoms (training patients, aggregates) |
| `select.py` | choice of the fields, inside the training patients |
| `model.py` | inputs, logistic regressions, gradient-boosting check, "raise only" policy |
| `study.py` | fit, single test, calibration, errors, subgroups, decision rules |
| `joint.py` | optional comparison arm: one network, two outputs (model and loss only, not trained; STUDY.md section 13) |
| `synthetic.py` | invented data |

## Limits
- Column names come from the documentation; no real file was opened. Expect small surprises (lead names, odd records): they are counted, not hidden.
- The complaint rules were written without seeing a real complaint. Check them locally on a sample and record any change in STUDY.md **before** the fit.
- Effects are straight lines: a very slow *and* a very fast pulse cannot both raise the score.
