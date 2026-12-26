import '../models/ecg_case.dart';

enum PhotoVerdict { good, retake, reject }

enum PatternsStatus { ok, unavailable, notEnoughLeads }

const leadNames = ['I', 'II', 'III', 'aVR', 'aVL', 'aVF', 'V1', 'V2', 'V3', 'V4', 'V5', 'V6'];

/// The server's answer, as in docs/contracts/analysis-v1.md. [fromJson] is strict: anything
/// missing, unknown or contradictory is a [FormatException], so a broken answer can never
/// become a result on the screen.
class AnalysisAnswer {
  const AnalysisAnswer._({
    required this.id,
    required this.urgency,
    required this.verdict,
    required this.reasons,
    required this.heartRate,
    required this.rhythm,
    required this.patterns,
    required this.patternsStatus,
    required this.fs,
    required this.leads,
    required this.corners,
    required this.failedSteps,
    required this.versions,
  });

  final String id;
  final Urgency urgency;
  final PhotoVerdict verdict;

  /// Codes of the contract, most important first.
  final List<String> reasons;
  final double? heartRate;

  /// Rhythm rules that fired, with their level.
  final List<(String rule, Urgency level)> rhythm;

  /// Codes of the patterns above their threshold. The probability is checked and then dropped:
  /// it is not a chance of disease and must not reach a screen.
  final List<String> patterns;
  final PatternsStatus patternsStatus;
  final int fs;

  /// mV. Only the leads that were read.
  final Map<String, List<double>> leads;

  /// Pixels of the upright photo, or null when no page was found.
  final List<(double x, double y)>? corners;

  /// Steps that crashed on the server. Not empty: the photo may be fine.
  final List<String> failedSteps;
  final Map<String, String> versions;

  bool get isReplay => versions['digitiser']!.startsWith('REPLAY');
  List<String> get missingLeads => [for (final n in leadNames) if (!leads.containsKey(n)) n];
  bool get isAlarm => urgency == Urgency.red || urgency == Urgency.amber;

  /// What to tell the user about the photo. After a crash some reasons are only its consequence.
  List<String> get photoReasons => [
        for (final r in reasons)
          if (!(r == 'leads_missing' && failedSteps.contains('digitise')) &&
              !(r == 'no_page' && failedSteps.contains('page')))
            r,
      ];

  /// [stored] reads what [toStore] wrote: only lead II has samples.
  factory AnalysisAnswer.fromJson(Object? json, {bool stored = false}) {
    try {
      final a = AnalysisAnswer._parse(json as Map<String, dynamic>, stored);
      a._checkConsistent();
      return a;
    } on FormatException {
      rethrow;
    } catch (e) {
      throw FormatException('unexpected answer (${e.runtimeType})');
    }
  }

  factory AnalysisAnswer._parse(Map<String, dynamic> m, bool stored) {
    if (m['api_version'] != '1' || m['status'] != 'done') throw const FormatException('version or status');
    final quality = m['quality'] as Map<String, dynamic>;
    final rhythm = m['rhythm'] as Map<String, dynamic>;
    final signals = m['signals'] as Map<String, dynamic>;
    final hr = rhythm['heart_rate_bpm'] == null ? null : _number(rhythm['heart_rate_bpm']);
    if (hr != null && (hr <= 0 || hr > 400)) throw const FormatException('heart rate');
    // Absent is not the same as null: null means "not measured" and must be said by the server.
    if (!rhythm.containsKey('heart_rate_bpm') || !m.containsKey('crop')) throw const FormatException('field missing');
    final fs = signals['fs'] as int;
    if (fs < 50 || fs > 2000) throw const FormatException('fs');

    final positive = <String>[];
    for (final p in (m['patterns'] as List).cast<Map<String, dynamic>>()) {
      final value = _number(p['probability']);
      if (value < 0 || value > 1) throw const FormatException('probability');
      if (p['above_threshold'] as bool) positive.add(p['code'] as String);
    }

    final leads = <String, List<double>>{};
    for (final MapEntry(:key, :value) in (signals['leads'] as Map<String, dynamic>).entries) {
      if (!leadNames.contains(key)) throw const FormatException('lead name');
      leads[key] = [for (final v in value as List) _number(v)];
      if (leads[key]!.length < 2 && !(stored && key != 'II')) throw const FormatException('empty lead');
    }

    List<(double, double)>? corners;
    if (m['crop'] != null) {
      corners = [
        for (final p in ((m['crop'] as Map)['corners'] as List).cast<List>()) (_number(p[0]), _number(p[1])),
      ];
      if (corners.length != 4) throw const FormatException('corners');
    }

    return AnalysisAnswer._(
      id: m['id'] as String,
      urgency: _level(m['urgency']),
      verdict: PhotoVerdict.values.byName(quality['verdict'] as String),
      reasons: List<String>.of((quality['reasons'] as List).cast<String>()),
      heartRate: hr,
      rhythm: [
        for (final f in (rhythm['findings'] as List).cast<Map<String, dynamic>>())
          (f['rule'] as String, _level(f['urgency'])),
      ],
      patterns: positive,
      patternsStatus: switch (m['patterns_status']) {
        'ok' => PatternsStatus.ok,
        'unavailable' => PatternsStatus.unavailable,
        'not_enough_leads' => PatternsStatus.notEnoughLeads,
        _ => throw const FormatException('patterns_status'),
      },
      fs: fs,
      leads: leads,
      corners: corners,
      failedSteps: List<String>.of((m['failed_steps'] as List).cast<String>()),
      versions: {
        for (final k in const ['digitiser', 'rules', 'classifier']) k: (m['model_versions'] as Map)[k] as String,
      },
    );
  }

  static double _number(Object? v) {
    final d = (v as num).toDouble();
    if (!d.isFinite) throw const FormatException('not a number');
    return d;
  }

  static Urgency _level(Object? v) => switch (v) {
        'red' => Urgency.red,
        'yellow' => Urgency.amber,
        'green' => Urgency.green,
        'grey' => Urgency.grey,
        _ => throw const FormatException('urgency'),
      };

  /// The safety rules of the contract (section 3), checked again on this side: the server
  /// decides the level, but the app does not show one that its own details contradict.
  void _checkConsistent() {
    final levels = [for (final (_, u) in rhythm) u, if (patterns.isNotEmpty) Urgency.amber];
    if (urgency == Urgency.green) {
      final earned = verdict == PhotoVerdict.good &&
          failedSteps.isEmpty &&
          missingLeads.isEmpty &&
          patternsStatus != PatternsStatus.notEnoughLeads &&
          levels.every((u) => u == Urgency.green);
      if (!earned) throw const FormatException('green was not earned');
    }
    if (urgency == Urgency.amber && levels.contains(Urgency.red)) {
      throw const FormatException('level below a finding');
    }
    if (urgency != Urgency.grey && verdict == PhotoVerdict.reject) {
      throw const FormatException('rejected photo with a level');
    }
  }

  /// For the case list on the phone: everything but the samples of the other leads.
  Map<String, dynamic> toStore() => {
        'id': id,
        'api_version': '1',
        'status': 'done',
        'urgency': _word(urgency),
        'quality': {'verdict': verdict.name, 'reasons': reasons},
        'rhythm': {
          'heart_rate_bpm': heartRate,
          'findings': [for (final (r, u) in rhythm) {'rule': r, 'urgency': _word(u)}],
        },
        // Which patterns were positive is kept; their score is not.
        'patterns': [for (final p in patterns) {'code': p, 'probability': 1, 'above_threshold': true}],
        'patterns_status': switch (patternsStatus) {
          PatternsStatus.ok => 'ok',
          PatternsStatus.unavailable => 'unavailable',
          PatternsStatus.notEnoughLeads => 'not_enough_leads',
        },
        'signals': {
          'fs': fs,
          'leads': {
            for (final MapEntry(:key, :value) in leads.entries)
              key: key == 'II' ? [for (final v in value) (v * 100).round() / 100] : const <double>[],
          },
        },
        'crop': null,
        'failed_steps': failedSteps,
        'model_versions': versions,
      };

  static String _word(Urgency u) => u == Urgency.amber ? 'yellow' : u.name;
}
