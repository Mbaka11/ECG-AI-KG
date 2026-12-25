import 'dart:typed_data';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../capture/page_quad.dart';
import '../data/demo_cases.dart';
import '../models/ecg_case.dart';
import 'case_store.dart';

class Settings {
  const Settings({
    this.lang = 'ru',
    this.acknowledged = false,
    this.facility = 'FAP Kara-Suu (demo)',
    this.userName = 'Feldsher (demo)',
    this.online = false,
    this.guideSeen = false,
  });
  final String lang;
  final bool acknowledged;
  final String facility;
  final String userName;

  /// Demo toggle to show the offline state in the UI.
  final bool online;

  /// The photo guide opens by itself only before the first photo of a session.
  final bool guideSeen;

  Settings copyWith({String? lang, bool? acknowledged, bool? online, bool? guideSeen}) => Settings(
        lang: lang ?? this.lang,
        acknowledged: acknowledged ?? this.acknowledged,
        facility: facility,
        userName: userName,
        online: online ?? this.online,
        guideSeen: guideSeen ?? this.guideSeen,
      );
}

class SettingsNotifier extends Notifier<Settings> {
  @override
  Settings build() {
    // Demo links can preselect a language: ?lang=en|ru|ky
    final q = Uri.base.queryParameters['lang'];
    return Settings(lang: const {'en', 'ru', 'ky'}.contains(q) ? q! : 'ru');
  }

  void setLang(String lang) => state = state.copyWith(lang: lang);
  void acknowledge() => state = state.copyWith(acknowledged: true);
  void markGuideSeen() => state = state.copyWith(guideSeen: true);

  /// Demo toggle. Going online sends the queued cases, as the offline text promises.
  void toggleOnline() {
    state = state.copyWith(online: !state.online);
    if (state.online) ref.read(casesProvider.notifier).sendQueued();
  }
}

final settingsProvider = NotifierProvider<SettingsNotifier, Settings>(SettingsNotifier.new);

/// The case being captured.
class Draft {
  const Draft({
    this.scenario = Scenario.red,
    this.age,
    this.sex,
    this.symptoms = const {},
    this.photo,
    this.quad,
  });
  final Scenario scenario;
  final int? age;
  final String? sex;
  final Set<Symptom> symptoms;

  /// Photo picked from the camera or gallery. Kept in memory only; the
  /// prototype does not analyse it (results come from [scenario]).
  final Uint8List? photo;

  /// Corners of the ECG grid as confirmed by the user on the crop screen.
  final PageQuad? quad;
}

class DraftNotifier extends Notifier<Draft> {
  @override
  Draft build() => const Draft();

  void _set({
    Scenario? scenario,
    int? Function()? age,
    String? Function()? sex,
    Set<Symptom>? symptoms,
    Uint8List? Function()? photo,
    PageQuad? Function()? quad,
  }) =>
      state = Draft(
        scenario: scenario ?? state.scenario,
        age: age == null ? state.age : age(),
        sex: sex == null ? state.sex : sex(),
        symptoms: symptoms ?? state.symptoms,
        photo: photo == null ? state.photo : photo(),
        quad: quad == null ? state.quad : quad(),
      );

  /// A new patient: nothing is carried over (only the chosen demo sample).
  void reset() => state = Draft(scenario: state.scenario);

  /// Same patient, new photo: keep age, sex and symptoms.
  void retake() => _set(photo: () => null, quad: () => null);

  void setScenario(Scenario s) =>
      // With a photo of the user the crop stays; with a demo photo it belongs to the old picture.
      _set(scenario: s, quad: state.photo == null ? () => null : null);
  void setPhoto(Uint8List? p) => _set(photo: () => p, quad: () => null);
  void setQuad(PageQuad q) => _set(quad: () => q);
  void setAge(int? a) => _set(age: () => a);
  void setSex(String? s) => _set(sex: () => s);
  void toggleSymptom(Symptom s) {
    final next = {...state.symptoms};
    next.contains(s) ? next.remove(s) : next.add(s);
    _set(symptoms: next);
  }
}

final draftProvider = NotifierProvider<DraftNotifier, Draft>(DraftNotifier.new);

class CasesNotifier extends Notifier<List<EcgCase>> {
  final _store = CaseStore();

  @override
  List<EcgCase> build() {
    _restore();
    return seedHistory();
  }

  Future<void> _restore() async {
    final saved = await _store.load();
    if (saved != null && saved.isNotEmpty) state = saved;
  }

  void _set(List<EcgCase> next) {
    state = next.take(CaseStore.maxCases).toList();
    _store.save(state);
  }

  EcgCase addFromDraft(Draft d) {
    final c = demoCase(d.scenario).copyWith(
          age: d.age,
          sex: d.sex,
          symptoms: d.symptoms,
          // Nothing leaves the phone until the user sends it.
          sync: SyncState.localOnly,
        );
    _set([c, ...state]);
    return c;
  }

  /// Sent now, or queued until the phone is online.
  void forward(String id, {required bool online}) => _setSync(
      (c) => c.id == id, online ? SyncState.synced : SyncState.pending);

  void sendQueued() => _setSync((c) => c.sync == SyncState.pending, SyncState.synced);

  void _setSync(bool Function(EcgCase) test, SyncState to) =>
      _set([for (final c in state) test(c) ? c.copyWith(sync: to) : c]);
}

final casesProvider = NotifierProvider<CasesNotifier, List<EcgCase>>(CasesNotifier.new);
