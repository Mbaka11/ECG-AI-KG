import 'package:ecg_ai_kg/app.dart';
import 'package:ecg_ai_kg/capture/demo_photo.dart';
import 'package:ecg_ai_kg/capture/page_quad.dart';
import 'package:ecg_ai_kg/l10n/app_localizations.dart';
import 'package:ecg_ai_kg/models/ecg_case.dart';
import 'package:ecg_ai_kg/screens/capture_screens.dart';
import 'package:ecg_ai_kg/server/analysis_api.dart';
import 'package:ecg_ai_kg/state/app_state.dart';
import 'package:ecg_ai_kg/theme/tokens.dart';
import 'package:ecg_ai_kg/widgets/common.dart';
import 'package:ecg_ai_kg/widgets/urgency.dart';
import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'fakes.dart';

const _cases = {
  Urgency.red: 'C-10388',
  Urgency.amber: 'C-10419',
  Urgency.green: 'C-10427',
  Urgency.grey: 'C-10371',
};

AppLocalizations _l(String lang) => lookupAppLocalizations(Locale(lang));

Future<ProviderContainer> _open(WidgetTester tester, String route,
    {String lang = 'ru', Size size = const Size(412, 915), double textScale = 1}) async {
  tester.view
    ..physicalSize = size
    ..devicePixelRatio = 1;
  tester.platformDispatcher.textScaleFactorTestValue = textScale;
  addTearDown(tester.view.reset);
  addTearDown(tester.platformDispatcher.clearAllTestValues);
  final container = ProviderContainer(overrides: [analysisApiProvider.overrideWithValue(FakeApi([FailureKind.unreachable]))]);
  addTearDown(container.dispose);
  container.read(settingsProvider.notifier).setLang(lang);
  await tester.pumpWidget(UncontrolledProviderScope(container: container, child: const EcgApp()));
  await tester.pumpAndSettle();
  // The capture steps open only for a photo or for a demo that was asked for.
  container.read(draftProvider.notifier).startDemo();
  container.read(routerProvider).go(route);
  // Fixed pumps: the processing screen would finish under pumpAndSettle.
  for (var i = 0; i < 4; i++) {
    await tester.pump(const Duration(milliseconds: 100));
  }
  return container;
}

void main() {
  setUp(() => SharedPreferences.setMockInitialValues({}));

  const routes = [
    '/welcome', '/home', '/history', '/settings', '/about', '/new/guide', '/new/camera', '/new/crop',
    '/new/check', '/new/patient', '/new/processing', '/case/C-10388', '/case/C-10419', '/case/C-10427',
    '/case/C-10371', '/case/unknown',
  ];

  // An overflow is an exception in a widget test, so opening the screen is the check.
  for (final lang in ['ru', 'ky', 'en']) {
    for (final scale in [1.3, 2.0]) {
      testWidgets('no overflow at 360x640, font x$scale, $lang', (tester) async {
        for (final r in routes) {
          await _open(tester, r, lang: lang, size: const Size(360, 640), textScale: scale);
          expect(tester.takeException(), isNull, reason: r);
          await tester.pumpWidget(const SizedBox());
        }
      });
    }
  }

  for (final lang in ['ru', 'ky', 'en']) {
    testWidgets('no word is broken in the middle at 360x640, font x1.3 ($lang)', (tester) async {
      for (final r in routes) {
        await _open(tester, r, lang: lang, size: const Size(360, 640), textScale: 1.3);
        for (final p in tester.renderObjectList<RenderParagraph>(find.byType(RichText))) {
          expect(p.getMinIntrinsicWidth(double.infinity), lessThanOrEqualTo(p.size.width + 0.5),
              reason: '$r: ${p.text.toPlainText()}');
        }
        await tester.pumpWidget(const SizedBox());
      }
    });

    testWidgets('the urgency word is never broken, even at font x2 ($lang)', (tester) async {
      for (final MapEntry(key: u, value: id) in _cases.entries) {
        await _open(tester, '/case/$id', lang: lang, size: const Size(360, 640), textScale: 2);
        final p = tester.renderObject<RenderParagraph>(
            find.descendant(of: find.text(urgencyLabel(_l(lang), u)), matching: find.byType(RichText)));
        expect(p.getMinIntrinsicWidth(double.infinity), lessThanOrEqualTo(p.size.width + 0.5));
        await tester.pumpWidget(const SizedBox());
      }
    });
  }

  testWidgets('the shutter is on screen without scrolling at 360x640', (tester) async {
    await _open(tester, '/new/camera', size: const Size(360, 640), textScale: 1.3);
    expect(tester.getRect(find.bySemanticsLabel(_l('ru').takePhoto).last).bottom, lessThanOrEqualTo(640));
  });

  testWidgets('no overflow with the phone held sideways', (tester) async {
    for (final r in routes) {
      await _open(tester, r, size: const Size(740, 360), textScale: 1.3);
      expect(tester.takeException(), isNull, reason: r);
      await tester.pumpWidget(const SizedBox());
    }
  });

  testWidgets('touch targets are at least 48 dp', (tester) async {
    final handle = tester.ensureSemantics();
    for (final r in routes) {
      await _open(tester, r);
      await expectLater(tester, meetsGuideline(androidTapTargetGuideline), reason: r);
      await expectLater(tester, meetsGuideline(labeledTapTargetGuideline), reason: r);
      await tester.pumpWidget(const SizedBox());
    }
    handle.dispose();
  });

  for (final lang in ['ru', 'ky', 'en']) {
    testWidgets('each result shows sign, word, first step and disclaimer without scrolling ($lang)', (tester) async {
      final l = _l(lang);
      for (final MapEntry(key: u, value: id) in _cases.entries) {
        final c = await _open(tester, '/case/$id', lang: lang);
        final ecg = c.read(casesProvider).firstWhere((e) => e.id == id);
        expect(find.byWidgetPredicate((w) => w is UrgencyMark && w.urgency == u), findsOneWidget);
        for (final text in [urgencyLabel(l, u), ecg.steps.first.text.of(lang), l.disclaimerResult]) {
          expect(find.text(text), findsOneWidget, reason: text);
          expect(tester.getRect(find.text(text)).bottom, lessThanOrEqualTo(915), reason: text);
        }
        await tester.pumpWidget(const SizedBox());
      }
    });
  }

  testWidgets('disclaimer stays on screen at 360x640 with large text', (tester) async {
    for (final id in _cases.values) {
      await _open(tester, '/case/$id', size: const Size(360, 640), textScale: 1.3);
      expect(tester.getRect(find.text(_l('ru').disclaimerResult)).bottom, lessThanOrEqualTo(640));
      await tester.pumpWidget(const SizedBox());
    }
  });

  testWidgets('only the grey result has a dashed frame', (tester) async {
    for (final MapEntry(key: u, value: id) in _cases.entries) {
      await _open(tester, '/case/$id');
      final frames = find.byWidgetPredicate((w) => w is CustomPaint && w.foregroundPainter is DashedBorderPainter);
      expect(frames, u == Urgency.grey ? findsOneWidget : findsNothing);
      await tester.pumpWidget(const SizedBox());
    }
  });

  testWidgets('photo quality never uses an urgency colour', (tester) async {
    for (final s in Scenario.values) {
      final c = await _open(tester, '/home');
      c.read(draftProvider.notifier).setScenario(s);
      c.read(routerProvider).go('/new/check');
      await tester.pumpAndSettle();
      final urgent = {for (final u in Urgency.values) Tokens.urgency(u).bg};
      final used = tester
          .widgetList<DecoratedBox>(find.byType(DecoratedBox))
          .map((w) => w.decoration)
          .whereType<BoxDecoration>()
          .map((d) => d.color)
          .nonNulls;
      expect(used.toSet().intersection(urgent), isEmpty);
      await tester.pumpWidget(const SizedBox());
    }
  });

  testWidgets('serious symptoms are shown above the first step on a non-red result', (tester) async {
    final l = _l('ru');
    final c = await _open(tester, '/home');
    c.read(draftProvider.notifier)
      ..setScenario(Scenario.green)
      ..toggleSymptom(Symptom.chestPain);
    final ecg = c.read(casesProvider.notifier).addDemo(c.read(draftProvider));
    c.read(routerProvider).go('/case/${ecg.id}');
    await tester.pumpAndSettle();
    final notice = find.text(l.symptomsOverride(l.symChestPain));
    expect(notice, findsOneWidget);
    expect(tester.getTopLeft(notice).dy, lessThan(tester.getTopLeft(find.text(ecg.steps.first.text.ru)).dy));
  });

  testWidgets('an unknown case never shows another case', (tester) async {
    await _open(tester, '/case/unknown');
    expect(find.text(_l('ru').caseNotFound), findsOneWidget);
    expect(find.byType(UrgencyMark), findsNothing);
  });

  testWidgets('offline sending is queued, not reported as sent', (tester) async {
    final l = _l('ru');
    final c = await _open(tester, '/case/C-10371');
    await tester.tap(find.text(l.sendToExpert));
    await tester.pumpAndSettle();
    expect(find.text(l.forwardConsent), findsOneWidget);
    await tester.tap(find.text(l.send));
    await tester.pumpAndSettle();
    SyncState sync() => c.read(casesProvider).firstWhere((e) => e.id == 'C-10371').sync;
    expect(sync(), SyncState.pending);
    expect(find.text(l.forwardQueued), findsOneWidget);
    c.read(settingsProvider.notifier).toggleOnline();
    expect(sync(), SyncState.synced);
  });

  testWidgets('demo capture flow: guide, camera, crop, check, patient, result', (tester) async {
    final l = _l('ru');
    final c = await _open(tester, '/home');
    await tester.tap(find.text(l.newEcg));
    await tester.pumpAndSettle();
    await tester.tap(find.text(l.openCamera));
    await tester.pumpAndSettle();
    await tester.tap(find.text(l.useDemo));
    await tester.pumpAndSettle();
    expect(find.text(l.cropStub), findsOneWidget, reason: 'a demo must say that it is one');

    // Drag the top left corner, then put it back.
    final before = c.read(draftProvider).quad;
    await tester.drag(find.bySemanticsLabel(l.cornerTl), const Offset(30, 25));
    await tester.pumpAndSettle();
    final moved = c.read(draftProvider).quad!;
    expect(moved, isNot(before));
    await tester.tap(find.text(l.cropReset));
    await tester.pumpAndSettle();
    expect(c.read(draftProvider).quad, isNull);
    final reset = DemoPhoto.gridQuad;
    expect(moved.tl.dx, closeTo(reset.tl.dx + 30 / 412, 0.01));
    expect(moved.br, reset.br);

    // The same without dragging: tap the corner, then the new place.
    await tester.tap(find.bySemanticsLabel(l.cornerTl));
    await tester.pumpAndSettle();
    final photo = tester.getRect(find.byType(RepaintBoundary).at(
        tester.widgetList(find.byType(RepaintBoundary)).toList().indexWhere(
            (w) => (w as RepaintBoundary).child is CustomPaint)));
    await tester.tapAt(photo.topLeft + Offset(photo.width * 0.3, photo.height * 0.4));
    await tester.pumpAndSettle();
    expect(c.read(draftProvider).quad!.tl.dx, closeTo(0.3, 0.01));
    await tester.tap(find.text(l.cropReset));
    await tester.pumpAndSettle();
    expect(c.read(draftProvider).quad, isNull);

    await tester.tap(find.text(l.usePhoto));
    await tester.pumpAndSettle();
    expect(find.byType(QualityCheckScreen), findsOneWidget);
    await tester.tap(find.text(l.usePhoto));
    await tester.pumpAndSettle();
    await tester.tap(find.text(l.showResult));
    await tester.pumpAndSettle(const Duration(seconds: 1));
    expect(find.text(l.urgencyRed), findsOneWidget);
    expect(c.read(casesProvider).first.sync, SyncState.localOnly);
  });

  testWidgets('a folded sheet makes Retake the main button', (tester) async {
    final l = _l('ru');
    final c = await _open(tester, '/home');
    c.read(draftProvider.notifier)
      ..setScenario(Scenario.grey)
      ..toggleSymptom(Symptom.fainting);
    c.read(routerProvider).go('/new/check');
    await tester.pumpAndSettle();
    expect(find.text(l.qualityFold), findsOneWidget);
    await tester.tap(find.widgetWithText(FilledButton, l.retake));
    await tester.pumpAndSettle();
    expect(find.byType(CameraScreen), findsOneWidget);
    expect(c.read(draftProvider).symptoms, {Symptom.fainting}, reason: 'same patient');
  });

  testWidgets('crossed corners cannot be used', (tester) async {
    final c = await _open(tester, '/new/crop');
    final q = PageQuad.inset(0.1);
    c.read(draftProvider.notifier).setQuad(PageQuad(q.br, q.tr, q.tl, q.bl));
    await tester.pumpAndSettle();
    expect(find.text(_l('ru').cropInvalid), findsOneWidget);
    expect(tester.widget<FilledButton>(find.byType(FilledButton)).onPressed, isNull);
  });

  test('perspective transform maps the corners and back', () {
    const from = Size(200, 100);
    const quad = [Offset(12, 30), Offset(180, 10), Offset(210, 140), Offset(5, 120)];
    final m = rectToQuad(from, quad);
    final inv = Matrix4.inverted(m);
    const rect = [Offset.zero, Offset(200, 0), Offset(200, 100), Offset(0, 100)];
    for (var i = 0; i < 4; i++) {
      expect((applyTransform(m, rect[i]) - quad[i]).distance, lessThan(1e-6));
      expect((applyTransform(inv, quad[i]) - rect[i]).distance, lessThan(1e-6));
    }
  });

  test('text colours reach WCAG AA, control borders 3:1', () {
    double ratio(Color a, Color b) {
      final x = a.computeLuminance(), y = b.computeLuminance();
      return x > y ? (x + 0.05) / (y + 0.05) : (y + 0.05) / (x + 0.05);
    }

    for (final (fg, bg) in [
      (Tokens.ink, Tokens.page), (Tokens.ink, Tokens.band), (Tokens.ink, Tokens.paper),
      (Tokens.ink, Tokens.readingSoft), (Tokens.ink, Tokens.cautionSoft),
      (Tokens.inkMuted, Tokens.page), (Tokens.inkMuted, Tokens.band), (Tokens.inkMuted, Tokens.disabled),
      (Tokens.caution, Tokens.page), (Tokens.caution, Tokens.cautionSoft),
      (Tokens.reading, Tokens.page), (Tokens.reading, Tokens.readingSoft),
      (Colors.white, Tokens.ink), (Colors.white, Tokens.night), (Tokens.nightMuted, Tokens.night),
      (Tokens.nightMuted, Tokens.ink), (Tokens.nightMuted, Tokens.nightRaised),
      for (final u in Urgency.values) ...[
        (Tokens.urgency(u).fg, Tokens.urgency(u).bg),
        (Tokens.urgency(u).onSoft, Tokens.page),
      ],
    ]) {
      expect(ratio(fg, bg), greaterThanOrEqualTo(4.5), reason: '$fg on $bg');
    }
    for (final (fg, bg) in [
      (Tokens.control, Tokens.page), (Tokens.control, Tokens.band), (Tokens.reading, Tokens.gridMajor),
      (Tokens.urgency(Urgency.grey).border!, Tokens.urgency(Urgency.grey).bg),
    ]) {
      expect(ratio(fg, bg), greaterThanOrEqualTo(3), reason: '$fg on $bg');
    }
  });

  testWidgets('disclaimer bar is part of every result', (tester) async {
    for (final id in _cases.values) {
      await _open(tester, '/case/$id');
      expect(find.byType(DisclaimerBar), findsOneWidget);
      await tester.pumpWidget(const SizedBox());
    }
  });
}
