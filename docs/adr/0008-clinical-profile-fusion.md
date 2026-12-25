# ADR 0008 — Combining the ECG with the patient's clinical profile

Status: **proposed** (2026-12-25; needs the maintainer's decision, and cardiologist review of every
clinical rule) · Phase 3/4

## Context
The maintainer proposes a second source next to the ECG network: a model or score based on age, sex,
symptoms, vital signs and history, with a quick and a detailed form. Findings
([research 17](../research/17-clinical-risk-fusion.md)):

- The strongest scores (HEART, preHEART, EDACS, TIMI, GRACE) need laboratory values. Versions without
  troponin rank patients (C about 0.73-0.90) but are not recommended alone to rule out ACS in primary care.
- Networks that add age, sex and symptoms to the ECG often gain about 0.05 AUROC. One large study gained nothing.
- We have no patients with both an ECG and symptoms: PTB-XL has only age and sex. Nothing was validated
  in Kyrgyzstan, in FAPs, or on photographed ECGs.
- The Kyrgyz NSTE-ACS protocol has a risk table joining history, pain, signs and ECG.
- The classifier marks 119 of 149 test photos yellow (figure from the maintainer's brief).

## Options
| Option | Verdict |
|---|---|
| a) Protocol rules on symptoms and ECG | **MVP** |
| b) Late fusion: clinical prior, ECG likelihood ratio (Bayes) | Not now: different targets, no local prior, the ECG counted twice, no calibration |
| b') Late fusion **learned** on paired data (small logistic regression) | **Later** |
| c) One network trained on both | Only if it clearly beats b') on external data |
| d) Side by side, no merged result | Used for the display of a), not alone |

## Decision
**MVP**
1. `urgency = max(rhythm rules, ECG patterns, symptom-and-ECG rules)`. The clinical part may raise the
   level and never lowers it.
2. Yellow gets a second marker, "act first", so that it can be ordered. No fifth colour.
3. The result lists the answers that raised the level, the protocol cited, and what was not answered.
   **No score, percentage or probability is shown**, including the network's own.
4. Three-state answers: yes, no, not known. "Not known" fires no rule and never reassures.
5. Quick part (about 15 s) always; detailed part (about 1 min) optional, offered when a symptom is
   ticked. An emergency message never waits for the form.
6. **Both parts run offline on the phone.** The logic is simple arithmetic, and staying local avoids
   sending more health data. This changes the original idea of an online-only detailed part.
7. Rules live in one versioned file with citation and review status. None is shown to real users before
   cardiologist review (OPEN_QUESTIONS C9-C19).

**Later**
A regularised logistic regression on the network outputs, the answers and "missing" flags, trained on
paired data (MIMIC-IV-ECG with MIMIC-IV-ED is the candidate). Conditions before use: access and licence
settled by the maintainer; better than ECG alone, than age and sex alone, and than a HEAR-type score on
external data; recalibrated and tested in silent mode on Kyrgyz patients with ethics approval. It may
order cases or raise the level, never lower it.

## Consequences
- **The number of yellow results does not go down.** Some become red, some greens become yellow. Fewer
  false alarms must come from the ECG thresholds and narrower labels. The benefit cannot be measured on
  our photo set, which has no symptoms.
- More red results are likely; over-triage must be measured on written cases and in the pilot.
- If accepted, follow-up changes are needed (not made here): contract v1 (clinical input, "act first",
  reasons, symptom message on a grey photo; it now excludes patient fields), intended use, hazard list,
  data management plan, and the app form (exact age, "none of these").
- Rules F4 and F5 need an ST-depression measurement and a bundle-branch finding. The present STTC and CD
  outputs are wider and must not be used as if they were equal.

## Open
Cardiologist: C9-C19. Author: A6 (2026 MoH algorithms, which may replace the draft rules) and A7
(equipment). Maintainer: whether to request credentialed data access, and accept or reject this ADR.
