# Open Questions

The project idea and the specification come from the author; a cardiologist in the author's
family can advise us. We only ask them what we cannot find ourselves, and we contact
the cardiologist **once we have a proof of concept (POC) to show**, not before.

Status legend: ⬜ open · 🟡 partly answered · ✅ answered

## A. To ask the author now

> **2026-11-04: parked.** The author could not be reached. Phase 2 continues on documented
> assumptions (3/6-channel strips supported as first-class input; spec statistics flagged
> as unverified). Questions stay open and are asked when the author is available; answers
> may change spec v2.

Short list, can be sent as is (Russian version below). Updated after Phase 1 research
([synthesis](research/00-synthesis.md)): A1 is now the most important question.

A1. 🟡 *(2026-11-04: partly answered. The author confirms that at their facility the ECG is printed on paper. Still unknown: machine model, number of channels, paper width, sample strips. The author also suggested the LITFL ECG Library as a source of real ECG images: see [research 12](research/12-litfl-ecg-library.md).)* **Which ECG machine is used** at the FAPs/CFMs you know (brand/model, or a photo of the
   machine), how many channels it prints (1, 3, 6 or 12), and the paper width? Could the
   cardiologist share **5–10 photos of real paper ECGs**, fully anonymised (no name or ID
   visible), ideally with her reading of each? *(Public tenders suggest 3-channel thermal
   machines with ~48–80 mm paper, but no brand was found — this decides what the POC must read.)*
A2. ⬜ What does the source **"МСС КР, 2022–2026"** refer to (full name or link)?
A3. ⬜ Can you send the **links to the sources** in the document? Several could not be found
   or do not match: "234.5 per 100,000" (EHJ 2024), hypertension "34–37 %" (NCCIM), the IHD
   rank "3rd among women / 5th among men", the WHO/World Bank "untapped lever" quote, and
   IJMEDRI 2024 "~19,000".
A4. ⬜ Do you know whether the MoH's **"Digital FAP" kits (SberMedAI)** or the **NCCIM tele-ECG**
   programme have actually reached FAPs? *(Only if known — it helps us position the app as
   complementary.)*
A5. ⬜ The AF protocol (MoH order No. 626, 2024) has a reference list headed "Uzbekistan 2024".
   Is it an adaptation of an Uzbek protocol, and is it the version in force? *(From
   [research 10](research/10-kr-protocols.md).)*
A6. ⬜ Can you obtain the **unified emergency-care algorithms and referral routes** that the MoH
   introduced with UNDP in November 2026 (more than 40, one on acute coronary syndrome)? Do they
   cover the feldsher level, and are they in force by order? *(Seen only in a
   [news excerpt](https://www.undp.org/node/613846); from
   [research 17](research/17-clinical-risk-fusion.md).)*
A7. ⬜ Do FAPs have a working **blood pressure monitor and pulse oximeter**, and is any rapid
   troponin test available? *(Decides which fields the detailed form may ask.)*
A9. ⬜ Which **phones do feldshers really use** (model, or memory and Android version), and are they their own?
   *(Decides the lowest phone for the offline analysis; from [research 19](research/19-offline-on-device.md).)*

A8. ⬜ For the phone test: iPhone model, iOS version, and an e-mail address that may receive a login code? ([research 20](research/20-phone-testing-and-release.md))

## B. Research first — ask only if we find nothing

B1. 🟡 **ECG machines** — partly answered: tenders show 3- and 6-channel portable thermal
   machines (~48–80 mm paper, 25/50 mm/s, 5/10/20 mm/mV); no brand confirmed; no evidence
   of digital export. → remaining part moved to A1. ([02](research/02-kyrgyz-context.md))
B2. ✅ **Phones and coverage** — Android majority (70–84 %, Xiaomi/Samsung lead); 4G covers
   ~99 % of the population, 22 settlements have no mobile coverage. Offline-first stays.
   ([02](research/02-kyrgyz-context.md))
B3. ✅ **MoH KR clinical protocols** — found on MedElement: STEMI (order No. 1342, 2024),
   NSTE-ACS (2022), AF (order No. 626, 2024). No KR protocol found for AV block or VT/VF
   (use ESC/ERC until one is found; ask the cardiologist). ([01](research/01-clinical-domain.md))

B4. ⬜ **PhysioNet rules** (for contact@physionet.org, sent by the maintainer): may aggregate results from credentialed data be
   shown to an online AI assistant, and may a small model fitted on them be published or used in a free product? Neither is
   addressed in the texts we read. ([18](research/18-mimic-access.md))

## C. For the cardiologist — after the POC

C1. ⬜ Review of the urgency mapping (🔴 / 🟡 / 🟢) and of the action steps for each target
   pathology.
C2. ⬜ Which pathologies matter most in practice for feldshers, and which mistakes would be
   most dangerous?
C3. ⬜ Is it possible to collect anonymised Kyrgyz ECGs with a cardiologist's reading for a
   proper validation, and under which consent / ethics framework?
C4. ⬜ Could she introduce the project to NCCIM or KSMA later on?
C5. ⬜ Which drugs and equipment FAPs actually have (aspirin, heparin, thrombolytics,
    atropine, defibrillator) and the real referral/transport route per oblast — this
    shapes the action steps.
C6. ⬜ Which ethics committee would review a retrospective study on anonymised ECGs, and a
    later pilot?
C7. ⬜ What is a feldsher allowed to do at first contact (aspirin, nitrates, heparin, morphine,
    thrombolysis, cardioversion)? The KR protocols do not say; the action steps depend on it.
    *(From [research 10](research/10-kr-protocols.md).)*
C8. ⬜ Can she, or a Kyrgyz-speaking colleague with a medical background, review the Kyrgyz
    UI draft? *(Procedure and uncertain terms: [KY_REVIEW](translation/KY_REVIEW.md).)*

Questions C9-C19 concern combining symptoms with the ECG
([research 17](research/17-clinical-risk-fusion.md), [ADR 0008](adr/0008-clinical-profile-fusion.md)).
Rule numbers (F1-F8) refer to section 7 of that note.

C9. ⬜ The KR NSTE-ACS protocol (2022) has a table of high, medium and low risk (history, pain,
    signs, ECG, troponin) for patients *with* NSTE-ACS. May we use its high-risk column at first
    contact, without troponin, to raise the urgency to red?
C10. ⬜ Are draft rules F1-F8 correct, and is the colour of each one right? In particular: is
    anginal pain at rest for more than 20 minutes red even when the ECG shows nothing (F2)?
C11. ⬜ Which systolic blood pressure should count as low (the KR texts give no number; ERC uses
    <90 mmHg)? What should happen when the pressure was not measured?
C12. ⬜ Should we ask whether nitroglycerin relieved the pain? The KR table uses it, but the 2021
    AHA/ACC guideline advises against using it as a diagnostic criterion.
C13. ⬜ Should SpO2 influence the urgency, and with which limit at which altitude? Healthy Kyrgyz
    residents at 3,250 m average about 92 %.
C14. ⬜ When the photo cannot be read (grey) but the symptoms are worrying, may the app show an
    urgent message based on symptoms alone?
C15. ⬜ Symptoms plus a network finding of "MI pattern" (recent or old) or "ST/T change": red or
    yellow with "act first"? We found no source for either.
C16. ⬜ With a known earlier infarction and an MI pattern, is "the pattern may be old, this does not
    exclude a new one" the right message? We propose that it never lowers the urgency.
C17. ⬜ Should diabetes, hypertension, smoking or age change the colour by themselves, or only be
    passed on in the referral?
C18. ⬜ What does "act first" inside yellow mean in practice (call now, transport today), and how many
    unnecessary referrals are acceptable for one missed infarction?
C19. ⬜ Can a feldsher reliably judge "anginal pain", "cold and clammy" and "lung oedema", and is the
    order of the questions right for a real visit?
C20. ⬜ A slow strip (4 to 7 beats in 10 s) with irregular intervals is now yellow, "possible AF". Is yellow
    right, and are the irregularity cut-offs acceptable with so few beats?
C21. ⬜ In the MIMIC study the outcome is an infarction *diagnosis code* (type 2 included, old infarction excluded). Is this the right
    target, and are 5 extra alerts per 100 patients an acceptable price? ([plan](../ml/fusion/STUDY.md))

## D. Answered

| Topic | Answer |
|---|---|
| Team | The maintainer builds everything; the author and the cardiologist answer questions. |
| Nature of the project | Personal project first, scaling later. No fixed or bureaucratic timeline (the 12-month roadmap in the spec is indicative only). |
| Deliverables | Everything is in scope: research, ML, app, admin panel, documentation, paper. |
| Languages | Everything in English, except the app UI: Russian, Kyrgyz and English. |
| Cardiologist | Available, but contacted only once a POC exists. |
| Admin panel | Can be part of the MVP. |
| Hosting | Cloud hosting is fine; the maintainer will fund it. |
| Tech stack | The spec's stack is a suggestion; final choices are made in Phase 2 (ADRs). |
| Repository | Public, open source under Apache-2.0. |

---

## Версия на русском (для отправки — раздел A)

1. **Какой аппарат ЭКГ используется** в знакомых вам ФАП/ЦСМ (марка/модель или фото
   аппарата), сколько каналов он печатает (1, 3, 6 или 12) и какой ширины бумага? Может ли
   твоя мама поделиться **5–10 фотографиями настоящих бумажных ЭКГ**, полностью
   обезличенными (без имени и данных пациента), желательно с её расшифровкой к каждой?
   Это главный вопрос: от него зависит, что прототип должен уметь читать.
2. Что означает источник **«МСС КР, 2022–2026»** (полное название или ссылка)?
3. Можешь прислать **ссылки на источники** из документа? Некоторые мы не нашли или они не
   совпадают: «234,5 на 100 тыс.» (EHJ 2024), АГ «34–37 %» (НЦКиТ), место по смертности от
   ИБС «3-е среди женщин / 5-е среди мужчин», цитата ВОЗ/Всемирного банка про
   «незадействованный рычаг» и IJMEDRI 2024 «~19 000».
4. Знаешь ли ты, дошли ли до ФАП **«Цифровые ФАП» (СберМедИИ)** или **телеЭКГ НЦКиТ**?
   (Только если знаешь — это поможет позиционировать приложение как дополнение к ним.)
5. (A6) Можешь ли ты достать **единые алгоритмы неотложной помощи и маршрутизации**, которые
   Минздрав вводит вместе с ПРООН (ноябрь 2026, более 40, один — по острому коронарному
   синдрому)? Касаются ли они фельдшеров и утверждены ли приказом?
6. (A7) Есть ли в ФАП исправные **тонометр и пульсоксиметр**, и доступен ли какой-либо
   экспресс-тест на тропонин?
