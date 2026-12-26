import 'dart:convert';

import 'package:ecg_ai_kg/app.dart';
import 'package:ecg_ai_kg/l10n/app_localizations.dart';
import 'package:ecg_ai_kg/server/analysis_answer.dart';
import 'package:ecg_ai_kg/server/analysis_api.dart';
import 'package:ecg_ai_kg/server/test_access.dart';
import 'package:ecg_ai_kg/state/app_state.dart';
import 'package:ecg_ai_kg/widgets/analysis_widgets.dart';
import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'fakes.dart';

final _public = Uri.parse('https://pc.example.ts.net');

void main() {
  setUp(() => SharedPreferences.setMockInitialValues({'server.v1': 'http://localhost:9999'}));

  group('address of the build', () {
    Uri? at(String page, {String define = 'same-origin', bool web = true}) =>
        testAddress(define, page: Uri.parse(page), web: web);

    test('usual build: none', () {
      expect(at('https://pc.example.ts.net/', define: ''), isNull);
      final c = ProviderContainer();
      addTearDown(c.dispose);
      expect(c.read(testAccessProvider), isNull);
      expect(appTitle, 'ECG-AI KG');
    });

    test('same origin: https, or http on this computer', () {
      expect('${at('https://pc.example.ts.net/?lang=ru#/home')}', 'https://pc.example.ts.net');
      expect('${at('http://127.0.0.1:8011/')}', 'http://127.0.0.1:8011');
      for (final page in ['http://pc.example.ts.net/', 'http://192.168.1.4:8000/', 'file:///C:/x/index.html', 'http://localhost.example.com/']) {
        expect(() => at(page), throwsStateError, reason: page);
      }
      expect(() => at('https://pc.example.ts.net/', web: false), throwsStateError);
    });

    test('one https address', () {
      expect('${at('file:///', define: 'https://pc.example.ts.net/', web: false)}', 'https://pc.example.ts.net');
      for (final bad in [
        'http://pc.example.ts.net', 'pc.example.ts.net', 'https://', 'https://pc', 'https://*.ts.net', 'https://user@pc.example.ts.net',
        'https://pc.example.ts.net/v1', 'https://pc.example.ts.net?x=1', 'https://pc.example.ts.net#x', 'ftp://pc.example.ts.net', 'true',
      ]) {
        expect(() => at('file:///', define: bad, web: false), throwsStateError, reason: bad);
      }
    });

    test('nobody can replace it, not even an address saved earlier', () async {
      final c = ProviderContainer(overrides: [testAccessProvider.overrideWithValue(_public)]);
      addTearDown(c.dispose);
      expect(c.read(serverAddressProvider), _public);
      await Future<void>.delayed(const Duration(milliseconds: 50));
      for (final other in ['http://127.0.0.1:8000', 'https://example.com', '$_public']) {
        expect(c.read(serverAddressProvider.notifier).set(other), isFalse);
      }
      expect(c.read(serverAddressProvider), _public);
    });
  });

  test('an ended login and too many photos have their own message', () async {
    Future<(Object, ServerState)> ask(int status, String body, {String type = 'application/json', bool testAccess = true}) async {
      final api = HttpAnalysisApi(_public,
          testAccess: testAccess, client: MockClient((_) async => http.Response(body, status, headers: {'content-type': type})));
      Object got;
      try {
        got = await api.analyse(jpeg40x30);
      } on AnalysisFailure catch (e) {
        got = e.kind;
      }
      return (got, await api.state());
    }

    String error(String code) => jsonEncode({'error': {'code': code, 'message': 'x'}});
    expect(await ask(401, error('login_required')), (FailureKind.login, ServerState.login));
    expect(await ask(200, '<html>', type: 'text/html; charset=utf-8'), (FailureKind.login, ServerState.login));
    expect(await ask(403, '<html>', type: 'text/html'), (FailureKind.login, ServerState.login));
    expect((await ask(502, '<html>', type: 'text/html')).$1, FailureKind.server);
    expect((await ask(429, error('rate_limited'))).$1, FailureKind.tooOften);
    expect((await ask(200, jsonEncode(answerJson()))).$1, isA<AnalysisAnswer>());
    expect(await ask(200, '<html>', type: 'text/html', testAccess: false), (FailureKind.broken, ServerState.unreachable));
  });

  Future<ProviderContainer> open(WidgetTester tester, String lang, {Uri? address, double textScale = 1.3, Size size = const Size(360, 640)}) async {
    tester.view
      ..physicalSize = size
      ..devicePixelRatio = 1;
    tester.platformDispatcher.textScaleFactorTestValue = textScale;
    addTearDown(tester.view.reset);
    addTearDown(tester.platformDispatcher.clearAllTestValues);
    final c = ProviderContainer(overrides: [
      analysisApiProvider.overrideWithValue(FakeApi([FailureKind.login])),
      testAccessProvider.overrideWithValue(address),
    ]);
    addTearDown(c.dispose);
    c.read(settingsProvider.notifier).setLang(lang);
    await tester.pumpWidget(UncontrolledProviderScope(container: c, child: const EcgApp()));
    await tester.pumpAndSettle();
    return c;
  }

  // Every screen from which the camera or the gallery opens, and the first one.
  const before = ['/welcome', '/home', '/new/guide', '/new/camera'];

  for (final lang in ['ru', 'ky', 'en']) {
    final l = lookupAppLocalizations(Locale(lang));
    for (final (scale, size) in [(1.0, const Size(393, 852)), (1.3, const Size(360, 640)), (2.0, const Size(360, 640)), (1.0, const Size(740, 360))]) {
      testWidgets('test pages only: said before the camera, no overflow ($lang x$scale ${size.width.round()})', (tester) async {
        final c = await open(tester, lang, address: _public, textScale: scale, size: size);
        for (final r in [...before, '/settings', '/about']) {
          c.read(routerProvider).go(r);
          await settlePhoto(tester);
          expect(tester.takeException(), isNull, reason: r);
          if (before.contains(r)) expect(find.text(l.testPagesOnly).hitTestable(), findsOneWidget, reason: r);
          if (scale == 1.3) {
            for (final p in tester.renderObjectList<RenderParagraph>(find.byType(RichText))) {
              expect(p.getMinIntrinsicWidth(double.infinity), lessThanOrEqualTo(p.size.width + 0.5),
                  reason: '$r: ${p.text.toPlainText()}');
            }
          }
        }
      });
    }

    testWidgets('test build: fixed address, texts about the test server ($lang)', (tester) async {
      final c = await open(tester, lang, address: _public);
      expect(find.text(l.welcomeBodyTest), findsOneWidget);
      c.read(routerProvider).go('/settings');
      await settlePhoto(tester);
      expect(find.byType(TextField), findsNothing);
      expect(find.text('$_public'), findsOneWidget);
      c.read(routerProvider).go('/about');
      await settlePhoto(tester);
      await reveal(tester, find.text(l.dataTextTest));
      c.read(draftProvider.notifier).setPhoto(jpeg40x30);
      c.read(routerProvider).go('/home');
      c.read(routerProvider).push('/new/crop');
      await settlePhoto(tester);
      expect(find.text(l.failLogin), findsOneWidget, reason: 'and not that the photo is kept');
    });
  }

  testWidgets('usual build: no notice, address field as before', (tester) async {
    final l = lookupAppLocalizations(const Locale('en'));
    final c = await open(tester, 'en');
    for (final r in before) {
      c.read(routerProvider).go(r);
      await settlePhoto(tester);
      expect(find.text(l.testPagesOnly), findsNothing);
      if (r == '/welcome') expect(find.text(l.welcomeBody), findsOneWidget);
    }
    c.read(routerProvider).go('/settings');
    await settlePhoto(tester);
    expect(find.byType(TextField), findsOneWidget);
    expect(failureText(l, FailureKind.unreachable), l.failUnreachable);
    expect(failureText(l, FailureKind.unreachable, testAccess: true), l.failUnreachableTest);
  });
}
