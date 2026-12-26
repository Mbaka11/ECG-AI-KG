import 'dart:async';

import 'package:ecg_ai_kg/app.dart';
import 'package:ecg_ai_kg/l10n/app_localizations.dart';
import 'package:ecg_ai_kg/models/ecg_case.dart';
import 'package:ecg_ai_kg/screens/capture_screens.dart';
import 'package:ecg_ai_kg/screens/result_screen.dart';
import 'package:ecg_ai_kg/server/analysis_api.dart';
import 'package:ecg_ai_kg/state/analysis_state.dart';
import 'package:ecg_ai_kg/state/app_state.dart';
import 'package:ecg_ai_kg/theme/tokens.dart';
import 'package:ecg_ai_kg/widgets/analysis_widgets.dart';
import 'package:ecg_ai_kg/widgets/common.dart';
import 'package:ecg_ai_kg/widgets/ecg_trace.dart';
import 'package:ecg_ai_kg/widgets/urgency.dart';
import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'fakes.dart';

AppLocalizations _l(String lang) => lookupAppLocalizations(Locale(lang));

/// The app on the crop screen, just after a photo of the user was chosen.
Future<ProviderContainer> _choose(WidgetTester tester, FakeApi api,
    {String lang = 'en', Size size = const Size(412, 915), double textScale = 1}) async {
  tester.view
    ..physicalSize = size
    ..devicePixelRatio = 1;
  tester.platformDispatcher.textScaleFactorTestValue = textScale;
  addTearDown(tester.view.reset);
  addTearDown(tester.platformDispatcher.clearAllTestValues);
  final c = ProviderContainer(overrides: [analysisApiProvider.overrideWithValue(api)]);
  addTearDown(c.dispose);
  c.read(settingsProvider.notifier).setLang(lang);
  await tester.pumpWidget(UncontrolledProviderScope(container: c, child: const EcgApp()));
  await tester.pumpAndSettle();
  c.read(draftProvider.notifier).setPhoto(jpeg40x30);
  c.read(routerProvider).go('/home');
  c.read(routerProvider).push('/new/crop');
  await settlePhoto(tester);
  return c;
}

Future<void> _tap(WidgetTester tester, String text) async {
  await tester.tap(find.text(text).last);
  await settlePhoto(tester);
}

/// Crop -> check -> patient -> result.
Future<void> _toResult(WidgetTester tester, AppLocalizations l) async {
  await _tap(tester, l.usePhoto);
  await _tap(tester, l.usePhoto);
  await _tap(tester, l.showResult);
}

void _expectNoResult(WidgetTester tester, ProviderContainer c) {
  expect(find.byType(UrgencyMark), findsNothing);
  expect(c.read(casesProvider).where((e) => !e.isDemo), isEmpty);
  final urgent = {for (final u in Urgency.values) Tokens.urgency(u).bg};
  for (final w in tester.widgetList<ColoredBox>(find.byType(ColoredBox))) {
    expect(urgent, isNot(contains(w.color)));
  }
}

void main() {
  setUp(() => SharedPreferences.setMockInitialValues({}));
  final l = _l('en');

  testWidgets('a photo gives the result of the server, not a demo', (tester) async {
    final api = FakeApi([answerJson(urgency: 'yellow', hr: 88.4, rhythm: {'irregular_af': 'yellow'})]);
    final c = await _choose(tester, api);
    expect(api.sent, [null], reason: 'the server looks for the corners first');
    expect(find.text(l.cornersFound), findsOneWidget);
    expect(c.read(analysisProvider).found!.tl.dx, closeTo(4 / 40, 1e-9));
    await _toResult(tester, l);
    expect(find.byType(ResultScreen), findsOneWidget);
    expect(api.sent, hasLength(1), reason: 'the corners were not moved');
    expect(find.text(l.urgencyAmber), findsOneWidget);
    expect(find.textContaining('88', findRichText: true), findsWidgets);
    expect(find.byType(DemoBanner), findsNothing);
    final strip = tester.widget<TraceViewer>(find.byType(TraceViewer, skipOffstage: false)).strip;
    expect((strip.isDemo, strip.fs, strip.samples.length), (false, 500, 5000));
    expect(find.textContaining('81'), findsNothing, reason: 'no probability');
  });

  testWidgets('a moved corner is sent in pixels of the upright photo; Reset uses the first answer', (tester) async {
    final api = FakeApi([answerJson(), answerJson(id: '22222222-0000')]);
    final c = await _choose(tester, api);
    // The same photo lying on its side: 30 wide, 40 high once upright.
    c.read(draftProvider.notifier).setPhoto(withOrientation(6));
    api.sent.clear();
    await settlePhoto(tester);
    final found = c.read(analysisProvider).found!;
    expect(found.tr.dx, closeTo(36 / 30, 1e-9));
    c.read(draftProvider.notifier).setQuad(found.withCorner(0, const Offset(.2, .25)).withCorner(1, const Offset(.9, .1)));
    await settlePhoto(tester);
    await _tap(tester, l.usePhoto);
    expect(api.sent, hasLength(2));
    final sent = api.sent.last!;
    expect([sent[0].$1, sent[0].$2], [closeTo(6, 1e-9), closeTo(10, 1e-9)]);
    expect(c.read(analysisProvider).answer!.id, startsWith('2222'));

    await tester.tap(find.byTooltip('Back').last);
    await settlePhoto(tester);
    await tester.ensureVisible(find.text(l.cropReset));
    await _tap(tester, l.cropReset);
    await _tap(tester, l.usePhoto);
    expect(api.sent, hasLength(2), reason: 'the first answer is still there');
    expect(c.read(analysisProvider).answer!.id, startsWith('1f0c'));
  });

  for (final kind in FailureKind.values) {
    testWidgets('failure ${kind.name}: said in words, no colour, no demo, nothing lost', (tester) async {
      final api = FakeApi([kind, answerJson()]);
      final c = await _choose(tester, api);
      c.read(draftProvider.notifier)
        ..toggleSymptom(Symptom.fainting)
        ..setAge(72);
      expect(find.textContaining(failureText(l, kind)), findsOneWidget);
      expect(tester.widget<FilledButton>(find.widgetWithText(FilledButton, l.usePhoto)).onPressed, isNull);
      _expectNoResult(tester, c);

      // The later screens say the same, however they were reached.
      for (final r in ['/new/check', '/new/processing']) {
        c.read(routerProvider).go(r);
        await settlePhoto(tester);
        expect(find.textContaining(failureText(l, kind)), findsOneWidget, reason: r);
        expect(find.byType(DemoBanner), findsNothing);
        _expectNoResult(tester, c);
      }
      final again = find.widgetWithText(FilledButton, l.tryAgain);
      expect(again, canRetry(kind) ? findsOneWidget : findsNothing);
      if (canRetry(kind)) {
        await _tap(tester, l.tryAgain);
        final made = c.read(casesProvider).first;
        expect((made.isDemo, made.urgency, made.age), (false, Urgency.green, 72));
        expect(made.symptoms, {Symptom.fainting});
        expect(find.text(l.symptomsOverride(l.symFainting)), findsOneWidget, reason: 'above a green result');
      }
    });
  }

  testWidgets('a file that is no photo is not sent', (tester) async {
    final api = FakeApi([answerJson()]);
    final c = await _choose(tester, api);
    api.sent.clear();
    c.read(draftProvider.notifier).setPhoto(jpeg40x30.sublist(5));
    await settlePhoto(tester);
    expect(api.sent, isEmpty);
    expect(c.read(analysisProvider).failure, FailureKind.badPhoto);
  });

  testWidgets('while the server works there is no result; a late answer to an old photo is dropped', (tester) async {
    final first = Completer<Map<String, dynamic>>(), second = Completer<Map<String, dynamic>>();
    final api = FakeApi([first, second]);
    final c = await _choose(tester, api);
    expect(find.text(l.readingPhoto), findsOneWidget);
    expect(tester.widget<FilledButton>(find.widgetWithText(FilledButton, l.usePhoto)).onPressed, isNull);
    _expectNoResult(tester, c);

    c.read(draftProvider.notifier).setPhoto(withOrientation(1));
    await settlePhoto(tester);
    expect(api.cancelled, 1);
    first.complete(answerJson(id: 'old-photo'));
    await settlePhoto(tester);
    expect(c.read(analysisProvider).answer, isNull);
    second.complete(answerJson(id: 'new-photo'));
    await settlePhoto(tester);
    expect(c.read(analysisProvider).answer!.id, 'new-photo');
  });

  testWidgets('a crash on the server offers to try again, not to retake', (tester) async {
    final crash = answerJson(urgency: 'grey', verdict: 'retake', reasons: ['leads_missing'], failed: ['digitise'],
        patternsStatus: 'unavailable', patterns: {}, hr: null, missing: ['II', 'V1']);
    final api = FakeApi([crash, crash, answerJson()]);
    final c = await _choose(tester, api);
    await _tap(tester, l.usePhoto);
    expect(find.text(l.failStep), findsOneWidget);
    expect(find.text(l.whyLeadsMissing), findsNothing);
    await _tap(tester, l.usePhoto);
    await _tap(tester, l.showResult);
    expect(find.text(l.urgencyGrey), findsOneWidget);
    expect(find.text(l.failStep), findsOneWidget);
    expect(find.widgetWithText(FilledButton, l.retake), findsNothing);
    await _tap(tester, l.tryAgain);
    expect(api.sent, hasLength(2));
    await _tap(tester, l.tryAgain);
    expect(find.text(l.qualityGood), findsOneWidget);
    expect(c.read(draftProvider).photo, isNotNull);
  });

  for (final (level, urgency) in [('yellow', Urgency.amber), ('red', Urgency.red)]) {
    testWidgets('a poor photo with a $level finding shows both', (tester) async {
      final rule = level == 'red' ? 'very_slow_avb' : 'tachycardia';
      final api = FakeApi([
        answerJson(urgency: level, verdict: 'retake', reasons: ['blurry', 'leads_missing'], missing: ['V2'],
            rhythm: {rule: level}, patternsStatus: 'not_enough_leads', patterns: {}),
      ]);
      await _choose(tester, api);
      await _tap(tester, l.usePhoto);
      expect(find.text(l.whyBlurry), findsOneWidget);
      expect(find.text(l.alarmInPoorPhoto), findsOneWidget);
      expect(find.widgetWithText(FilledButton, l.usePhoto), findsOneWidget, reason: 'see it before a new photo');
      await _tap(tester, l.usePhoto);
      await _tap(tester, l.showResult);
      expect(find.byWidgetPredicate((w) => w is UrgencyMark && w.urgency == urgency), findsOneWidget);
      for (final t in [l.retakeToo, l.whyBlurry, l.whyLeadsMissing, l.noticeRhythmOnly]) {
        expect(find.text(t, skipOffstage: false), findsOneWidget, reason: t);
      }
      expect(find.textContaining('V2', skipOffstage: false), findsOneWidget);
      expect(find.widgetWithText(OutlinedButton, l.retake), findsOneWidget);
    });
  }

  testWidgets('patterns that were not checked are said on a green result', (tester) async {
    await _choose(tester, FakeApi([answerJson(patternsStatus: 'unavailable', patterns: {})]));
    await _toResult(tester, l);
    expect(find.text(l.urgencyGreen), findsOneWidget);
    expect(find.textContaining('Only the rhythm was checked'), findsNWidgets(2));
  });

  testWidgets('no page: the user places the corners, and only then are they sent', (tester) async {
    final none = answerJson(urgency: 'grey', verdict: 'reject', reasons: ['no_page'], corners: null, hr: null,
        missing: ['II'], patternsStatus: 'unavailable', patterns: {});
    final api = FakeApi([none, answerJson()]);
    final c = await _choose(tester, api);
    expect(find.text(l.cornersNotFound), findsOneWidget);
    await tester.drag(find.bySemanticsLabel(l.cornerTl), const Offset(20, 20));
    await settlePhoto(tester);
    await _tap(tester, l.usePhoto);
    expect(api.sent.last, isNotNull);
    expect(find.text(l.qualityGood), findsOneWidget);
    expect(c.read(analysisProvider).quad, c.read(draftProvider).quad);
  });

  testWidgets('a real result is never reported as sent to an expert', (tester) async {
    final c = await _choose(tester, FakeApi([answerJson(urgency: 'yellow', patterns: {'CD': true})]));
    await _toResult(tester, l);
    await _tap(tester, l.sendToExpert);
    expect(find.text(l.sendNotBuilt), findsOneWidget);
    expect(find.text(l.send), findsNothing);
    expect(c.read(casesProvider).first.sync, SyncState.localOnly);
  });

  testWidgets('test mode of the server is visible', (tester) async {
    await _choose(tester, FakeApi([answerJson(digitiser: 'REPLAY of saved outputs')])..server = ServerState.testMode);
    await _tap(tester, l.usePhoto);
    expect(find.text(l.testModeNote), findsOneWidget);
    await _tap(tester, l.usePhoto);
    await _tap(tester, l.showResult);
    expect(find.text(l.testModeNote), findsOneWidget);
  });

  testWidgets('capture steps without a photo go back to the camera, not to a demo', (tester) async {
    final c = await _choose(tester, FakeApi([answerJson()]));
    c.read(draftProvider.notifier).retake();
    for (final r in ['/new/crop', '/new/check', '/new/patient', '/new/processing']) {
      c.read(routerProvider).go(r);
      await settlePhoto(tester);
      expect(find.byType(CameraScreen), findsOneWidget, reason: r);
    }
    expect(() => c.read(casesProvider.notifier).addDemo(c.read(draftProvider)), throwsStateError);
  });

  testWidgets('demo cases are marked in the list and on their own screens', (tester) async {
    final c = await _choose(tester, FakeApi([answerJson()]));
    await _toResult(tester, l);
    c.read(routerProvider).go('/history');
    await settlePhoto(tester);
    expect(find.textContaining('DEMO ·'), findsNWidgets(4), reason: 'the four seeds, not the new case');
    c.read(routerProvider).go('/case/C-10427');
    await settlePhoto(tester);
    expect(find.text(l.demoBanner), findsOneWidget);
  });

  testWidgets('settings refuse an address outside this computer', (tester) async {
    final c = await _choose(tester, FakeApi([answerJson()]));
    c.read(routerProvider).go('/settings');
    await settlePhoto(tester);
    final before = c.read(serverAddressProvider);
    await tester.enterText(find.byType(TextField), 'http://example.com');
    await _tap(tester, l.serverCheck);
    expect(find.text(l.serverNotAllowed), findsOneWidget);
    expect(c.read(serverAddressProvider), before);
    await tester.enterText(find.byType(TextField), 'http://localhost:8011');
    await _tap(tester, l.serverCheck);
    expect('${c.read(serverAddressProvider)}', 'http://localhost:8011');
  });

  final states = <String, Object>{
    'waiting': Completer<Map<String, dynamic>>(),
    'failure': FailureKind.modelFailed,
    'green': answerJson(patternsStatus: 'unavailable', patterns: {}, digitiser: 'REPLAY of saved outputs'),
    'yellow': answerJson(urgency: 'yellow', verdict: 'retake', reasons: ['signal_implausible', 'unsupported_layout'],
        patterns: {'MI': true, 'STTC': true, 'CD': true, 'HYP': true, 'AFIB': true}),
    'red': answerJson(urgency: 'red', verdict: 'retake', reasons: ['leads_missing'], missing: ['aVR', 'aVL', 'aVF', 'V1', 'V2'],
        rhythm: {'fast_wide_vt': 'red'}, patternsStatus: 'not_enough_leads', patterns: {}),
    'grey': answerJson(urgency: 'grey', verdict: 'reject', corners: null, hr: null, missing: ['II'],
        reasons: ['no_page', 'cut_off', 'too_small', 'blurry', 'too_dark', 'glare', 'uneven_light', 'folded', 'upside_down']),
    'crash': answerJson(urgency: 'grey', verdict: 'retake', failed: ['digitise']),
  };
  for (final lang in ['ru', 'ky', 'en']) {
    for (final scale in [1.3, 2.0]) {
      testWidgets('real screens: no overflow at 360x640, font x$scale, no word broken at x1.3 ($lang)', (tester) async {
        for (final MapEntry(key: name, value: reply) in states.entries) {
          final c = await _choose(tester, FakeApi([reply]), lang: lang, size: const Size(360, 640), textScale: scale);
          for (final r in ['/new/crop', '/new/check', '/new/patient', '/new/processing', '/settings', '/home']) {
            c.read(routerProvider).go(r);
            await settlePhoto(tester);
            expect(tester.takeException(), isNull, reason: '$name $r');
            if (scale == 1.3) {
              for (final p in tester.renderObjectList<RenderParagraph>(find.byType(RichText))) {
                // An address in a text field scrolls; every other word must fit.
                expect(p.getMinIntrinsicWidth(double.infinity), lessThanOrEqualTo(p.size.width + 0.5),
                    reason: '$name $r: ${p.text.toPlainText()}');
              }
            }
            if (find.byType(ResultScreen).evaluate().isNotEmpty) {
              expect(find.byType(DisclaimerBar), findsOneWidget);
            }
          }
          await tester.pumpWidget(const SizedBox());
        }
      });
    }
  }
}
