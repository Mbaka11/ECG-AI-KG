// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for Russian (`ru`).
class AppLocalizationsRu extends AppLocalizations {
  AppLocalizationsRu([String locale = 'ru']) : super(locale);

  @override
  String get navHome => 'Главная';

  @override
  String get history => 'История';

  @override
  String get settings => 'Настройки';

  @override
  String get welcomeTitle => 'Помощь в чтении ЭКГ';

  @override
  String get welcomeBody =>
      'Сфотографируйте бумажную ЭКГ. Приложение покажет, насколько это может быть срочно, и что делать дальше. Фото читает сервер анализа на этом компьютере; без него работают только демо-случаи.';

  @override
  String get researchTitle => 'Исследовательский прототип';

  @override
  String get disclaimerFirstLaunch =>
      'Исследовательский прототип. Помощь в принятии решений для обученного медработника. Не является диагнозом. Не заменяет клиническое решение или кардиолога.';

  @override
  String get iUnderstand => 'Я понимаю';

  @override
  String get start => 'Начать';

  @override
  String get newEcg => 'Новая ЭКГ';

  @override
  String get newEcgSub => 'Сфотографируйте бумажную ЭКГ';

  @override
  String get fromGallery => 'Из галереи';

  @override
  String get howToPhoto => 'Как фотографировать';

  @override
  String get recentCases => 'Последние';

  @override
  String get seeAll => 'Показать все';

  @override
  String get noCases => 'Случаев пока нет. Здесь появятся ваши ЭКГ.';

  @override
  String get historyHint => 'Случаи хранятся на этом телефоне (последние 50).';

  @override
  String get syncSynced => 'Отправлено';

  @override
  String get syncPending => 'Ждёт интернета';

  @override
  String get syncLocal => 'Только на телефоне';

  @override
  String get sexF => 'Женщина';

  @override
  String get sexM => 'Мужчина';

  @override
  String get guideTitle => 'Перед фотографией';

  @override
  String get tipFlat => 'Расправьте лист';

  @override
  String get tipFlatSub =>
      'Сгиб закрывает кривую. Это главная причина, почему фото не читается.';

  @override
  String get tipDark => 'Однотонный тёмный фон';

  @override
  String get tipDarkSub => 'Положите лист на тёмный стол или ткань.';

  @override
  String get tipCorners => 'Видны все четыре угла';

  @override
  String get tipCornersSub =>
      'Поверните лист горизонтально. Держите телефон прямо над ним.';

  @override
  String get tipLight => 'Хороший свет, без тени';

  @override
  String get tipLightSub =>
      'Дневной свет, без вспышки. Фото цветное: без чёрно-белого фильтра.';

  @override
  String get newEcgSubFile => 'Выберите фото бумажной ЭКГ';

  @override
  String get chooseFile => 'Выбрать файл с фото';

  @override
  String get chooseFileHint =>
      'Сделайте фото телефоном, скопируйте его на этот компьютер и выберите файл (JPEG или PNG).';

  @override
  String get openCamera => 'Открыть камеру';

  @override
  String get cameraHint => 'Все четыре угла внутри рамки';

  @override
  String get takePhoto => 'Сделать фото';

  @override
  String get hintFlat => 'Ровно';

  @override
  String get hintDark => 'Тёмный фон';

  @override
  String get hintSideways => 'Горизонтально';

  @override
  String get gallery => 'Галерея';

  @override
  String get photoUnreadable => 'Не удалось открыть фото. Выберите другое.';

  @override
  String get sampleSt => 'Демо: ST';

  @override
  String get sampleAf => 'Демо: ФП';

  @override
  String get sampleSinus => 'Демо: синусовый';

  @override
  String get samplePoor => 'Демо: согнутый лист';

  @override
  String get cropTitle => 'Проверьте углы';

  @override
  String get cropHelp =>
      'Четыре точки должны стоять на углах сетки ЭКГ. Перетащите точку или нажмите на неё, а затем на нужное место.';

  @override
  String get cropStub => 'Демо: этот лист нарисован, его углы уже известны.';

  @override
  String get cropReset => 'Сбросить';

  @override
  String get cropPreview => 'Выровненный лист';

  @override
  String get cropInvalid => 'Точки перепутаны. Верните их на углы.';

  @override
  String get cornerTl => 'Верхний левый угол';

  @override
  String get cornerTr => 'Верхний правый угол';

  @override
  String get cornerBr => 'Нижний правый угол';

  @override
  String get cornerBl => 'Нижний левый угол';

  @override
  String get foldAsk =>
      'Лист согнут или скручен? Расправьте его и сфотографируйте ещё раз.';

  @override
  String get qualityFold =>
      'Сгиб закрывает часть кривой. Расправьте лист и переснимите.';

  @override
  String get viewPaper => 'Бумага';

  @override
  String get viewReading => 'Прочитано';

  @override
  String get correctDemo => 'В этой демоверсии исправить значения пока нельзя.';

  @override
  String get demoTrace => 'Демо: синтетическая ЭКГ';

  @override
  String get enlarge => 'Увеличить';

  @override
  String get close => 'Закрыть';

  @override
  String get today => 'Сегодня';

  @override
  String get yesterday => 'Вчера';

  @override
  String get caseNotFound => 'Этого случая нет на телефоне.';

  @override
  String get checkTitle => 'Проверьте фото';

  @override
  String get overlayLegend =>
      'Синяя линия — то, что приложение прочитало с бумаги';

  @override
  String get qualityGood => 'Качество фото хорошее.';

  @override
  String get qualityPoor => 'Фото плохо читается. Пожалуйста, переснимите.';

  @override
  String get paperSpeed => 'Скорость ленты';

  @override
  String get gain => 'Усиление';

  @override
  String get leadsFound => 'Найдено отведений';

  @override
  String get layout => 'Формат';

  @override
  String get notFound => 'не найдено';

  @override
  String get correctValues => 'Значения неверны? Исправить';

  @override
  String get retake => 'Переснять';

  @override
  String get usePhoto => 'Продолжить';

  @override
  String get patientTitle => 'О пациенте';

  @override
  String get patientSub => 'Необязательно, но так советы будут точнее.';

  @override
  String get symptomsQ => 'Симптомы сейчас';

  @override
  String get symChestPain => 'Боль в груди';

  @override
  String get symBreathless => 'Одышка';

  @override
  String get symFainting => 'Обморок';

  @override
  String get symPalpitations => 'Сердцебиение';

  @override
  String get symWeakness => 'Слабость, головокружение';

  @override
  String get sex => 'Пол';

  @override
  String get age => 'Возраст';

  @override
  String get ageUnder40 => 'До 40';

  @override
  String get age40to64 => '40–64';

  @override
  String get age65plus => '65+';

  @override
  String get noNameNote =>
      'Имя и номер не нужны. Не фотографируйте имя пациента.';

  @override
  String get analysing => 'Анализ…';

  @override
  String get onDevice => 'Демо: анализ не выполняется';

  @override
  String get procPhoto => 'Выравнивание фото';

  @override
  String get procTrace => 'Чтение кривой';

  @override
  String get procRhythm => 'Проверка ритма и признаков';

  @override
  String get procReport => 'Подготовка рекомендаций';

  @override
  String get result => 'Результат';

  @override
  String get done => 'Готово';

  @override
  String get savePdf => 'Сохранить PDF';

  @override
  String get pdfReady => 'PDF готов: можно отправить или сохранить.';

  @override
  String get pdfFailed => 'Не удалось создать PDF. Попробуйте ещё раз.';

  @override
  String get urgencyRed => 'Срочно — действуйте сейчас';

  @override
  String get urgencyAmber => 'Нужна консультация врача';

  @override
  String get urgencyGreen => 'Без неотложных признаков';

  @override
  String get urgencyGrey => 'Нет результата';

  @override
  String get whatToDo => 'Что делать';

  @override
  String get findings => 'Что нашло приложение';

  @override
  String get suspected => 'подозрение';

  @override
  String get ecgTrace => 'ЭКГ (отведение II)';

  @override
  String get highlightLegend => 'Выделено: где найден признак';

  @override
  String get technical => 'Проверьте значения';

  @override
  String get imageQuality => 'Качество фото';

  @override
  String get caseId => 'Случай';

  @override
  String get sendToExpert => 'Отправить эксперту';

  @override
  String get send => 'Отправить';

  @override
  String get cancel => 'Отмена';

  @override
  String get forwardConsent =>
      'Фото ЭКГ, результат, возраст и пол будут отправлены в экспертный центр. Имя не отправляется. Пациент согласен.';

  @override
  String get forwardSent => 'Отправлено в экспертный центр.';

  @override
  String get forwardQueued =>
      'Нет интернета. Отправится автоматически при появлении связи.';

  @override
  String get disclaimerResult =>
      'Не диагноз. Зелёный результат не исключает болезнь. Если пациенту плохо — действуйте по протоколу и вызовите помощь.';

  @override
  String get noticeRhythmOnly =>
      'Оценён только ритм. Признаки инфаркта и блокады ножек пучка Гиса по этой ленте оценить нельзя.';

  @override
  String get noticeAf =>
      'Подозрение на фибрилляцию предсердий. Для подтверждения нужна ЭКГ длительностью более 30 с и врач.';

  @override
  String get noticeAcs =>
      'Одна ЭКГ не исключает острый коронарный синдром; нужны тропонин и клиническая оценка.';

  @override
  String get pendingReview => 'ожидает проверки кардиолога';

  @override
  String get language => 'Язык';

  @override
  String get kyDraftNote =>
      'Перевод на кыргызский — черновик. Медицинский специалист его ещё не проверил. Если сомневаетесь, сверьтесь с русским текстом.';

  @override
  String get account => 'Учётная запись';

  @override
  String get dataAndPrivacy => 'Данные и конфиденциальность';

  @override
  String get about => 'О приложении';

  @override
  String get showIntro => 'Показать вступление снова';

  @override
  String get whatWeStore => 'Что хранится';

  @override
  String get dataText =>
      'На телефоне: результат, отведение II, возрастная группа, пол и симптомы последних 50 случаев. Фото не сохраняется. Без имён и номеров документов. Для анализа фото передаётся на сервер анализа на этом компьютере, который его не хранит. Возраст, пол и симптомы не передаются.';

  @override
  String get limitations => 'Ограничения';

  @override
  String get limitationsText =>
      'Ещё не проверено на кыргызских ЭКГ. Может пропустить неотложное состояние. Качество фото влияет на результат. По короткой ленте оценивается только ритм.';

  @override
  String get demoBanner => 'ДЕМО: вымышленный случай, без анализа';

  @override
  String get demoTag => 'Демо';

  @override
  String get useDemo => 'Открыть демо-лист';

  @override
  String get demoOnline => 'Демо: считать, что телефон в сети';

  @override
  String get testModeNote =>
      'Тестовый режим: сервер отдаёт ранее сохранённые данные.';

  @override
  String get serverTitle => 'Сервер анализа';

  @override
  String get serverAddress => 'Адрес';

  @override
  String get serverHint =>
      'Только сервер на этом компьютере: 127.0.0.1 или localhost, а в эмуляторе Android — 10.0.2.2.';

  @override
  String get serverNotAllowed => 'Этот адрес не разрешён. Остаётся прежний.';

  @override
  String get serverCheck => 'Сохранить и проверить';

  @override
  String get serverReady => 'Сервер готов';

  @override
  String get serverTest => 'Сервер: тест';

  @override
  String get serverLoading => 'Сервер запускается';

  @override
  String get serverFailed => 'Сервер: ошибка модели';

  @override
  String get serverDown => 'Нет сервера';

  @override
  String get readingPhoto => 'Сервер читает фото. Это может занять минуту.';

  @override
  String get cornersFound =>
      'Сервер нашёл эти углы. Двигайте их, только если они неверны.';

  @override
  String get cornersNotFound =>
      'Сервер не нашёл сетку ЭКГ. Поставьте точки на её углы сами или переснимите.';

  @override
  String get tryAgain => 'Повторить';

  @override
  String get failKept => 'Результата пока нет. Фото и ваши ответы сохранены.';

  @override
  String get failUnreachable =>
      'Сервер анализа не отвечает. Запустите его на компьютере и повторите.';

  @override
  String get failTimeout => 'Сервер отвечал слишком долго.';

  @override
  String get failBusy =>
      'Сервер занят другими фото. Подождите несколько секунд.';

  @override
  String get failLoading => 'Сервер ещё запускается. Подождите минуту.';

  @override
  String get failModel =>
      'Сервер не смог загрузить модель. Посмотрите окно сервера на компьютере.';

  @override
  String get failBroken =>
      'Ответ сервера повреждён или неполон, поэтому он не показан.';

  @override
  String get failPhoto => 'Этот файл не читается. Выберите фото JPEG или PNG.';

  @override
  String get failTooLarge =>
      'Фото слишком большое: не более 20 МБ и 60 мегапикселей.';

  @override
  String get failCorners =>
      'Сервер не может использовать эти углы. Вернитесь и исправьте их.';

  @override
  String get failServer => 'Сервер сообщил об ошибке.';

  @override
  String get failStep =>
      'Часть анализа на сервере не выполнена. Возможно, фото хорошее.';

  @override
  String get testPagesOnly =>
      'Тестовая версия: только печатные тестовые листы. Не ЭКГ реального пациента.';

  @override
  String get welcomeBodyTest =>
      'Сфотографируйте печатный тестовый лист. Приложение покажет, насколько срочной может быть ЭКГ, и что делать дальше. Фото передаётся через интернет на тестовый сервер проекта, который читает его и не хранит.';

  @override
  String get dataTextTest =>
      'На телефоне: результат, отведение II, возрастная группа, пол и симптомы последних 50 случаев. Фото не сохраняется. Без имён и номеров документов. Для анализа фото передаётся через интернет на тестовый сервер проекта, который его не хранит. Промежуточный интернет-сервис технически может его увидеть: снимайте только печатные тестовые листы. Возраст, пол и симптомы не передаются.';

  @override
  String get serverFixed =>
      'Тестовый сервер проекта. Другие адреса эта версия не использует.';

  @override
  String get serverLogin => 'Войдите снова';

  @override
  String get failLogin =>
      'Вход больше не действует. Обновите страницу, войдите и сделайте фото снова.';

  @override
  String get failTooOften =>
      'Слишком много фото за короткое время. Подождите минуту.';

  @override
  String get failUnreachableTest =>
      'Тестовый сервер не отвечает. Он работает только во время согласованной сессии. Повторите или обновите страницу.';

  @override
  String get failModelTest =>
      'Сервер не смог загрузить модель. Сообщите тому, кто проводит тест.';

  @override
  String get whyNoPage =>
      'Лист ЭКГ не найден. Снимите лист целиком на тёмном фоне.';

  @override
  String get whyCutOff =>
      'Часть листа не попала в кадр. Все четыре угла должны быть видны.';

  @override
  String get whyTooSmall => 'Лист на фото слишком мелкий. Подойдите ближе.';

  @override
  String get whyBlurry =>
      'Фото размыто. Держите телефон неподвижно, пока он наводит резкость.';

  @override
  String get whyTooDark => 'Фото слишком тёмное. Добавьте света.';

  @override
  String get whyGlare => 'Бумага бликует. Выключите вспышку или измените угол.';

  @override
  String get whyUnevenLight => 'На листе тень. Нужен ровный свет.';

  @override
  String get whyUpsideDown => 'Лист перевёрнут. Поверните его и переснимите.';

  @override
  String get whyLeadsMissing =>
      'Некоторые отведения не прочитаны. Расправьте лист и снимите ближе.';

  @override
  String get whySignalImplausible =>
      'Прочитанное не похоже на кривую ЭКГ. Проверьте углы или переснимите.';

  @override
  String get whyUnsupportedLayout =>
      'Ряды ЭКГ не там, где их ждёт приложение. Расправьте лист и проверьте углы. Приложение читает листы с 3 рядами по 4 отведения и отведением II внизу.';

  @override
  String get whyOther => 'Фото не прошло проверку. Переснимите.';

  @override
  String get alarmInPoorPhoto =>
      'На этом фото приложение нашло то, что может быть срочным. Сначала посмотрите результат, затем переснимите.';

  @override
  String get retakeToo =>
      'Фото плохо читается. Действуйте по этому результату и сделайте новое фото.';

  @override
  String get patternsUnavailable =>
      'Признаки инфаркта и другие признаки НЕ проверены: эта часть сервера не работала. Проверен только ритм.';

  @override
  String get assumed => 'принято, не измерено';

  @override
  String get photoGood => 'читается';

  @override
  String get photoPoor => 'плохо читается';

  @override
  String get realTrace => 'Прочитано с фото. Сравните с бумагой.';

  @override
  String get noTrace => 'Отведение II не прочитано, поэтому кривой нет.';

  @override
  String get showResult => 'Показать результат';

  @override
  String get sendNotBuilt =>
      'Приложение пока не умеет отправлять случаи, ничего не отправлено. Сохраните PDF и отправьте его привычным способом. Имени в нём нет.';

  @override
  String leadsRead(int n) {
    return '$n из 12';
  }

  @override
  String leadsNotRead(String list) {
    return 'Не прочитаны: $list';
  }

  @override
  String bpm(int n) {
    return '$n/мин';
  }

  @override
  String ageYears(int n) {
    return '$n лет';
  }

  @override
  String pendingSync(int n) {
    String _temp0 = intl.Intl.pluralLogic(
      n,
      locale: localeName,
      other: '$n случаев ждут интернета',
      few: '$n случая ждут интернета',
      one: '$n случай ждёт интернета',
    );
    return '$_temp0';
  }

  @override
  String stepOf(int a, int b) {
    return 'Шаг $a из $b';
  }

  @override
  String symptomsOverride(String list) {
    return 'Есть симптомы: $list. Пациенту может быть нужна срочная помощь независимо от ЭКГ — действуйте по протоколу.';
  }

  @override
  String versions(String app, String model, String date) {
    return 'Приложение $app · Модель $model · Тексты протоколов $date';
  }
}
