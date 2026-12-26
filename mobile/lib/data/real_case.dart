import '../models/ecg_case.dart';
import '../server/analysis_answer.dart';
import '../widgets/ecg_trace.dart';
import 'demo_cases.dart';

/// Turns the server's answer into a case for the result screen.
///
/// No clinical instruction is written here: every action step is one of the sourced texts of
/// demo_cases.dart. The headlines and the names of the findings are descriptions, pending
/// cardiologist review like the rest; their Kyrgyz and Russian texts are listed in
/// docs/translation/KY_REVIEW.md, section 4b.
EcgCase caseFromAnswer(AnalysisAnswer a, {DateTime? at, int? age, String? sex, Set<Symptom> symptoms = const {}}) {
  final findings = [
    for (final (rule, level) in a.rhythm)
      // "signal_quality" is the rules saying that they refused the signal, not a finding.
      if (rule != 'signal_quality') (name: _rhythm[rule] ?? _otherRhythm, level: level),
    // The rule and the network may both suspect AF: say it once.
    for (final p in a.patterns)
      if (!(p == 'AFIB' && a.rhythm.any((r) => r.$1 == 'irregular_af')))
        (name: _patterns[p] ?? _otherPattern, level: Urgency.amber),
  ]..sort((x, y) => x.level.index.compareTo(y.level.index)); // red first

  final grey = a.urgency == Urgency.grey;
  final lead = a.leads['II'];
  return EcgCase(
    id: 'A-${a.id.substring(0, a.id.length.clamp(0, 8))}',
    createdAt: at ?? DateTime.now(),
    answer: a,
    urgency: a.urgency,
    headline: switch (a.urgency) {
      Urgency.grey => a.failedSteps.isEmpty ? demoCase(Scenario.grey).headline : _crashed,
      Urgency.green =>
        a.patternsStatus == PatternsStatus.ok ? demoCase(Scenario.green).headline : _greenRhythmOnly,
      _ => findings.firstOrNull?.name ?? _otherPattern,
    },
    findings: [
      for (final f in findings)
        Finding(
          f.name,
          suspected: f.level != Urgency.green,
          detail: grey ? _unreliable : (f.level == Urgency.green ? null : _toConfirm),
        ),
    ],
    steps: _steps(a),
    // A grey result has no rate: a number would look like a partial result.
    heartRate: grey ? null : a.heartRate?.round(),
    strip: lead == null ? null : EcgStrip(lead, a.fs),
    extraNotices: [
      if (_suspectsAf(a)) Notice.afConfirm,
      if (a.patternsStatus == PatternsStatus.notEnoughLeads) Notice.rhythmOnly,
      Notice.acsNotExcluded,
    ],
    age: age,
    sex: sex,
    symptoms: symptoms,
    sync: SyncState.localOnly,
  );
}

bool _suspectsAf(AnalysisAnswer a) => a.patterns.contains('AFIB') || a.rhythm.any((r) => r.$1 == 'irregular_af');

/// Existing, sourced texts only. Gap: there is no sourced text for a very fast or very slow
/// rhythm, infarction pattern without ST criteria, ST/T changes, conduction disorder or
/// hypertrophy. They get the general advice: act on the patient's state, show it to an expert.
List<ActionStep> _steps(AnalysisAnswer a) {
  final [_, sendNow, ...] = demoCase(Scenario.red).steps;
  final [dangerSigns, refer, longer, send] = demoCase(Scenario.amber).steps;
  final [retake, newEcg, unwell] = demoCase(Scenario.grey).steps;
  final af = _suspectsAf(a);
  return switch (a.urgency) {
    Urgency.red => [unwell, sendNow, if (af) dangerSigns],
    Urgency.amber when af => [dangerSigns, refer, longer, send],
    Urgency.amber => [send, unwell],
    Urgency.green => demoCase(Scenario.green).steps,
    // After a crash a new photo is not the answer.
    Urgency.grey => a.failedSteps.isEmpty ? [retake, newEcg, unwell] : [unwell, newEcg],
  };
}

const _crashed = LocalText(
  'The analysis did not finish. The photo may be fine: try again',
  'Анализ не завершён. Возможно, фото хорошее: попробуйте ещё раз',
  'Талдоо аягына чыккан жок. Сүрөт жакшы болушу мүмкүн: кайра аракет кылыңыз',
);
const _greenRhythmOnly = LocalText(
  'Only the rhythm was checked: no urgent sign found in it',
  'Проверен только ритм: неотложных признаков в нём не найдено',
  'Ритм гана текшерилди: анда шашылыш белги табылган жок',
);
const _toConfirm = LocalText(
  'Found by the app, to be confirmed by a doctor',
  'Найдено приложением, нужно подтверждение врача',
  'Колдонмо тапты, дарыгер тастыкташы керек',
);
const _unreliable = LocalText(
  'Seen in a reading that is not reliable. Check it with a new photo',
  'Замечено при ненадёжном чтении. Проверьте по новому фото',
  'Ишенимсиз окууда байкалды. Жаңы сүрөт менен текшериңиз',
);

/// Rules of ml/ecg_rules.
const _rhythm = {
  'tachycardia': LocalText('Fast heart rate', 'Частый ритм (тахикардия)', 'Жүрөк тез согот (тахикардия)'),
  'bradycardia': LocalText('Slow heart rate', 'Редкий ритм (брадикардия)', 'Жүрөк жай согот (брадикардия)'),
  'irregular_af': LocalText(
    'Irregular rhythm, possible atrial fibrillation',
    'Нерегулярный ритм, возможна фибрилляция предсердий',
    'Ритм бир калыпта эмес, фибрилляция предсердий болушу мүмкүн',
  ),
  'fast_wide_vt': LocalText(
    'Very fast rhythm with wide complexes, possible ventricular tachycardia',
    'Очень частый ритм с широкими комплексами, возможна желудочковая тахикардия',
    'Кеңири комплекстүү өтө тез ритм, карынчалык тахикардия болушу мүмкүн',
  ),
  'very_slow_avb': LocalText(
    'Very slow regular rhythm, possible heart block',
    'Очень редкий регулярный ритм, возможна АВ-блокада',
    'Өтө жай, бир калыптагы ритм, АВ-блокада болушу мүмкүн',
  ),
};
const _otherRhythm = LocalText('Another rhythm finding', 'Другая находка в ритме', 'Ритмдеги башка белги');

/// Groups of the pattern network (ADR 0005). MI mixes recent and old infarction.
const _patterns = {
  'MI': LocalText(
    'Pattern seen in a heart attack, recent or old',
    'Признаки, возможные при инфаркте, свежем или старом',
    'Жаңы же эски инфарктта болушу мүмкүн болгон белгилер',
  ),
  'STTC': LocalText(
    'Changes of the ST segment or T wave',
    'Изменения сегмента ST или зубца T',
    'ST сегментинин же T тишинин өзгөрүүлөрү',
  ),
  'CD': LocalText(
    'Pattern of a conduction disorder',
    'Признаки нарушения проводимости',
    'Өткөрүмдүүлүк бузулушунун белгилери',
  ),
  'HYP': LocalText(
    'Pattern of a thickened heart muscle (hypertrophy)',
    'Признаки утолщения сердечной мышцы (гипертрофии)',
    'Жүрөк булчуңунун калыңдашынын белгилери (гипертрофия)',
  ),
  'AFIB': LocalText(
    'Suspected atrial fibrillation',
    'Подозрение на фибрилляцию предсердий',
    'Фибрилляция предсердий болушу мүмкүн',
  ),
};
const _otherPattern = LocalText('A pattern to check', 'Признак, который нужно проверить', 'Текшериле турган белги');

/// Every text of this file, for the language tests.
final realCaseTexts = [
  _crashed, _greenRhythmOnly, _toConfirm, _unreliable, _otherRhythm, _otherPattern, //
  ..._rhythm.values, ..._patterns.values,
];
