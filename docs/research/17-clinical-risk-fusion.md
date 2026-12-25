# Research 17 - Combining the ECG network with the patient's clinical profile

Date accessed for all sources: 2026-12-25. Status: draft for the developer. **Nothing here is clinical guidance
until a cardiologist reviews it** (AGENTS.md). Decision proposed in [ADR 0008](../adr/0008-clinical-profile-fusion.md).

Labels: **[V] verified** = I read the claim in the paper's abstract or full text, the official page or the protocol itself;
**[P] partly verified** = seen only through a search result, a page summary or a secondary copy;
**[U] unverified** = not checked. **Inference** = my own reasoning.

## Summary in plain words

**Does it exist?** Yes, both halves. Scores that turn age, symptoms and history into a risk group have been used for
25 years (HEART, TIMI, GRACE...). Networks that read the ECG together with a few clinical facts exist too, and they
usually do better: in a Swedish study of about 104,500 patients with chest pain or breathlessness, adding age, sex and
two symptoms raised the AUROC for acute infarction from 0.77 to 0.83.

**Is it a good idea?** Yes, with two limits. First, the best-known scores need a troponin blood test, which a FAP does
not have. The versions without it rank patients reasonably but cannot safely send anyone home, and a 2024 review of
primary care found that none of them beat the doctor's own judgement. Second, no score or model was checked in Kyrgyzstan
or by feldshers, so we must not show a percentage.

**How should it be done?** For the MVP: *rules, not a second network*. The app asks a few questions, and written rules
taken from the Kyrgyz protocols raise the urgency when symptoms and ECG together are worrying. The Kyrgyz NSTE-ACS
protocol already contains a table that does this. The app shows *why* it raised the level, never a number. Later: a
small statistical model that takes the ECG network's outputs plus the answers, trained on hospital data that has both,
then checked on Kyrgyz patients before anyone sees it.

**Will it fix the false alarms?** Not by itself. If clinical answers may only *raise* the level, the 119 yellow
results out of 149 photos stay yellow. What we gain is an order inside yellow ("act first" or not) and fewer
missed emergencies. Reducing the yellow count is a job for the ECG thresholds. We also cannot measure the gain
on our photo set: PTB-XL has no symptoms.

**Quick and detailed parts?** Good idea: about 15 seconds, then about one minute. Both can work offline, because
the calculation is a handful of comparisons. Keeping it on the phone is also better for privacy.

## 1. Existing scores and models

### 1.1 Three different questions

| Question | Tools | Use for us |
|---|---|---|
| A. Is an acute coronary syndrome (ACS) happening now, or a major event within about 6 weeks? | HEART family, EDACS, HE-MACS, Bruins Slot, ACI-TIPI | The right question |
| B. ACS is already diagnosed: how bad will it be? | GRACE, TIMI, the clinical table in the KR protocol | Hospital question; the KR table still says which signs are dangerous |
| C. Is there chronic coronary disease, or what is the 10-year risk? | Marburg, INTERCHEST, ESC pre-test probability, SCORE2, WHO charts | **Not** for triage of an acute patient |

A low answer to question C never means "not happening now".

### 1.2 Table of scores

MACE = major adverse cardiac events (death, infarction, usually revascularisation). Se/Sp = sensitivity/specificity.
"FAP" = usable at a feldsher point with an ECG and no laboratory.

| Score | Exact question | Inputs | Without troponin? | Validation and performance | FAP? |
|---|---|---|---|---|---|
| **HEART** | MACE within 6 weeks, chest pain in the emergency department (ED) | History, ECG, age, risk factors, troponin | No | [10 Dutch hospitals, n=2,440](https://pubmed.ncbi.nlm.nih.gov/23465250/): C 0.83; MACE 1.7 % at 0-3 points, 50.1 % at 7-10 [V] | No |
| **HEAR** (HEART minus troponin) | Very low risk of 30-day MACE | History, ECG, age, risk factors | **Yes** | [US, n=4,979](https://pubmed.ncbi.nlm.nih.gov/32753395/): 0-1 points in 9 %, Se 97.8 % [V]. [UK, n=629](https://pubmed.ncbi.nlm.nih.gov/34753776/): Se 97.6 % (87.7-99.9) [V]. ED clinicians | Partly: ranking only |
| **Simplified HEART** (same four items) | 6-week MACE, urgent primary care | Same | **Yes** | [Dutch out-of-hours GPs, n=664, only 32 events, retrospective](https://pubmed.ncbi.nlm.nih.gov/33405015/): C 0.86 (0.80-0.91); >=2 points: Se 97 %, Sp 52 %, PPV 9 % [V] | **Closest setting**; not validated by feldshers |
| **HEART-GP** | Same | Same + doctor's "sense of alarm" | **Yes** | Same study: C 0.90 (0.85-0.95) [V]. The authors doubt that the version without the alarm item adds value for GPs [V] | Partly: a feldsher's "alarm" is untested |
| **HE-MACS** | ACS within 30 days, ED | Age, sex, systolic BP, 5 history items, ECG | **Yes** | [Derived n=796; validated n=474 and 659](https://pubmed.ncbi.nlm.nih.gov/30289775/): AUC 0.78 and 0.73, Se 99.5 % for "very low risk", which covers only 9.4 % of patients [V]. UK trial data: Se 100 % (91.6-100) [V] | Partly. Needs a phone calculation; coefficients not read |
| **Marburg Heart Score** | Is **coronary disease** the cause of the pain (GP) | Age/sex, known vascular disease, worse on exertion, not reproduced by palpation, patient thinks it is the heart | **Yes**, and no ECG | [External, 56 German GPs, n=844](https://pubmed.ncbi.nlm.nih.gov/22687234/): AUC 0.84, Se 89 %, Sp 64 % [V]. [Out-of-hours, n=1,433, major events](https://pubmed.ncbi.nlm.nih.gov/36580267/): C 0.74 [V] | Partly: stable pain. 11 % of cases missed at the usual cut-off |
| **INTERCHEST** | Same as Marburg | Age/sex, CAD history, exertion, pressure, palpation, doctor suspects something serious | **Yes**, and no ECG | [Pooled, 5 studies, n=3,099](https://pubmed.ncbi.nlm.nih.gov/27773828/): AUC 0.84 [V]. Out-of-hours: C 0.76 [V] | Partly, same limit |
| **Bruins Slot / Grijseels** | ACS, suspected by GP | Symptoms, sex, history (ECG in Grijseels) | **Yes** | [n=298](https://pubmed.ncbi.nlm.nih.gov/21239470/): AUC 0.66, against 0.75 for the GP alone [V]. [Review](https://pubmed.ncbi.nlm.nih.gov/30819715/): Se 97 %/Sp 10 %; Se 91 %/Sp 37 % [V] | No: weaker than judgement |
| **ACI-TIPI** | Acute ischaemia now | Age, sex, chest pain, ECG measurements [U] | **Yes** | [n=144](https://pubmed.ncbi.nlm.nih.gov/21801452/): C 0.69 for 30-day MACE [V] | No: built into ECG machines |
| **EDACS** | MACE, early discharge | Age, sex, symptoms, risk factors [U], then ECG and two troponins [V] | No, in the validated pathway | [n=1,974 and 608](https://pubmed.ncbi.nlm.nih.gov/24428678/): Se 99-100 % **with** ECG and troponin [V] | No |
| **preHEART** | Infarction or death within 3 days, ambulance | History, ECG, age, sex, point-of-care troponin | No | [n=1,208, validated n=435](https://pubmed.ncbi.nlm.nih.gov/34373266/): AUC 0.85, NPV 99.3 % [V] | No, unless FAPs get test strips |
| **Swedish ambulance model** | Time-critical diagnosis | Age, sex, history, symptoms, ST depression, troponin T | No | [n=2,578](https://pubmed.ncbi.nlm.nih.gov/34662785/): AUC 0.85 high-risk model, internal test only [V] | No; useful list of questions |
| **TIMI (UA/NSTEMI)** | 14-day events in **diagnosed** ACS | 7 items incl. cardiac markers | No | [Two trials](https://pubmed.ncbi.nlm.nih.gov/10938172/): 4.7 % to 40.9 % events [V]; C 0.75 for chest pain in the HEART study [V] | No |
| **GRACE** | Death or infarction up to 6 months in **diagnosed** ACS | Age, BP, Killip class, creatinine, markers, ST shift... | No, as published | [n=43,810](https://pubmed.ncbi.nlm.nih.gov/17032691/): C 0.81 death, 0.73 death/MI [V] | No; needs creatinine |
| **SCORE2** | 10-year first cardiovascular event, 40-69 y, no prior CVD | Age, sex, smoking, SBP, cholesterol | Not relevant | [Validated in 25 cohorts](https://pubmed.ncbi.nlm.nih.gov/34120177/): C 0.67-0.81 [V] | **Wrong question** |
| **WHO risk charts** | 10-year risk, 40-80 y, calibrated for 21 regions incl. Central Asia | Age, sex, smoking, SBP, diabetes, cholesterol; a version without laboratory uses BMI [P] | Not relevant | [C 0.69-0.83](https://pubmed.ncbi.nlm.nih.gov/31488387/) [V] | **Wrong question** for triage; useful for prevention |

Not studied: ESC pre-test probability tables for stable chest pain (question C) [U].

### 1.3 What the evidence says about scores without troponin

- A [2024 systematic review of primary care](https://pubmed.ncbi.nlm.nih.gov/39313342/) covers seven rules without troponin:
  sensitivity 75-97 %, none better than the GP alone, not recommended as standalone tools to rule out ACS [V].
- [JAMA 2015](https://pubmed.ncbi.nlm.nih.gov/26547467/) (58 studies): history, examination and ECG alone neither confirm nor
  exclude ACS [V]. So a clinical part may **raise** suspicion, but nothing supports using it to reassure.
- Single facts are weak. Likelihood ratios (LR; 1 = no information):

| Finding | LR | Source |
|---|---|---|
| Pain radiating to both arms | 2.6 (1.8-3.7) for ACS | JAMA 2015 [V] |
| Peripheral arterial disease | 2.7 (1.5-4.8) | JAMA 2015 [V] |
| ST depression on the ECG | 5.3 (2.1-8.6) | JAMA 2015 [V] |
| Sweating | 2.9 (2.0-4.2) for infarction | [BJGP 2008 meta-analysis](https://pubmed.ncbi.nlm.nih.gov/18307844/) [V] |
| Hypotension | 3.1 for infarction | [JAMA 1998](https://pubmed.ncbi.nlm.nih.gov/9786377/) [V] |
| Chest wall tender on palpation | 0.23 (0.18-0.29) for infarction | BJGP 2008 [V]; can only lower suspicion |

- **Absence of chest pain proves nothing.** In a US registry of 434,877 infarctions, [33 % had no chest pain](https://pubmed.ncbi.nlm.nih.gov/10866870/),
  more often in older people, women and people with diabetes, and in-hospital mortality was 23 % against 9 % [V].

### 1.4 Local evidence on risk charts

A [qualitative evaluation of WHO PEN clinics in Kyrgyzstan](https://kyrgyzstan.un.org/en/download/5975/29669) (30 staff, five clinics)
found that staff were not confident with risk charts. Nurses often confused them with body-mass charts, time was short,
and staff themselves suggested phone apps [V]. Two lessons: do the arithmetic for the user, and do not expect a percentage to be understood.

### 1.5 Free to use?

I found no explicit licence for the arithmetic of any score [U]. The articles have licences (preHEART paper CC BY; HE-MACS paper
CC BY-NC-ND) [V], but these cover the text. The *HEART Pathway* product is sold under a vendor licence [P].
Before shipping a named score: ask its authors, and get legal advice. The MVP proposal avoids the issue because it uses no named score.

## 2. Datasets

### 2.1 ECG and clinical profile for the same patient

| Dataset | Size | ECG | Clinical variables | Access and licence | Effort (estimate) |
|---|---|---|---|---|---|
| [MIMIC-IV-ECG](https://physionet.org/content/mimic-iv-ecg/) + [MIMIC-IV-ED](https://physionet.org/content/mimic-iv-ed/) + MIMIC-IV | ~800,000 ECGs, ~160,000 patients; ~425,000 ED stays [V] | 12 leads, 10 s, 500 Hz; 90 GB [V] | Triage BP, heart rate, SpO2, pain, free-text complaint, diagnoses, laboratory [V] | ECG part: open, ODbL. ED part: credentialed user, CITI course, signed agreement [V] | High: linking, free text, labels |
| [MIMIC-IV-Ext-MDS-ED](https://physionet.org/content/multimodal-emergency-benchmark/) | 129,057 samples, 71,098 patients [V, paper] | From MIMIC-IV-ECG | Demographics, BMI, vital signs, laboratory; ECG within 90 min of arrival [P] | Credentialed, same agreement [V] | **Medium: best starting point.** No complaint among the inputs as described [P] |
| [MC-MED](https://physionet.org/content/mc-med/) (Stanford) | 118,385 ED visits [V] | **Monitor** waveforms, not a diagnostic 12-lead [V, inference from the file list] | Triage vitals, complaint, history [V] | Credentialed [V] | Not suited to our 12-lead network |
| [Harvard-Emory (HEEDB)](https://registry.opendata.aws/bdsp-heedb) | ~10.6 million ECGs [P] | 12 leads, 10 s | Machine statements; whether age, sex and ICD codes are released is unclear [P] | Credentialed, restricted licence [P] | Check contents first |
| ACS-ECG ([note 09](09-dataset-followup.md)) | 19,955 ECGs, all with angiography [P] | 12 leads | Labels STEMI, NSTEMI, OMI; symptoms not listed | CC0 [P] | Good for a better **ECG label**, not for the profile |
| [PTB-XL](https://physionet.org/content/ptb-xl/) | 21,799 ECGs | 12 leads | Age, sex, height, weight, infarction stage for some [V]. No symptoms | CC BY 4.0 | Already used |
| Swedish cohorts in section 3 | >100,000 | 12 leads | Age, sex, symptoms | No public access found [U] | Not available |

Limits for us: MIMIC is one Boston hospital; onset time, duration and radiation of pain are at best in free text; the
people are ED patients, not FAP patients. Credentialed data must never be sent to an online LLM ([note 07](07-regulatory-ethics.md)).
Whether ODbL or the credentialed agreement restricts publishing trained weights is open ([note 03](03-datasets.md)). **I requested no access.**

### 2.2 Tabular only: UCI heart disease

[UCI Heart Disease](https://archive.ics.uci.edu/dataset/45/heart+disease): 303 patients in the Cleveland file that nearly everyone uses, 13 features [V].
It is a good teaching set and a **poor base for this app**:

- the target is narrowing seen on angiography in patients *referred for angiography*, not an acute event;
- it dates from the 1980s, and features include exercise testing and fluoroscopy, impossible at a FAP;
- moving it to other hospitals already failed in 1989: the Cleveland model [over-predicted in Hungary and California and under-predicted in Switzerland](https://pubmed.ncbi.nlm.nih.gov/2756873/),
  where disease prevalence went from 38 % to 84 % [V]. This is exactly the danger for us;
- no ECG signal, so it cannot teach how the two sources depend on each other.

High accuracies published on it say nothing about our use.

## 3. Published work on ECG network plus clinical data

| Study | Fusion | ECG alone | Combined | Comment |
|---|---|---|---|---|
| [Sweden 2025](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12284675/), 104,507 patients, acute infarction, external test | Joint (one network) | 0.774 | **0.831**; age and sex only 0.812; symptoms only 0.791 | [V] The closest to our idea: only age, sex, chest pain, dyspnoea. Risk was under-predicted at the external site |
| [Stockholm 2022](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9666471/), 492,226 ECGs, STEMI/NSTEMI | Joint | "almost identical" | - | [V] **Counter-example**: adding age and sex changed nothing |
| [ROMIAE, Korea 2025](https://pubmed.ncbi.nlm.nih.gov/39992309/), 18 hospitals, n=8,493, prospective | Late: AI-ECG first, HEART regroups the rest | 0.878 (HEART alone 0.877) | **0.926** | [V] Best evidence for late fusion, but HEART here **includes troponin** |
| [MDS-ED 2025](https://arxiv.org/abs/2407.17856), MIMIC, mean over many diagnoses | Joint | 0.768 (clinical alone 0.747) | **0.826** | [V] Includes laboratory values. An explicit "missing" flag mattered: 0.826 against 0.815 |
| [JMIR Cardio 2025](https://pubmed.ncbi.nlm.nih.gov/41105881/), MIMIC, hospital admission | Joint, serial ECGs | 0.852 (clinical alone 0.886) | **0.911** | [V] Admission is not a diagnosis; includes laboratory |

Reading: gains of roughly 0.05-0.06 AUROC are plausible, mostly from age, sex and a few symptoms, and not guaranteed.
I found no study on photographed ECGs, none by feldshers or nurses in rural care, none in Central Asia,
and no fair early/joint/late comparison on the same clinical data. "Not found" is not proof of absence.

## 4. Ways to combine

| | a) Protocol rules | b) Late fusion (score = prior, ECG = evidence) | c) One network on both | d) Side by side |
|---|---|---|---|---|
| Data needed | None | Calibration data for both parts, same population | Large paired dataset | None |
| Explains itself | Yes, with a citation | Partly | Poorly | Yes, but the user must do the combining |
| Missing answers | "Unknown" fires no rule and is displayed | Needs a defined treatment | Needs missing flags and training | Shown as missing |
| Never lowers urgency | Easy to guarantee and test | Must be added on top | Must be added on top | Nothing changes |
| Ranking inside yellow | Coarse (two steps) | Fine, **if** calibrated | Fine, **if** validated | None |
| Main risk | Too many reds; rule wrongly transcribed | A precise-looking wrong number | Learns Boston, not Kyrgyzstan | Over-reliance on whichever looks calmer |

### 4.1 Option b in detail

`odds after = odds before (clinical score) x LR (ECG result)`. This is correct only if **all** of these hold:

1. **Same target.** Ours differ: HEART-type scores predict events within weeks; our MI output means an infarction pattern, recent *or old*.
2. **A prior that fits the patient's population.** We have no figure for infarction among FAP patients with chest pain.
3. **An LR measured on similar patients and images.** Ours comes from PTB-XL, with ECG statements as the truth.
4. **Independence once the diagnosis is known.** Broken by design: HEAR already contains the ECG, which would be counted twice, and age influences both sides.

How much this matters, with our own published numbers for MI ([classifier README](https://github.com/Mbaka11/ECG-AI_KG/pull/12), `f1` threshold):

| Se / Sp measured on | LR of a positive | Prior 5 % becomes | Prior 20 % becomes |
|---|---|---|---|
| PTB-XL fold 10 (0.79 / 0.85) | 5.3 | 22 % | 57 % |
| Phone photos (0.77 / 0.54; 48 records) | 1.7 | 8 % | 30 % |

The same patient could be shown 8 % or 57 %, depending on two choices we cannot justify today. That is why no percentage may appear.

### 4.2 What is not valid

- Multiplying or averaging the network's probability with a score's percentage when they come from different populations and targets.
- Treating a sigmoid output (0.81) as "81 % chance of infarction". It depends on the prevalence in PTB-XL.
- Using HEAR/HEART as prior **and** the network as evidence without taking the ECG item out. The shortened score is then a new, unvalidated score.
- Putting the network's output into HEART's ECG item and quoting HEART's published accuracy.
- Training on UCI for the profile, on PTB-XL for the ECG, then joining them: no patient has both, so dependence cannot be learned.
- Using SCORE2 or the WHO charts as the probability of an infarction today.
- Reading an unanswered question as "no".
- Lowering the level because of a low score, a known old infarction, relief by nitroglycerin, or chest-wall tenderness.

## 5. Recommendation

**MVP: (a) rules, displayed as in (d).** `urgency = max(rhythm rules, ECG patterns, symptom-and-ECG rules)`. The result shows the
ECG findings, the answers that raised the level, the protocol behind it, and what was not answered. Yellow gets a second marker, **"act first"**.
Reasons: needs no data we lack, is explainable, testable, offline, and rests on the Kyrgyz protocol rather than on us.

**Later: small late fusion, trained on paired data.** A regularised logistic regression on the ECG network's outputs, the answers and
"missing" flags, so that dependence between the two is learned rather than assumed. A jointly trained network only if it clearly beats this.
Steps: (1) data access and licence question, decided by the maintainer; (2) label = acute infarction diagnosis at discharge, ECGs passed through our photo simulation;
(3) compare with ECG alone, age and sex alone, and HEAR; (4) recalibrate and test on Kyrgyz patients in silent mode with ethics approval;
(5) show at most a rank, never a percentage, until local calibration is proven. It may still only raise.

**What this does to the false alarms.** Raising-only rules cannot reduce 119 of 149. Some yellows would become red, and some greens yellow.
At a FAP the feldsher sees one patient at a time, so "ranking" means *how fast to act for this patient*, and it orders the queue of a tele-ECG centre.
Fewer yellows must come from the ECG side: thresholds, narrower labels (ST depression rather than "STTC", recent rather than any MI). The figure 119/149 is from the task brief; I did not recompute it.

**Does the detailed part need to be online?** No. It is under twenty comparisons, or later about twenty multiplications. Offline
it works in villages without signal, sends no extra health data anywhere, and gives the same answer everywhere. Only updates of the rule file need a connection.

**Missing answers.** Every question has three states: yes, no, not known. "Not known" never fires a rule and never reassures; the
result lists what was not asked. Today's form cannot tell "no" from "not answered" (unticked boxes), so it needs a "none of these" choice.

## 6. The form

Seconds are my estimates for a trained user, **not measured**; check them in the [usability test](../usability/TEST_PLAN.md).
Taking the blood pressure or SpO2 is not included.

### Quick part, always shown, about 15 s

| # | Field | Answer | Why | Source | s |
|---|---|---|---|---|---|
| 1 | Chest pain or discomfort | Now / earlier / no / not known | Entry point of every ACS rule | KR NSTE-ACS | 3 |
| 2 | Shortness of breath | Yes / no | Listed as an equivalent of chest pain; sign of heart failure | KR NSTE-ACS; ESC 2023 | 1 |
| 3 | Fainting or near-fainting | Yes / no | Makes AF an emergency | KR AF | 1 |
| 4 | Palpitations | Yes / no | Danger if followed by fainting | ESC 2018 syncope | 1 |
| 5 | Weakness or dizziness | Yes / no | Infarction without chest pain | AHA 2021 | 1 |
| 6 | None of these | One tap | Separates "no" from "not asked" | Section 5 | 1 |
| 7 | Age | Number (or band) | Strongest simple predictor; >75 is high risk in the KR table; for men, 40 changes the ST limits | KR NSTE-ACS; [note 14](14-st-elevation-rules.md) | 4 |
| 8 | Sex | F / M | ST limits differ | Note 14 | 2 |

The present age bands (<40, 40-64, 65+) cannot express ">75". A number is better.

### Detailed part, optional, offered when any symptom is ticked, about 50 s

| # | Field | Answer | Why | Source | s |
|---|---|---|---|---|---|
| 1 | **When did it start?** | <2 h / 2-12 h / 12-24 h / longer / not known | Thrombolysis is for the first 12 h; tells the hospital what is possible. Does not change the colour | KR STEMI | 5 |
| 2 | **At rest, longer than 20 min, still there?** | Yes / no / not known | High-risk column of the KR table | KR NSTE-ACS | 5 |
| 3 | What it feels like | Pressure, tightness, burning / sharp, worse on breathing or touch / not known | Defines "anginal" pain | KR NSTE-ACS; AHA 2021 | 4 |
| 4 | **Blood pressure** | Two numbers / not measured | Shock and low pressure make ACS and AF emergencies | KR pre-hospital list | 6 |
| 5 | Signs of shock or lung oedema | Cold and clammy / breathless at rest / none | High-risk column of the KR table | KR NSTE-ACS | 4 |
| 6 | Sweating or vomiting with the pain | Yes / no | Sweating is the most informative symptom (LR 2.9) | BJGP 2008 | 3 |
| 7 | **Radiation** | None / one arm / both arms / neck, jaw / back | Both arms LR 2.6; tearing pain to the back suggests aortic dissection | JAMA 2015; AHA 2021 | 5 |
| 8 | **Previous infarction**, stent, bypass, stroke, leg arteries | Yes / no / not known | Medium-risk column of the KR table; reminds that an MI pattern may be old, **never** lowers | KR NSTE-ACS | 4 |
| 9 | Earlier ECG available? | Yes / no | "New" changes matter most | [Note 14](14-st-elevation-rules.md) | 3 |
| 10 | **SpO2** | Number / not measured | On the KR pre-hospital list. Record only, **no cut-off** (below) | KR NSTE-ACS | 4 |
| 11 | **Diabetes, hypertension, smoking** | Three ticks / none | Weak for "now"; needed later for a HEAR-type score. Diabetes: infarction without pain | HEART; JAMA 2000 | 8 |

Total 51 s. If time is short, stop after line 5.

**SpO2 and altitude.** In Kyrgyz studies, healthy residents at 3,250 m had a mean SpO2 of [92 % (SD 2)](https://pubmed.ncbi.nlm.nih.gov/26011291/), those with
high-altitude pulmonary hypertension 88 % (SD 4), and lowlanders 95 % (SD 2) [V]. A sea-level cut-off would give false alarms in the mountains.

**Left out on purpose.** Relief by nitroglycerin (AHA 2021 says it must not be used as a diagnostic criterion [V], while the KR table uses it: question C12). Chest-wall
tenderness (useful, but only to lower suspicion). Cholesterol and creatinine (no laboratory). Family history, weight (little value for "now"). Free text (privacy).

## 7. Draft rules

**Everything in this section is a draft, pending cardiologist review. Do not implement as clinical content before that.**

### 7.1 Sources used

- **KR-N**: [Kyrgyz NSTE-ACS protocol 2022](https://diseases.medelement.com/disease/%D0%BE%D1%81%D1%82%D1%80%D1%8B%D0%B9-%D0%BA%D0%BE%D1%80%D0%BE%D0%BD%D0%B0%D1%80%D0%BD%D1%8B%D0%B9-%D1%81%D0%B8%D0%BD%D0%B4%D1%80%D0%BE%D0%BC-%D0%B1%D0%B5%D0%B7-%D1%8D%D0%BB%D0%B5%D0%B2%D0%B0%D1%86%D0%B8%D0%B8-%D1%81%D0%B5%D0%B3%D0%BC%D0%B5%D0%BD%D1%82%D0%B0-st-%D0%BD%D0%B0-%D1%8D%D0%BA%D0%B3-%D0%BA%D0%BF-%D0%BA%D0%B8%D1%80%D0%B3%D0%B8%D0%B7%D0%B8%D1%8F-2023/17749), MedElement copy; order number not found ([note 10](10-kr-protocols.md)) [V]
- **KR-S**: Kyrgyz STEMI protocol, Annex 7 to order 1342 of 25.12.2024; **KR-A**: Kyrgyz AF protocol, order 626 of 11.06.2024 (links in note 10) [V]
- **ESC-23**: [ESC 2023 ACS guideline](https://doi.org/10.1093/eurheartj/ehad191), sections 3.1-3.2 [P: read through a page summary; the bundle-branch sentence is also quoted in note 14]
- **ESC-18**: [ESC 2018 syncope guideline](https://doi.org/10.1093/eurheartj/ehy037), read as the adapted Table 2 of a [2020 EHRA paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC7400488/) [P]
- **AHA-21**: [AHA/ACC 2021 chest pain guideline](https://doi.org/10.1161/CIR.0000000000001029), read in the JACC version [V]

**Found in this research and not in note 10:** KR-N has its own table that joins history, pain, clinical signs, ECG and troponin
(section on prognosis, "По клиническим данным можно разделить больных..."). Paraphrased [V]:

| | High risk | Medium risk | Low risk |
|---|---|---|---|
| History | Angina getting worse in the last 48 h | Peripheral or cerebral artery disease; previous infarction, bypass, aspirin | Worsening effort angina, or new angina (2 weeks to 2 months) |
| Anginal pain | At rest, >20 min, not relieved | >20 min but relieved by nitroglycerin; night attacks | - |
| Signs | Lung oedema, heart failure, shock, fast or slow rate, age >75 | Age >70 | - |
| ECG | ST shift >0.5 mm, bundle branch block, VT | Negative T, pathological Q | Normal |
| Troponin | >0.1 ng/ml | 0.01-0.1 | Normal |

It ranks the short-term risk of death and infarction in patients *with* NSTE-ACS. Using it at first contact, without troponin, is **our extension**, and the main thing to ask the cardiologist.

### 7.2 Rules

"ACS symptoms" = chest pain, pressure, tightness or burning; or breathlessness, upper abdominal pain or left arm pain (KR-N, definition).

| ID | If | Then (draft) | Citation |
|---|---|---|---|
| F1 | ACS symptoms now or earlier today, any ECG result including none of our patterns | At least yellow, "act first". Never green | KR-N, definition: in ACS the ECG may show no change. AHA-21 s2.3.1, rec. 2 (class 1): suspected ACS seen outside hospital goes urgently to the ED; rec. 5 (class 3, harm): do not delay transfer for tests |
| F2 | Anginal-type pain at rest, >20 min, still present | Red | KR-N, risk table, high-risk column. Persistent or recurrent pain despite treatment is also a <2 h criterion there |
| F3 | ACS symptoms **and** shock, low blood pressure or lung oedema | Red | KR-N, criteria for the <2 h strategy (unstable haemodynamics, acute heart failure) |
| F4 | ACS symptoms **and** ST depression >=0.05 mV in two neighbouring leads | Red | KR-N, ECG diagnosis (suggests NSTE-ACS, poor prognosis) and risk table. Needs a real ST measurement; our STTC output is wider and **not** equivalent |
| F5 | ACS symptoms **and** bundle branch block | Red | KR-N, risk table; ESC-23 s3.2: ST cannot be judged, so manage highly suspicious patients like ST elevation. Our CD output mixes other conduction problems |
| F6 | Suspected AF **and** fainting, near-fainting, low blood pressure or signs of ischaemia; or AF with rate >180/min | Red | KR-A, "Показания для экстренной госпитализации" |
| F7 | Fainting **and** new chest discomfort or breathlessness; or during effort or lying down; or straight after palpitations; or with a previous infarction | At least yellow, "act first" | ESC-18, major high-risk features |
| F8 | Age >75 with chest pain **and** breathlessness, fainting, confusion or an unexplained fall | At least yellow, "act first" | AHA-21 s2.1.2, rec. 1 (class 1) |
| I1 | ST elevation pattern **and** start <12 h ago | No colour change (ST elevation is red in the draft table of note 01); show the start time in the referral text | KR-S, thrombolysis within 12 h if PCI is not possible within 120 min |

Always: `max()` with the ECG result; grey stays grey **on the ECG line**, with the symptom rule shown next to it (a bad photo must not hide a patient who
needs help: question C14, because the present [contract](../contracts/analysis-v1.md) gives a single colour).

### 7.3 No rule, because no source supports one

- A blood pressure number: the Kyrgyz texts say "hypotension" without a figure. SBP <90 mmHg comes from ERC 2021 ([note 01](01-clinical-domain.md), partly verified).
- An SpO2 limit, and how to adapt it to altitude.
- Diabetes, hypertension, smoking or a previous infarction changing the colour by themselves.
- Our MI, STTC or HYP outputs plus symptoms giving red. Plausible, not sourced, and MI is weak on photos.
- Any combination that lowers the urgency.

The matching questions are C9-C19 in [OPEN_QUESTIONS](../OPEN_QUESTIONS.md).

**What is expected of a feldsher.** The [2018 WHO roadmap for Kyrgyzstan](https://kyrgyzstan.un.org/en/29661-service-framework-and-roadmap-development-care-systems-heart-attack-and-stroke-kyrgyzstan) says that, where a
feldsher is the only provider, they should be trained and supported by telemedicine to assess the patient, record and interpret the ECG, and give first care such as aspirin, pain relief
and oxygen before transport [V]. It is a recommendation, not an order, but it helps with question C7.

**Lead to follow.** UNDP reported on 10 November 2026 that the Ministry of Health is introducing over 40 unified emergency algorithms and referral routes, including one for ACS
([article](https://www.undp.org/node/613846)) [P: search excerpt only, page refused access]. If it covers the feldsher level it should replace much of this section.

## 8. Regulation and privacy

- **Intended use changes.** Today: reading an ECG, plus 2-4 context questions. With this: triage of a *patient* from symptoms, signs and ECG. That widens the claim, so
  [INTENDED_USE](../safety/INTENDED_USE.md) (sections 1, 3, 4) and the [hazard list](../safety/HAZARD_LIST.md) must be updated before release. It was probably already a medical device
  ([note 07](07-regulatory-ethics.md)); its risk class is still undetermined. A trained fusion model needs its own validation file.
- **More health data.** History, blood pressure and SpO2 are special-category data. Age as a number plus sex, place and history identifies people more easily in a small village. So: no free text, stored on the
  phone only by default, age exported as a band, detailed answers not synced without consent. The [data plan](../privacy/DATA_MANAGEMENT_PLAN.md) (section 2) needs new rows. The API contract today allows no patient fields.
- **New hazards to add:** unanswered read as "no"; reassurance from a completed form with no red flag; the form delaying care (the emergency message must come first); too many reds leading to ignored alarms; a mistranslated question in Russian or Kyrgyz.

## 9. How to evaluate

1. Unit tests: adding any answer never lowers the level (test all combinations); "not known" equals not asked; every rule carries a citation and a review status.
2. Written cases: 30-50 invented patient stories, urgency chosen by the cardiologist, compared with the rules. Report under- and over-triage.
3. Time and errors with 3-5 feldshers.
4. A silent-mode record of ECG, answers and hospital diagnosis, with ethics approval. This is also the only way to get local calibration data.

## 10. Not verified

- HE-MACS coefficients and the names of its five history items; licence terms of all scores.
- The official ESC 2023 and 2018 texts first-hand; the ERC 2025 thresholds.
- The original PDF of the KR NSTE-ACS protocol; whether the risk table is identical there.
- The 2026 algorithms reported by UNDP: text, legal status, level of care.
- Whether FAPs have a working pulse oximeter and blood pressure monitor.
- The input list of the published MDS-ED files, and the contents of HEEDB, beyond search excerpts.
- The yellow count 119/149, taken from the brief.
