# Research 18 - MIMIC: access, rules and what to prepare

Date accessed for all sources: **2026-12-25**. Status: for the maintainer. Pages were only read: **no account, no request, no agreement, no download**.

Labels: **[V] verified** = read on the page itself; **[I] inference** = my own reasoning; **[U] unverified**.

## Summary in plain words
- The **ECG signals are open**. The **patient information is not**: complaint, vital signs, age, sex and diagnoses need an approved account, a course and a signed agreement.
- With the open part alone we can test our ECG network on another hospital, but we cannot do the fusion study.
- Three small **open demos** (100 patients) are enough to check that the scripts read the real file format. They are far too small for any result.
- Access is free. PhysioNet says approval typically takes 1-2 weeks.
- After approval, the maintainer runs the scripts himself. **No row, free text or file from the protected part may be shown to an online AI assistant.**

## 1. What is open and what is not

| Dataset | Version used | Access | Licence | Size | Files we need |
|---|---|---|---|---|---|
| [MIMIC-IV-ECG](https://physionet.org/content/mimic-iv-ecg/1.0/) | 1.0 (15 Sept 2023, only current one) | **Open**: "Anyone can access the files" [V] | ODbL 1.0 [V] | 90.4 GB, ZIP 33.8 GB [V] | `record_list.csv` (67.1 MB), then only the chosen `.hea` and `.dat` files |
| [MIMIC-IV-ED](https://physionet.org/content/mimic-iv-ed/2.2/) | 2.2 (5 Jan 2023, latest) | **Credentialed** + agreement + course [V] | Credentialed Health Data License 1.5.0 [V] | not shown without access [U] | `ed/edstays`, `ed/triage`, `ed/diagnosis` |
| [MIMIC-IV](https://physionet.org/content/mimiciv/2.2/) (hosp) | **2.2** (6 Jan 2023); latest is [3.1](https://physionet.org/content/mimiciv/3.1/) (11 Oct 2024) | **Credentialed**, same conditions [V] | same [V] | not shown without access [U] | `hosp/patients`, `hosp/diagnoses_icd` |
| [MIMIC-IV-Ext-MDS-ED](https://physionet.org/content/multimodal-emergency-benchmark/1.0.0/) | 1.0.0 (12 Sept 2024) | **Credentialed**, same conditions [V] | same [V] | size not shown [U]; one table, 129,095 rows and 2,408 columns [V] | none needed; `mds_ed.csv` only to compare with the published benchmark |
| [MIMIC-IV-ECG-Ext-ICD](https://physionet.org/content/mimic-iv-ecg-ext-icd-labels/1.0.1/) | 1.0.1 (30 Aug 2024) | **Credentialed**, same conditions [V] | same [V] | size not shown [U] | none needed; `records_w_diag_icd10.csv` could check our ECG-to-visit links |
| [ECG demo](https://physionet.org/content/mimic-iv-ecg-demo/0.1/) | 0.1 (30 June 2022) | **Open** [V] | ODbL 1.0 [V] | 76.1 MB, ZIP 29.6 MB; 659 ECGs, 92 patients [V] | everything |
| [ED demo](https://physionet.org/content/mimic-iv-ed-demo/2.2/) | 2.2 (8 Feb 2023) | **Open** [V] | ODbL 1.0 [V] | 111.8 KB; 100 patients [V] | [`edstays` 6 KB, `triage` 5 KB, `diagnosis` 9 KB](https://physionet.org/files/mimic-iv-ed-demo/2.2/ed/) |
| [MIMIC-IV demo](https://physionet.org/content/mimic-iv-demo/2.2/) | 2.2 (31 Jan 2023) | **Open** [V] | ODbL 1.0 [V] | 15.5 MB; 100 patients [V] | [`patients` 1 KB, `diagnoses_icd` 24 KB](https://physionet.org/files/mimic-iv-demo/2.2/hosp/) |

**Contradiction found.** The [MIMIC documentation](https://mimic.mit.edu/docs/faq/how-to-get-access.html) says that MIMIC-IV-ECG needs its own agreement [V]. The dataset's own page says open
access and shows direct download links [V]. I follow the dataset page. This corrects [note 07](07-regulatory-ethics.md), which lists MIMIC-IV-ECG as credentialed, and settles the open point in [note 03](03-datasets.md).

**Why version 2.2 of MIMIC-IV.** The ECG page lists MIMIC-IV 2.2 as its parent [V], and MIMIC-IV-ED 2.2 was released the same week [V]. Version 3.1 adds later years, which the ECG module (2008-2019) does not cover [V].
Whether every patient number is the same in 3.1 was not checked [U]; the script counts visits whose patient is not found.

### Facts that shape the study
- About 800,000 ECGs of nearly 160,000 patients, 12 leads, 10 s, 500 Hz; about 25 % overlap an emergency visit; about 5 % were held back [V].
- "the ECG time stamps could be **significantly out of sync**" with the other tables, because the machine's clock was usually not synchronised [V].
- The page lists the leads as I, II, III, **aVF, aVR, aVL**, V1-V6 [V], not the PTB-XL order. Our loader matches leads by name.
- About 425,000 emergency visits, 2011-2019 [V]. Age is not in the ED tables: it comes from `hosp/patients` [V]. The complaint is free text, usually a comma-separated list [V].
- Ages above 89 are all stored as 91 [V]. Temperatures may be in the wrong unit [V]; we do not use them.
- Diagnoses are billing codes, given after discharge [V]. The documentation describes no "present on arrival" column [V].
- MDS-ED leaves out the complaint in its described inputs and includes laboratory values [V], so it does not replace our own table.

### What the open part alone allows
1. **External check of our ECG network.** Compare its outputs with the machine's report lines in `machine_measurements.csv` (174.2 MB, open), for example atrial fibrillation or bundle branch block, on a few thousand ECGs
   (10,000 ECGs are about 1.2 GB [I]: 12 leads x 5000 samples x 2 bytes). Limits: a machine report is not a cardiologist's reading, and age and sex are missing.
2. **Dry run of `ml/fusion` on the three demos**, to check file names, columns and lead names.
3. **Not possible:** symptoms, vital signs, age, sex, diagnoses, so no fusion study.

The open part has its own condition, ODbL: a public derived *database* must be shared under the same licence. Whether trained weights are concerned stays an open legal question ([note 03](03-datasets.md)) [U].

## 2. Checklist for access
**Everything here must be done by the maintainer in person.** An agent must not create the account, take the course or accept the agreement.

1. **Choose the reference person first**, and warn them. Students must give their **supervisor's** contact; not themselves, not another student ([MIMIC documentation](https://mimic.mit.edu/docs/faq/how-to-get-access.html)) [V].
   PhysioNet may email them from credentialing@physionet.org, and the request stays "pending" until they answer ([FAQ](https://physionet.org/about/faqs/)) [V].
2. **Create a PhysioNet account.** Add the institutional email address, or an ORCID profile that shows the affiliation: this avoids delays ([FAQ](https://physionet.org/about/faqs/)) [V].
3. **Take the course** "Data or Specimens Only Research" on the CITI site ([instructions](https://physionet.org/about/citi-course/)) [V]. Choose the affiliation **"Massachusetts Institute of Technology Affiliates"**, even from another university: it is then free.
   Complete the "Conflicts of Interest" module that comes with it.
4. **Download the training *report***, not the certificate, and submit it under Settings, "Training" [V].
5. **Fill in the application** under Settings, "Credentialing": identity, affiliation, reference, purpose of the research [V]. Describe the real purpose: a non-commercial research proof of concept.
6. **Wait.** "Approval time typically takes 1-2 weeks, but may vary" ([FAQ](https://physionet.org/about/faqs/)) [V]. There is no fast track [V]. A 2022 notice spoke of [up to 45 days](https://physionet.org/news/post/397/) in a busy period [V].
   After a week, ask the reference to check their mail.
7. **Read and sign the agreement of each dataset**, at the bottom of its page: MIMIC-IV-ED 2.2 and MIMIC-IV 2.2. Two signatures are enough for our plan.
8. **Download** the five tables into a folder outside the repository, then follow [ml/fusion/README.md](../../ml/fusion/README.md).

Not found: how long the course takes, and whether the university asks for its own ethics approval for this kind of data [U]. **Ask the supervisor about the second point before step 5.**

## 3. Rules once access is granted

### 3.1 What the texts say
| Source | Text |
|---|---|
| [Data use agreement 1.5.0](https://physionet.org/content/mimiciv/view-dua/3.1/) | "I will not share access to PhysioNet restricted data with anyone else." |
| same | use "for the sole purpose of lawful use in scientific research ... and no other" |
| same | "If I openly disseminate my results, I will also contribute the code used to produce those results to a repository that is open to the research community." |
| [Notice on LLMs, 24 Sept 2025](https://physionet.org/news/post/llm-responsible-use/) | the agreement "explicitly prohibits sharing access to the data with third parties, including sending it through APIs or using it on online platforms" |
| same | "MIMIC data must not be stored or retained by third-party LLM services." Local models are "strongly recommended" |
| same | "If a service's data handling practices are unclear or cannot be fully verified, do not use the service." |
| [FAQ](https://physionet.org/about/faqs/) | "Local LLM models can be used without restrictions, but there are limitations when using API services." Sharing within a team is not permitted: each person needs their own access |

An [older notice (18 April 2023)](https://physionet.org/news/post/gpt-responsible-use/) named some cloud services, Anthropic Claude among them, as possible options. The 2025 notice is stricter: it demands zero retention, names no approved
service and says that PhysioNet "does not endorse or recommend specific platforms" [V]. An ordinary assistant session is not a verified zero-retention service [I].

### 3.2 What this means for us
1. **The maintainer runs the scripts, alone, in a terminal that no AI assistant reads.**
2. **Never show an assistant**: a table or part of one, a complaint, a patient or visit number, `cohort.csv`, `ecg_*.csv`, a signal, a plot of one ECG, a notebook with outputs, or an error message that quotes a value.
3. No assistant session is opened in, or given access to, the MIMIC folder. An assistant that can read files may read them without being asked.
4. The data stays outside the repository and outside synchronised folders. Nobody else gets a copy: not the author, not the cardiologist.
5. Only code and aggregate results go to git.
6. For simplicity, treat the open demos the same way. The LLM notice speaks of "credentialed and restricted data", so this goes further than it asks [I].

### 3.3 May aggregate results be shared, also with an AI assistant?
- **Publishing results: yes in principle.** The agreement foresees it ("If I openly disseminate my results"), with care not to disclose identities and with the code made public [V].
- **Showing aggregate results to an assistant: not addressed.** I found no sentence allowing or forbidding it [V, absence on the pages read]. A figure that could appear in a paper no longer gives access to the data, so it should be acceptable [I].
  To be certain, ask contact@physionet.org.
- **No minimum group size** was found. Hiding counts under 10 and rounding the others is our own precaution.
- **Trained weights** (even the thirty numbers of the fusion): not mentioned in the agreement or the licence [V]. Keep them private until PhysioNet answers. Use in a product, beyond "scientific research", needs the same question.

## 4. Not verified
- File sizes of the protected datasets, and their exact content: hidden without access. Column names come from the [public documentation](https://mimic.mit.edu/docs/iv/).
- The 2026 article that describes MIMIC-IV-ECG ([DOI](https://doi.org/10.1038/s41597-026-08661-7)): the site returned an error.
- The names and units inside the ECG header files: no file was opened.
- ICD facts used for the outcome: the four-week rule and old infarction were seen only in search excerpts of insurers' coding guides; the meaning of ICD-9 410.x2 and the start date of code I21.A1 are from general knowledge. Check them before the run.
- Content of the credentialing form: it is behind the login.
