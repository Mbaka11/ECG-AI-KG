import 'package:ecg_ai_kg/app.dart';
import 'package:ecg_ai_kg/l10n/app_localizations.dart';
import 'package:ecg_ai_kg/server/analysis_api.dart';
import 'package:ecg_ai_kg/server/test_access.dart';
import 'package:ecg_ai_kg/state/app_state.dart';
import 'package:ecg_ai_kg/theme/tokens.dart';
import 'package:ecg_ai_kg/widgets/analysis_widgets.dart';
import 'package:ecg_ai_kg/widgets/urgency.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'fakes.dart';

const _laptop = Size(1440, 900), _tablet = Size(820, 1180), _phone = Size(390, 844);

const _routes = [
  '/welcome', '/home', '/history', '/settings', '/about', '/new/guide', '/new/camera', '/new/crop', '/new/check',
  '/new/patient', '/new/processing', '/case/C-10388', '/case/C-10419', '/case/C-10427', '/case/C-10371', '/case/unknown',
];

/// The same screens opened as a website, on a tablet or on a computer.
void main() {
  setUp(() => SharedPreferences.setMockInitialValues({}));

  Future<ProviderContainer> open(WidgetTester tester, Size size, {String lang = 'ru', double textScale = 1}) async {
    tester.view
      ..physicalSize = size
      ..devicePixelRatio = 1;
    tester.platformDispatcher.textScaleFactorTestValue = textScale;
    addTearDown(tester.view.reset);
    addTearDown(tester.platformDispatcher.clearAllTestValues);
    final c = ProviderContainer(overrides: [
      analysisApiProvider.overrideWithValue(FakeApi([FailureKind.unreachable])),
      testAccessProvider.overrideWithValue(Uri.parse('https://pc.example.ts.net')),
    ]);
    addTearDown(c.dispose);
    c.read(settingsProvider.notifier).setLang(lang);
    await tester.pumpWidget(UncontrolledProviderScope(container: c, child: const EcgApp()));
    await tester.pumpAndSettle();
    c.read(draftProvider.notifier).startDemo();
    return c;
  }

  Future<void> go(WidgetTester tester, ProviderContainer c, String route) async {
    c.read(routerProvider).go(route);
    for (var i = 0; i < 4; i++) {
      await tester.pump(const Duration(milliseconds: 100));
    }
  }

  const windows = TargetPlatformVariant({TargetPlatform.windows});
  const devices = TargetPlatformVariant({TargetPlatform.windows, TargetPlatform.iOS});

  for (final lang in ['ru', 'ky', 'en']) {
    testWidgets('wide windows: no overflow, no button wider than the column ($lang)', (tester) async {
      final computer = debugDefaultTargetPlatformOverride == TargetPlatform.windows;
      for (final (size, scale) in [(_laptop, 1.0), if (computer) (const Size(1093, 500), 1.0), (_tablet, 1.3), (const Size(673, 640), 2.0)]) {
        final c = await open(tester, size, lang: lang, textScale: scale);
        for (final r in _routes) {
          await go(tester, c, r);
          expect(tester.takeException(), isNull, reason: '$r $size x$scale');
          if (scale == 2.0) continue; // very large text: stacked buttons take the whole column
          for (final b in find.bySubtype<ButtonStyleButton>().evaluate()) {
            expect(b.size!.width, lessThanOrEqualTo(Tokens.maxButton), reason: '$r $size: ${b.widget}');
          }
        }
        await tester.pumpWidget(const SizedBox());
      }
    }, variant: devices);
  }

  testWidgets('the urgency and the first step are on the first screen of a computer', (tester) async {
    final c = await open(tester, _laptop);
    for (final id in ['C-10388', 'C-10419', 'C-10427', 'C-10371']) {
      await go(tester, c, '/case/$id');
      expect(tester.getRect(find.byType(DemoBanner)).height, lessThan(60), reason: 'one line, not a block');
      expect(find.byType(UrgencyMark).hitTestable(), findsOneWidget);
      final l = lookupAppLocalizations(const Locale('ru'));
      expect(tester.getRect(find.text(l.whatToDo)).bottom, lessThan(450), reason: id);
    }
  }, variant: windows);

  testWidgets('a computer asks for a file, a tablet and a phone keep the camera', (tester) async {
    final l = lookupAppLocalizations(const Locale('ru'));
    final computer = debugDefaultTargetPlatformOverride == TargetPlatform.windows;
    for (final size in [_laptop, _tablet, _phone]) {
      final files = computer && size != _phone;
      final c = await open(tester, size);
      await go(tester, c, '/new/camera');
      expect(find.widgetWithText(FilledButton, l.chooseFile).hitTestable(), files ? findsOneWidget : findsNothing);
      expect(find.bySemanticsLabel(l.takePhoto), files ? findsNothing : findsWidgets);
      expect(find.text(l.testPagesOnly).hitTestable(), findsOneWidget);
      await go(tester, c, '/home');
      expect(find.text(files ? l.chooseFile : l.fromGallery), findsOneWidget);
      expect(find.text(files ? l.newEcgSubFile : l.newEcgSub), findsOneWidget);
      final menu = tester.getRect(find.byType(NavigationBar));
      expect(size == _phone ? menu.bottom == size.height && menu.width == size.width : menu.top == 0 && menu.width == Tokens.maxContent,
          isTrue, reason: '$size $menu');
      await tester.pumpWidget(const SizedBox());
    }
  }, variant: devices);

  testWidgets('a corner moves with the arrow keys', (tester) async {
    final l = lookupAppLocalizations(const Locale('ru'));
    final c = await open(tester, _laptop);
    await go(tester, c, '/new/crop');
    await settlePhoto(tester);
    final corner = find.bySemanticsLabel(l.cornerTl);
    final before = tester.getCenter(corner);
    Focus.of(tester.element(find.descendant(of: corner, matching: find.byType(RawGestureDetector)))).requestFocus();
    await tester.pump();
    await tester.sendKeyEvent(LogicalKeyboardKey.arrowRight);
    await tester.pump();
    await tester.sendKeyEvent(LogicalKeyboardKey.arrowDown);
    await tester.pump();
    expect(tester.getCenter(corner) - before, offsetMoreOrLessEquals(const Offset(2, 2), epsilon: 0.1));
    expect(c.read(draftProvider).quad, isNotNull);
  }, variant: windows);
}
