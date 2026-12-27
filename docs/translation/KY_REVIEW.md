# Kyrgyz UI translation: review package

**Status:** draft, 2026-11-04. **Not for field use.**

## 1. Purpose

The Kyrgyz (`ky`) UI strings and the Kyrgyz demo clinical texts were **machine-drafted** by an
AI assistant. Nobody who speaks Kyrgyz natively has checked them yet. Before any use with real
patients, they must be reviewed by a **native Kyrgyz speaker with a medical background**
(a physician, or a feldsher trainer who teaches in Kyrgyz). A cardiologist must also check the
clinical texts in every language, as for Russian (OPEN_QUESTIONS C1, C7).

The draft is there so that the reviewer can correct a working text instead of translating
from scratch, and so that we can check the layout with real Kyrgyz word lengths.

Where the draft lives:

| What | File |
|---|---|
| UI strings (204 keys, one table: English, Russian, Kyrgyz) | [`mobile/tool/gen_arb.py`](../../mobile/tool/gen_arb.py) |
| Generated Kyrgyz ARB (do not edit by hand) | [`mobile/lib/l10n/app_ky.arb`](../../mobile/lib/l10n/app_ky.arb) |
| Findings and headlines of real results | [`mobile/lib/data/real_case.dart`](../../mobile/lib/data/real_case.dart) |
| Demo findings and action steps (3rd `LocalText` argument) | [`mobile/lib/data/demo_cases.dart`](../../mobile/lib/data/demo_cases.dart) |

The app shows that the translation is a draft. When Kyrgyz is selected, a notice appears on the
welcome screen and in Settings (`kyDraftNote`): *"Кыргызча котормо — долбоор. Аны медицина
адиси али текшере элек. Күмөн болсо, орусча текстти караңыз."* ("The Kyrgyz translation is a
draft. A medical reviewer has not checked it yet. If in doubt, check the Russian text.") The
ARB file carries `@@x-status: DRAFT ...`. Remove both only after the review in section 5 is
signed off.

## 2. Style rules used

- Plain, short sentences for rural health workers. Polite imperative (*-ңыз/-ңүз*:
  *тартыңыз*, *жөнөтүңүз*). Kyrgyz Cyrillic with ө, ү, ң.
- Where clinical Kyrgyz usually keeps the Russian or Latin term, the draft keeps it (ЭКГ,
  ишемия, инфаркт, синдром, тропонин, протокол, кардиолог, отведение, ЧСС, SpO₂). Feldshers
  in Kyrgyzstan mostly trained with Russian clinical vocabulary
  ([research 02, section 6](../research/02-kyrgyz-context.md#6-languages)).
- **The word "normal" is never used** (нормалдуу, кадимки, норма). Green means "no urgent sign
  was found", never "everything is fine". A unit test enforces this
  (`mobile/test/widget_test.dart`).
- Each urgency level has exactly one Kyrgyz label, and no label is reused elsewhere with a
  different meaning (see section 3.1).
- "Not found" is translated as *табылган жок* ("was not found"), not *жок* ("there is none").
  This keeps the meaning that the app may have missed something.

## 3. Glossary

Confidence: **H** = standard everyday Kyrgyz, low risk. **M** = likely right, but other forms
are common. **L** = unsure, the reviewer must decide.

### 3.1 Urgency labels (most important)

| Level | English | Russian | Kyrgyz draft | Meaning to keep | Alternatives | Conf. |
|---|---|---|---|---|---|---|
| Red | Urgent — act now | Срочно — действуйте сейчас | **Шашылыш — азыр аракет кылыңыз** | urgent, act now | Тез арада — азыр аракет кылыңыз; Өтө шашылыш | M |
| Amber | Needs a doctor's review | Нужна консультация врача | **Дарыгер кароосу керек** | needs attention soon, not an emergency | Дарыгердин кеңеши керек; Жакын арада дарыгерге көрсөтүү керек | M |
| Green | No urgent pattern | Без неотложных признаков | **Шашылыш белги табылган жок** | no urgent sign *was found* (not "healthy") | Шашылыш белгилер табылган жок | M |
| Grey | No result | Нет результата | **Жыйынтык жок** | the app cannot interpret this photo | Жыйынтык чыккан жок | H |

Check that *шашылыш* reads as clinical urgency ("неотложно"), not as "hurry up". *Тез жардам*
(ambulance) was avoided on purpose, so that red is not read as "call an ambulance" when the
protocol says "transfer".

### 3.2 Clinical terms

| English | Russian | Kyrgyz draft | Alternatives | Conf. | Note |
|---|---|---|---|---|---|
| ECG | ЭКГ | ЭКГ (ЭКГны, ЭКГ сүрөтү) | электрокардиограмма | H | Kept as is. |
| patient | пациент | бейтап | оорулуу | H | |
| doctor / clinician | врач | дарыгер | врач | H | |
| health worker | медработник | медицина кызматкери | медициналык кызматкер | H | |
| hospital with a cardiology unit | стационар с кардиологическим отделением | кардиология бөлүмү бар оорукана | | H | |
| expert / expert centre | эксперт / экспертный центр | эксперт / эксперттик борбор | адис / адистер борбору | M | *адис* is more native; *эксперт* matches the Russian UI. |
| symptoms | симптомы | симптомдор | белгилер | M | *Белги* is kept for ECG "signs/patterns", so that symptoms and ECG signs stay distinct. |
| sign / pattern (on the ECG) | признак | белги | | M | |
| chest pain | боль в груди | көкүрөктөгү оору | көкүрөк оорусу | H | |
| short of breath | одышка | ентигүү | дем кысылуу | M | |
| fainting | обморок | эсинен тануу | эс-учун жоготуу | M | |
| palpitations | сердцебиение | жүрөктүн катуу кагышы | жүрөк кагуу; жүрөктүн тез согушу | L | Needs a term that a patient would also use. |
| weakness, dizziness | слабость, головокружение | алсыздык, баш айлануу | | H | |
| blood pressure | АД | кан басымы | артериялык кан басымы (АКБ) | H | |
| pulse | пульс | пульс | тамыр кагышы | M | Kept as *пульс*, common in practice. |
| breathing rate | частота дыхания | дем алуу жыштыгы | | M | |
| heart rate | ЧСС | ЧСС | жүрөктүн кагуу жыштыгы | L | Russian abbreviation kept. A Kyrgyz abbreviation was not confirmed. |
| heart attack | инфаркт | инфаркт | жүрөк приступу | M | *инфаркт* is used in Kyrgyz media ([24.kg](https://24.kg/kyrgyzcha/159994_onokot_oorularyi_bar_beytaptar_uchun_oorukanalarda_orundar_jetishtuu/)). |
| acute ischaemia | острая ишемия | курч ишемия | | M | |
| acute coronary syndrome | острый коронарный синдром | курч коронардык синдром | | M | |
| atrial fibrillation | фибрилляция предсердий | фибрилляция предсердий (дүлөйчөлөрдүн фибрилляциясы) | дүлөйчөлөрдүн фибрилляциясы; жыбырма аритмия | L | Russian term kept first. *Дүлөйчө* = atrium in [ky Wikipedia "Жүрөк"](https://ky.wikipedia.org/wiki/Жүрөк). A 2024 Kyrgyz paper title uses "дүлөйчөлүк фибрилляция" (Vestnik MUK No. 2 (54), 2024, search snippet only). |
| atria / ventricles | предсердия / желудочки | дүлөйчөлөр / карынчалар | | M | From ky Wikipedia. |
| sinus rhythm | синусовый ритм | синус ритми | синустук ритм | M | |
| irregular rhythm | нерегулярный ритм | ритм бир калыпта эмес | ритм туура эмес | M | |
| P wave | зубец P | P тиши (P тиштери) | P зубеци | L | Kyrgyz textbook term not confirmed. |
| ST elevation | подъём сегмента ST | ST сегментинин көтөрүлүшү | | M | |
| lead (ECG) | отведение | отведение (II отведение, отведениелер) | тармак | L | Kept in Russian. A native Kyrgyz term was not found. |
| bundle branch block | блокада ножек пучка Гиса | Гис тутамынын буттарынын блокадасы | | L | Literal calque. Check against the KRSU dictionary. |
| troponin | тропонин | тропонин | | H | |
| paper speed / gain | скорость ленты / усиление | лентанын ылдамдыгы / күчөтүү | | M | |
| strip (ECG paper) | лента | лента | тасма | M | *лента* is what users see on the machine. |
| suspected | подозрение | шек бар | шектүү; болушу мүмкүн | M | A tag next to a finding. Headlines use *болушу мүмкүн* ("may be"). |
| diagnosis | диагноз | диагноз | | H | |
| protocol | протокол | протокол | | H | |
| case | случай | учур | окуя | M | |
| per minute | /мин | /мүн | /мин | M | |

### 3.3 UI terms

| English | Kyrgyz draft | Note |
|---|---|---|
| Home / History / Settings | Башкы бет / Тарых / Жөндөөлөр | Android Kyrgyz conventions. |
| Send / Cancel / Done / Continue | Жөнөтүү / Жокко чыгаруу / Даяр / Улантуу | |
| Draft (translation) | долбоор | |
| Account | Каттоо эсеби | |

## 4. Strings we are least sure about

| Key / place | Kyrgyz draft | Concern |
|---|---|---|
| `urgencyAmber` | Дарыгер кароосу керек | Does it say "soon" strongly enough, without sounding like an emergency? |
| `urgencyGreen` | Шашылыш белги табылган жок | Must not read as "healthy" or "normal". |
| `noticeAf`, amber headline | Фибрилляция предсердий (дүлөйчөлөрдүн фибрилляциясы) болушу мүмкүн | Mixed Russian and Kyrgyz. Which form do feldshers recognise? |
| `noticeRhythmOnly` | … Гис тутамынын буттарынын блокадасын … | Literal calque of the Russian anatomical term. |
| `symPalpitations` | Жүрөктүн катуу кагышы | "Strong beating" vs "fast beating" vs "feeling the heartbeat". |
| `leadsFound`, `ecgTrace`, demo detail "II, III, aVF отведениелеринде" | отведение(лер) | A Russian word with Kyrgyz suffixes. Acceptable? |
| demo amber finding | Ритм бир калыпта эмес, P тиштери так көрүнбөйт | The term for "P wave". |
| demo amber detail and step 1 | ЧСС … 180/мүн ашык | Russian abbreviation kept. Is "180/мүн ашык" natural? |
| demo red step 4 | Дарыларды протоколго жана ыйгарым укугуңузга ылайык гана бериңиз | Is *ыйгарым укук* ("authority, scope of practice") clear to a feldsher? |
| `disclaimerFirstLaunch` | … чечим кабыл алууга жардам берет … | Legal-safety text. Check that it clearly says "not a diagnosis". |
| `stepOf` | {b} кадамдын {a}-кадамы | Alternatives: "Кадам {a} / {b}", "{a}-кадам ({b} кадамдан)". |
| `patientSub` | Милдеттүү эмес, бирок кеңештер так болот | Follows the Russian ("more precise"). The English says "safer". |
| `pendingSync` (plural) | {n} учур интернетти күтүүдө | Kyrgyz has no plural agreement after a number. Check the wording. |

Known gap outside the translation: the demo values for `layout` (`3-channel strip`, `unknown`)
come from data and are shown in English in every language.

## 4b. New strings of the real analysis (2026-12-25), RU and KY to review

All of these were machine-drafted, **the Russian ones too**, and none has been reviewed. Most important: the texts that
say what was *not* checked (`patternsUnavailable`), what to do with a poor photo that shows something urgent
(`alarmInPoorPhoto`, `retakeToo`), and the names of findings.

### Screens

| Key | English | Russian | Kyrgyz draft |
|---|---|---|---|
| `welcomeBody` | Take a photo of a paper ECG. The app shows how urgent it may be and what to do next. An analysis server on this computer reads the photo; without it only the demo cases work. | Сфотографируйте бумажную ЭКГ. Приложение покажет, насколько это может быть срочно, и что делать дальше. Фото читает сервер анализа на этом компьютере; без него работают только демо-случаи. | Кагаз ЭКГны сүрөткө тартыңыз. Колдонмо абал канчалык шашылыш болушу мүмкүн экенин жана мындан ары эмне кылуу керегин көрсөтөт. Сүрөттү ушул компьютердеги талдоо сервери окуйт; ансыз демо учурлар гана иштейт. |
| `cropStub` | Demo: this sheet is drawn, and its corners are already known. | Демо: этот лист нарисован, его углы уже известны. | Демо: бул барак тартылган, анын бурчтары белгилүү. |
| `onDevice` | Demo: nothing is analysed | Демо: анализ не выполняется | Демо: талдоо жүргүзүлбөйт |
| `dataText` | On this phone: the result, lead II, age group, sex and symptoms for the last 50 cases. The photo is not kept. No names or ID numbers. For the analysis the photo goes to the analysis server on this computer, which does not keep it. Age, sex and symptoms are not sent. | На телефоне: результат, отведение II, возрастная группа, пол и симптомы последних 50 случаев. Фото не сохраняется. Без имён и номеров документов. Для анализа фото передаётся на сервер анализа на этом компьютере, который его не хранит. Возраст, пол и симптомы не передаются. | Ушул телефондо: акыркы 50 учурдун жыйынтыгы, II отведениеси, жаш тобу, жынысы жана симптомдору. Сүрөт сакталбайт. Аты-жөнү жана документ номерлери жок. Талдоо үчүн сүрөт ушул компьютердеги талдоо серверине жөнөтүлөт, ал аны сактабайт. Жашы, жынысы жана симптомдор жөнөтүлбөйт. |
| `demoBanner` | DEMO: invented case, no real analysis | ДЕМО: вымышленный случай, без анализа | ДЕМО: ойдон чыгарылган учур, талдоо жок |
| `demoTag` | Demo | Демо | Демо үлгү |
| `useDemo` | Open a demo sheet | Открыть демо-лист | Демо баракты ачуу |
| `demoOnline` | Demo: pretend that the phone is online | Демо: считать, что телефон в сети | Демо: телефондо интернет бар деп эсептөө |
| `testModeNote` | Test mode: the server returns readings saved earlier. | Тестовый режим: сервер отдаёт ранее сохранённые данные. | Сыноо режими: сервер мурда сакталган маалыматты кайтарат. |
| `serverTitle` | Analysis server | Сервер анализа | Талдоо сервери |
| `serverAddress` | Address | Адрес | Дареги |
| `serverHint` | Only a server on this computer: 127.0.0.1 or localhost, and 10.0.2.2 in the Android emulator. | Только сервер на этом компьютере: 127.0.0.1 или localhost, а в эмуляторе Android — 10.0.2.2. | Ушул компьютердеги сервер гана: 127.0.0.1 же localhost, Android эмуляторунда 10.0.2.2. |
| `serverNotAllowed` | This address is not allowed. The old one stays. | Этот адрес не разрешён. Остаётся прежний. | Бул дарекке уруксат жок. Мурдагысы калат. |
| `serverCheck` | Save and check | Сохранить и проверить | Сактап, текшерүү |
| `serverReady` | Server ready | Сервер готов | Сервер даяр |
| `serverTest` | Server: test mode | Сервер: тест | Сервер: сыноо режими |
| `serverLoading` | Server starting | Сервер запускается | Сервер иштей баштады |
| `serverFailed` | Server: model error | Сервер: ошибка модели | Сервер: модель катасы |
| `serverDown` | No server | Нет сервера | Сервер жок |
| `readingPhoto` | The server is reading the photo. This can take a minute. | Сервер читает фото. Это может занять минуту. | Сервер сүрөттү окуп жатат. Бир мүнөткө чейин созулушу мүмкүн. |
| `cornersFound` | The server found these corners. Move them only if they are wrong. | Сервер нашёл эти углы. Двигайте их, только если они неверны. | Бул бурчтарды сервер тапты. Туура эмес болсо гана жылдырыңыз. |
| `cornersNotFound` | The server did not find the ECG grid. Put the points on its corners yourself, or retake the photo. | Сервер не нашёл сетку ЭКГ. Поставьте точки на её углы сами или переснимите. | Сервер ЭКГ торчосун тапкан жок. Чекиттерди анын бурчтарына өзүңүз коюңуз же кайра тартыңыз. |
| `tryAgain` | Try again | Повторить | Кайра аракет кылуу |
| `failKept` | There is no result yet. The photo and your answers are kept. | Результата пока нет. Фото и ваши ответы сохранены. | Азырынча жыйынтык жок. Сүрөт жана жоопторуңуз сакталды. |
| `failUnreachable` | The analysis server does not answer. Start it on the computer, then try again. | Сервер анализа не отвечает. Запустите его на компьютере и повторите. | Талдоо сервери жооп бербей жатат. Аны компьютерде иштетип, кайра аракет кылыңыз. |
| `failTimeout` | The server took too long to answer. | Сервер отвечал слишком долго. | Сервер өтө көпкө жооп берген жок. |
| `failBusy` | The server is busy with other photos. Wait a few seconds. | Сервер занят другими фото. Подождите несколько секунд. | Сервер башка сүрөттөр менен алек. Бир нече секунд күтүңүз. |
| `failLoading` | The server is still starting. Wait a minute. | Сервер ещё запускается. Подождите минуту. | Сервер дагы эле иштей баштап жатат. Бир мүнөт күтүңүз. |
| `failModel` | The server could not load its model. Look at the server window on the computer. | Сервер не смог загрузить модель. Посмотрите окно сервера на компьютере. | Сервер моделди жүктөй алган жок. Компьютердеги сервер терезесин караңыз. |
| `failBroken` | The answer of the server is damaged or incomplete, so it is not shown. | Ответ сервера повреждён или неполон, поэтому он не показан. | Сервердин жообу бузулган же толук эмес, ошондуктан көрсөтүлбөйт. |
| `failPhoto` | This file cannot be read. Choose a JPEG or PNG photo. | Этот файл не читается. Выберите фото JPEG или PNG. | Бул файл окулбайт. JPEG же PNG сүрөттү тандаңыз. |
| `failTooLarge` | This photo is too large: 20 MB or 60 megapixels at most. | Фото слишком большое: не более 20 МБ и 60 мегапикселей. | Сүрөт өтө чоң: 20 МБ жана 60 мегапикселден ашпашы керек. |
| `failCorners` | The server cannot use these corners. Go back and correct them. | Сервер не может использовать эти углы. Вернитесь и исправьте их. | Сервер бул бурчтарды колдоно албайт. Артка кайтып, оңдоңуз. |
| `failServer` | The server reported an error. | Сервер сообщил об ошибке. | Сервер ката жөнүндө билдирди. |
| `failStep` | Part of the analysis failed on the server. The photo may be fine. | Часть анализа на сервере не выполнена. Возможно, фото хорошее. | Сервердеги талдоонун бир бөлүгү аткарылган жок. Сүрөт жакшы болушу мүмкүн. |
| `whyNoPage` | No ECG sheet was found. Put the whole sheet in the frame, on a dark background. | Лист ЭКГ не найден. Снимите лист целиком на тёмном фоне. | ЭКГ барагы табылган жок. Баракты толугу менен күңүрт фондо тартыңыз. |
| `whyCutOff` | Part of the sheet is outside the photo. Keep all four corners in the frame. | Часть листа не попала в кадр. Все четыре угла должны быть видны. | Барактын бир бөлүгү кадрга кирбей калды. Төрт бурчу тең көрүнсүн. |
| `whyTooSmall` | The sheet is too small in the photo. Move closer. | Лист на фото слишком мелкий. Подойдите ближе. | Барак сүрөттө өтө кичине. Жакыныраак келиңиз. |
| `whyBlurry` | The photo is blurred. Hold the phone still until it is in focus. | Фото размыто. Держите телефон неподвижно, пока он наводит резкость. | Сүрөт бүдөмүк. Телефонду кыймылдатпай, так көрүнгөнчө кармаңыз. |
| `whyTooDark` | The photo is too dark. Add light. | Фото слишком тёмное. Добавьте света. | Сүрөт өтө караңгы. Жарык кошуңуз. |
| `whyGlare` | The paper reflects light. Turn off the flash or change the angle. | Бумага бликует. Выключите вспышку или измените угол. | Кагаз жарыкты чагылдырып жатат. Вспышканы өчүрүңүз же бурчту өзгөртүңүз. |
| `whyUnevenLight` | A shadow covers part of the sheet. Use even light. | На листе тень. Нужен ровный свет. | Баракка көлөкө түшүп турат. Жарык бирдей болсун. |
| `whyUpsideDown` | The sheet is upside down. Turn it, then retake the photo. | Лист перевёрнут. Поверните его и переснимите. | Барак тескери турат. Аны буруп, кайра тартыңыз. |
| `whyLeadsMissing` | Some leads could not be read. Flatten the sheet and take the photo from closer. | Некоторые отведения не прочитаны. Расправьте лист и снимите ближе. | Айрым отведениелер окулган жок. Баракты түздөп, жакыныраактан тартыңыз. |
| `whySignalImplausible` | What was read does not look like an ECG trace. Check the corners, or retake the photo. | Прочитанное не похоже на кривую ЭКГ. Проверьте углы или переснимите. | Окулган сызык ЭКГга окшобойт. Бурчтарды текшериңиз же кайра тартыңыз. |
| `whyUnsupportedLayout` | The rows of the ECG are not where the app expects them. Flatten the sheet and check the corners. The app reads sheets with 3 rows of 4 leads and lead II below. | Ряды ЭКГ не там, где их ждёт приложение. Расправьте лист и проверьте углы. Приложение читает листы с 3 рядами по 4 отведения и отведением II внизу. | ЭКГ катарлары колдонмо күткөн жерде эмес. Баракты түздөп, бурчтарын текшериңиз. Колдонмо 4 отведениеден 3 катары жана ылдыйда II отведениеси бар барактарды окуйт. |
| `whyOther` | The photo did not pass the check. Retake it. | Фото не прошло проверку. Переснимите. | Сүрөт текшерүүдөн өткөн жок. Кайра тартыңыз. |
| `alarmInPoorPhoto` | The app found something in this photo that may be urgent. Look at the result first, then retake the photo. | На этом фото приложение нашло то, что может быть срочным. Сначала посмотрите результат, затем переснимите. | Колдонмо бул сүрөттөн шашылыш болушу мүмкүн болгон белгини тапты. Адегенде жыйынтыкты көрүп, анан кайра тартыңыз. |
| `retakeToo` | The photo is hard to read. Act on this result, and also take a new photo. | Фото плохо читается. Действуйте по этому результату и сделайте новое фото. | Сүрөт начар окулат. Ушул жыйынтык боюнча аракет кылып, жаңы сүрөт да тартыңыз. |
| `patternsUnavailable` | Heart attack signs and other patterns were NOT checked: this part of the server did not work. Only the rhythm was checked. | Признаки инфаркта и другие признаки НЕ проверены: эта часть сервера не работала. Проверен только ритм. | Инфаркттын жана башка белгилер текшерилген ЖОК: сервердин бул бөлүгү иштеген жок. Ритм гана текшерилди. |
| `assumed` | assumed, not measured | принято, не измерено | божомол, өлчөнгөн эмес |
| `photoGood` | readable | читается | окулат |
| `photoPoor` | hard to read | плохо читается | начар окулат |
| `realTrace` | Read from the photo. Compare it with the paper. | Прочитано с фото. Сравните с бумагой. | Сүрөттөн окулду. Кагаз менен салыштырыңыз. |
| `noTrace` | Lead II was not read, so there is no trace to show. | Отведение II не прочитано, поэтому кривой нет. | II отведение окулган жок, ошондуктан сызык көрсөтүлбөйт. |
| `showResult` | Show the result | Показать результат | Жыйынтыкты көрсөтүү |
| `sendNotBuilt` | The app cannot send cases yet, and nothing was sent. Save the PDF and send it in your usual way. It holds no name. | Приложение пока не умеет отправлять случаи, ничего не отправлено. Сохраните PDF и отправьте его привычным способом. Имени в нём нет. | Колдонмо азырынча учурларды жөнөтө албайт, эч нерсе жөнөтүлгөн жок. PDFти сактап, көнүмүш жол менен жөнөтүңүз. Анда аты-жөнү жок. |
| `leadsRead` | {n} of 12 | {n} из 12 | 12ден {n} |
| `leadsNotRead` | Not read: {list} | Не прочитаны: {list} | Окулган жок: {list} |

### Findings and headlines (`mobile/lib/data/real_case.dart`), also for the cardiologist

| English | Russian | Kyrgyz draft |
|---|---|---|
| The analysis did not finish. The photo may be fine: try again | Анализ не завершён. Возможно, фото хорошее: попробуйте ещё раз | Талдоо аягына чыккан жок. Сүрөт жакшы болушу мүмкүн: кайра аракет кылыңыз |
| Only the rhythm was checked: no urgent sign found in it | Проверен только ритм: неотложных признаков в нём не найдено | Ритм гана текшерилди: анда шашылыш белги табылган жок |
| Found by the app, to be confirmed by a doctor | Найдено приложением, нужно подтверждение врача | Колдонмо тапты, дарыгер тастыкташы керек |
| Seen in a reading that is not reliable. Check it with a new photo | Замечено при ненадёжном чтении. Проверьте по новому фото | Ишенимсиз окууда байкалды. Жаңы сүрөт менен текшериңиз |
| Fast heart rate | Частый ритм (тахикардия) | Жүрөк тез согот (тахикардия) |
| Slow heart rate | Редкий ритм (брадикардия) | Жүрөк жай согот (брадикардия) |
| Irregular rhythm, possible atrial fibrillation | Нерегулярный ритм, возможна фибрилляция предсердий | Ритм бир калыпта эмес, фибрилляция предсердий болушу мүмкүн |
| Very fast rhythm with wide complexes, possible ventricular tachycardia | Очень частый ритм с широкими комплексами, возможна желудочковая тахикардия | Кеңири комплекстүү өтө тез ритм, карынчалык тахикардия болушу мүмкүн |
| Very slow regular rhythm, possible heart block | Очень редкий регулярный ритм, возможна АВ-блокада | Өтө жай, бир калыптагы ритм, АВ-блокада болушу мүмкүн |
| Another rhythm finding | Другая находка в ритме | Ритмдеги башка белги |
| Pattern seen in a heart attack, recent or old | Признаки, возможные при инфаркте, свежем или старом | Жаңы же эски инфарктта болушу мүмкүн болгон белгилер |
| Changes of the ST segment or T wave | Изменения сегмента ST или зубца T | ST сегментинин же T тишинин өзгөрүүлөрү |
| Pattern of a conduction disorder | Признаки нарушения проводимости | Өткөрүмдүүлүк бузулушунун белгилери |
| Pattern of a thickened heart muscle (hypertrophy) | Признаки утолщения сердечной мышцы (гипертрофии) | Жүрөк булчуңунун калыңдашынын белгилери (гипертрофия) |
| Suspected atrial fibrillation | Подозрение на фибрилляцию предсердий | Фибрилляция предсердий болушу мүмкүн |
| A pattern to check | Признак, который нужно проверить | Текшериле турган белги |

## 4c. Build for phone tests (2026-12-26), RU and KY to review

Shown only in the build for the [test-access mode](../contracts/analysis-v1.md#5-test-access-mode). Machine-drafted, the Russian
too. Most important: `testPagesOnly` and the login page must clearly forbid a real patient's ECG.

| Key | English | Russian | Kyrgyz draft |
|---|---|---|---|
| `testPagesOnly` | Test version: printed test pages only. No real patient ECG. | Тестовая версия: только печатные тестовые листы. Не ЭКГ реального пациента. | Сыноо версиясы: басылган сыноо барактары гана. Чыныгы бейтаптын ЭКГсы эмес. |
| `welcomeBodyTest` | Take a photo of a printed test page. The app shows how urgent the ECG may be and what to do next. The photo goes over the internet to the test server of the project, which reads it and does not keep it. | Сфотографируйте печатный тестовый лист. Приложение покажет, насколько срочной может быть ЭКГ, и что делать дальше. Фото передаётся через интернет на тестовый сервер проекта, который читает его и не хранит. | Басылган сыноо барагын сүрөткө тартыңыз. Колдонмо ЭКГ канчалык шашылыш болушу мүмкүн экенин жана мындан ары эмне кылуу керегин көрсөтөт. Сүрөт интернет аркылуу долбоордун сыноо серверине жөнөтүлөт, ал аны окуйт жана сактабайт. |
| `dataTextTest` | On this phone: the result, lead II, age group, sex and symptoms for the last 50 cases. The photo is not kept. No names or ID numbers. For the analysis the photo goes over the internet to the test server of the project, which does not keep it. The internet service in between may technically be able to see it: use printed test pages only. Age, sex and symptoms are not sent. | На телефоне: результат, отведение II, возрастная группа, пол и симптомы последних 50 случаев. Фото не сохраняется. Без имён и номеров документов. Для анализа фото передаётся через интернет на тестовый сервер проекта, который его не хранит. Промежуточный интернет-сервис технически может его увидеть: снимайте только печатные тестовые листы. Возраст, пол и симптомы не передаются. | Ушул телефондо: акыркы 50 учурдун жыйынтыгы, II отведениеси, жаш тобу, жынысы жана симптомдору. Сүрөт сакталбайт. Аты-жөнү жана документ номерлери жок. Талдоо үчүн сүрөт интернет аркылуу долбоордун сыноо серверине жөнөтүлөт, ал аны сактабайт. Ортодогу интернет кызматы аны техникалык жактан көрүшү мүмкүн: басылган сыноо барактарын гана тартыңыз. Жашы, жынысы жана симптомдор жөнөтүлбөйт. |
| `serverFixed` | Test server of the project. This version uses no other address. | Тестовый сервер проекта. Другие адреса эта версия не использует. | Долбоордун сыноо сервери. Бул версия башка даректи колдонбойт. |
| `serverLogin` | Log in again | Войдите снова | Кайра кириңиз |
| `failLogin` | The login has ended. Reload the page and log in, then take the photo again. | Вход больше не действует. Обновите страницу, войдите и сделайте фото снова. | Кирүү мөөнөтү бүттү. Баракчаны жаңыртып, кайра кирип, сүрөттү кайра тартыңыз. |
| `failTooOften` | Too many photos in a short time. Wait a minute. | Слишком много фото за короткое время. Подождите минуту. | Кыска убакытта өтө көп сүрөт жөнөтүлдү. Бир мүнөт күтүңүз. |
| `failUnreachableTest` | The test server does not answer. It works only during the agreed session. Try again, or reload the page. | Тестовый сервер не отвечает. Он работает только во время согласованной сессии. Повторите или обновите страницу. | Сыноо сервери жооп бербей жатат. Ал макулдашылган убакта гана иштейт. Кайра аракет кылыңыз же баракчаны жаңыртыңыз. |
| `failModelTest` | The server could not load its model. Tell the person who runs the test. | Сервер не смог загрузить модель. Сообщите тому, кто проводит тест. | Сервер моделди жүктөй алган жок. Сыноону өткөргөн адамга айтыңыз. |

On a computer (tablet and phone keep the camera), in every build:

| Key | English | Russian | Kyrgyz draft |
|---|---|---|---|
| `newEcgSubFile` | Choose a photo of the paper ECG | Выберите фото бумажной ЭКГ | Кагаз ЭКГнын сүрөтүн тандаңыз |
| `chooseFile` | Choose a photo file | Выбрать файл с фото | Сүрөт файлын тандоо |
| `chooseFileHint` | Take the photo with a phone, copy it to this computer, then choose the file (JPEG or PNG). | Сделайте фото телефоном, скопируйте его на этот компьютер и выберите файл (JPEG или PNG). | Телефон менен сүрөткө тартып, аны ушул компьютерге көчүрүп, файлды тандаңыз (JPEG же PNG). |

Login page (`backend/ecg_server/access.py`):

| English | Russian | Kyrgyz draft |
|---|---|---|
| Printed test pages only. No real patient ECG. | Только распечатанные тестовые страницы. Не ЭКГ реального пациента. | Басып чыгарылган сыноо барактары гана. Чыныгы бейтаптын ЭКГсы эмес. |
| Access code | Код доступа | Кирүү коду |
| Log in | Войти | Кирүү |
| Wrong code. | Неверный код. | Код туура эмес. |
| Too many attempts. Wait 5 minutes. | Слишком много попыток. Подождите 5 минут. | Аракеттер өтө көп. 5 мүнөт күтүңүз. |

## 5. Review procedure

1. **Reviewer.** A native Kyrgyz speaker with a medical background, ideally one who trains
   feldshers or works at a FAP or CFM. Record the name, role and date in the sign-off table
   below.
2. **Material.** This file, the table in `mobile/tool/gen_arb.py` (English / Russian / Kyrgyz,
   side by side), the Kyrgyz texts in `mobile/lib/data/demo_cases.dart`, and the screenshots
   (`node shots.mjs <dir> ky` on the web build, as described in `mobile/README.md`).
3. **Order of review.**
   1. The urgency labels (section 3.1) and every safety notice (`disclaimer*`, `notice*`,
      `symptomsOverride`, `kyDraftNote`, `limitationsText`).
   2. The clinical glossary (section 3.2): pick one term per concept and keep it everywhere.
   3. The strings in section 4.
   4. All remaining strings, read on the screens, not only in the table.
4. **What to check.** The meaning matches the Russian (the Russian is the clinical reference).
   Nothing reads as "normal" or as a diagnosis. Wording is short and polite. Placeholders
   (`{n}`, `{list}`, `{a}`, `{b}`, `{app}`, `{model}`, `{date}`) and the plural syntax are
   unchanged.
5. **Apply the changes.** Edit only the third column in `tool/gen_arb.py` and the third
   `LocalText` argument in `demo_cases.dart`. Then run `python tool/gen_arb.py lib/l10n`,
   `flutter gen-l10n`, `flutter analyze` and `flutter test`. Take new Kyrgyz screenshots and
   fix any overflow by shortening the wording.
6. **Clinical sign-off.** Any change to the meaning of a clinical text goes to the
   cardiologist review (OPEN_QUESTIONS C1/C7) in all three languages.
7. **Release.** Only after steps 1 to 6: change `KY_STATUS` in `gen_arb.py` and the
   `kyDraftNote` text to say "reviewed on <date>", update the glossary confidence to
   "reviewed", and note the review in `docs/PLAN.md`.

| Reviewer | Role | Date | Scope | Result |
|---|---|---|---|---|
| | | | | |

## 6. Sources

- Project research on languages and terminology resources:
  [research 02, section 6](../research/02-kyrgyz-context.md#6-languages). It lists the State
  Language Commission's 2024 Russian-Kyrgyz dictionary of medical terms and the KRSU
  Russian-Kyrgyz medical dictionary (2022). Neither was consulted for this draft. The
  reviewer should use them.
- Kyrgyz Wikipedia, "Жүрөк" (heart): дүлөйчө (atrium), карынча (ventricle).
  <https://ky.wikipedia.org/wiki/Жүрөк>. Read on 2026-11-04.
- 24.kg (Kyrgyz edition), 2020: *инфаркт*, *тез жардам*, *оорукана*, *Улуттук кардиология
  борбору* used in news text.
  <https://24.kg/kyrgyzcha/159994_onokot_oorularyi_bar_beytaptar_uchun_oorukanalarda_orundar_jetishtuu/>
- Vestnik MUK No. 2 (54), 2024, a Kyrgyz-language paper on atrial fibrillation in rheumatic
  heart disease ("дүлөйчөлүк фибрилляция"). Seen as a search-result title only; the PDF
  link returned 404. **Unverified.**
- All other choices are the drafter's judgement and are **unverified**. Online searches for
  Kyrgyz MoH protocols in Kyrgyz (AF, STEMI) found no usable text.
