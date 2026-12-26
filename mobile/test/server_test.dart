import 'dart:convert';
import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:ecg_ai_kg/capture/page_quad.dart';
import 'package:ecg_ai_kg/capture/photo_info.dart';
import 'package:ecg_ai_kg/data/demo_cases.dart';
import 'package:ecg_ai_kg/data/real_case.dart';
import 'package:ecg_ai_kg/l10n/app_localizations.dart';
import 'package:ecg_ai_kg/models/ecg_case.dart';
import 'package:ecg_ai_kg/server/analysis_answer.dart';
import 'package:ecg_ai_kg/server/analysis_api.dart';
import 'package:ecg_ai_kg/services/pdf_report.dart';
import 'package:ecg_ai_kg/state/case_store.dart';
import 'package:ecg_ai_kg/widgets/analysis_widgets.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'fakes.dart';

final _address = Uri.parse('http://127.0.0.1:8000');

Future<Object> _ask(Future<http.Response> Function(http.Request) reply, {Duration? timeout}) async {
  final api = HttpAnalysisApi(_address, client: MockClient(reply), timeout: timeout ?? const Duration(seconds: 5));
  try {
    return await api.analyse(jpeg40x30, corners: [(1, 2), (39, 2), (39, 28), (1, 28.5)]);
  } on AnalysisFailure catch (e) {
    return e.kind;
  }
}

http.Response _error(int status, String code) =>
    http.Response(jsonEncode({'error': {'code': code, 'message': 'x'}}), status);

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('client', () {
    test('sends the photo and the corners, nothing about the patient or the file', () async {
      late http.Request seen;
      final a = await _ask((r) async {
        seen = r;
        return http.Response(jsonEncode(answerJson()), 200);
      });
      expect((a as AnalysisAnswer).urgency, Urgency.green);
      expect(seen.url, Uri.parse('http://127.0.0.1:8000/v1/analyses'));
      final body = latin1.decode(seen.bodyBytes);
      expect(body, contains('[[1.0,2.0],[39.0,2.0],[39.0,28.0],[1.0,28.5]]'));
      expect(RegExp('name="([a-z]+)"').allMatches(body).map((m) => m[1]).toSet(), {'photo', 'corners'});
    });

    test('every failure has its own kind and never an answer', () async {
      Future<http.Response> health(http.Request r, String status, http.Response other) async =>
          r.url.path == '/v1/health' ? http.Response('{"status": "$status"}', 200) : other;
      for (final (reply, kind) in <(Future<http.Response> Function(http.Request), FailureKind)>[
        ((_) async => throw http.ClientException('refused'), FailureKind.unreachable),
        ((_) async => _error(503, 'busy'), FailureKind.busy),
        ((r) => health(r, 'loading', _error(503, 'model_not_ready')), FailureKind.loading),
        ((r) => health(r, 'failed', _error(503, 'model_not_ready')), FailureKind.modelFailed),
        ((_) async => _error(400, 'unreadable_image'), FailureKind.badPhoto),
        ((_) async => _error(400, 'bad_corners'), FailureKind.badCorners),
        ((_) async => _error(400, 'bad_request'), FailureKind.server),
        ((_) async => _error(413, 'too_large'), FailureKind.tooLarge),
        ((_) async => _error(413, 'too_many_pixels'), FailureKind.tooLarge),
        ((_) async => http.Response('<html>', 502), FailureKind.server),
        ((_) async => http.Response('<html>', 200), FailureKind.broken),
        ((_) async => http.Response('', 200), FailureKind.broken),
        ((_) async => http.Response('[]', 200), FailureKind.broken),
        ((_) async => http.Response('{"urgency": "green"}', 200), FailureKind.broken),
      ]) {
        expect(await _ask(reply), kind);
      }
      expect(
          await _ask((_) => Future.delayed(const Duration(seconds: 2), () => http.Response('', 200)),
              timeout: const Duration(milliseconds: 50)),
          FailureKind.timeout);
    });

    test('state of the server', () async {
      Future<ServerState> state(String body) =>
          HttpAnalysisApi(_address, client: MockClient((_) async => http.Response(body, 200))).state();
      String ready(String source) => '{"status": "ready", "parts": {"digitiser": {"source": "$source"}}}';
      expect(await state(ready('real')), ServerState.ready);
      expect(await state(ready('replay')), ServerState.testMode);
      expect(await state('{"status": "loading"}'), ServerState.loading);
      expect(await state('{"status": "failed"}'), ServerState.failed);
      expect(await state('no json'), ServerState.unreachable);
    });

    test('a photo can only go to this computer', () {
      for (final ok in ['http://127.0.0.1:8000', 'http://localhost:9/', ' http://10.0.2.2:8000 ']) {
        expect(ServerAddress.parse(ok), isNotNull, reason: ok);
      }
      for (final bad in [
        '', 'x', 'https://example.com', 'http://example.com:8000', 'http://127.0.0.1.example.com',
        'http://localhost@example.com', 'http://user@localhost', 'http://localhost/upload', 'http://192.168.1.4:8000',
      ]) {
        expect(ServerAddress.parse(bad), isNull, reason: bad);
      }
    });
  });

  group('answer', () {
    test('a green that was not earned is refused', () {
      for (final bad in [
        answerJson(verdict: 'retake'),
        answerJson(verdict: 'reject'),
        answerJson(failed: ['patterns']),
        answerJson(missing: ['V2']),
        answerJson(patternsStatus: 'not_enough_leads'),
        answerJson(patterns: {'MI': true}),
        answerJson(rhythm: {'tachycardia': 'yellow'}),
        answerJson(rhythm: {'signal_quality': 'grey'}),
      ]) {
        expect(() => answer(bad), throwsFormatException);
        expect(answer({...bad, 'urgency': 'grey'}).urgency, Urgency.grey);
      }
      expect(answer(answerJson()).urgency, Urgency.green);
      expect(answer(answerJson(patternsStatus: 'unavailable', patterns: {})).urgency, Urgency.green);
    });

    test('contradictions and unknown values are refused', () {
      for (final bad in [
        answerJson(urgency: 'yellow', rhythm: {'very_slow_avb': 'red'}),
        answerJson(urgency: 'red', verdict: 'reject'),
        answerJson(urgency: 'blue'),
        answerJson(verdict: 'fine'),
        answerJson(patternsStatus: 'maybe'),
        answerJson(corners: [[0, 0]]),
        {...answerJson(), 'api_version': '2'},
        {...answerJson(), 'status': 'pending'},
        for (final k in answerJson().keys)
          if (!const {'disclaimer', 'timings_ms'}.contains(k)) {...answerJson()}..remove(k),
      ]) {
        expect(() => answer(bad), throwsFormatException);
      }
    });

    test('null is accepted where the contract allows it', () {
      final a = answer(answerJson(urgency: 'grey', verdict: 'reject', reasons: ['no_page'], hr: null, corners: null));
      expect((a.heartRate, a.corners), (null, null));
    });

    test('a reason that only follows from a crash is not blamed on the photo', () {
      final a = answer(answerJson(urgency: 'grey', verdict: 'retake', reasons: ['leads_missing'], failed: ['digitise']));
      expect(a.photoReasons, isEmpty);
    });
  });

  group('case', () {
    EcgCase real(Map<String, dynamic> j) => caseFromAnswer(answer(j));
    final sourced = {
      for (final s in Scenario.values)
        for (final step in demoCase(s).steps) step.text.en,
    };

    test('patterns above the threshold are shown as to be confirmed, never with a number', () {
      final c = real(answerJson(urgency: 'yellow', patterns: {'MI': true, 'STTC': false, 'CD': true}));
      expect(c.findings.map((f) => f.title.en).join('|'), allOf(contains('heart attack'), contains('conduction')));
      expect(c.findings, hasLength(2));
      for (final f in c.findings) {
        expect(f.suspected, isTrue);
        expect(f.detail!.en, contains('to be confirmed'));
        expect('${f.title.en}${f.detail!.en}${c.headline.en}', isNot(matches(RegExp(r'\d'))));
      }
      expect(jsonEncode(c.answer!.toStore()), isNot(contains('0.8137')));
    });

    test('the most urgent finding gives the headline', () {
      final c = real(answerJson(urgency: 'red', hr: 35, rhythm: {'bradycardia': 'yellow', 'very_slow_avb': 'red'}));
      expect(c.headline.en, contains('Very slow'));
      expect(c.heartRate, 35);
    });

    test('AF seen twice is one finding, with the AF steps and notice', () {
      final c = real(answerJson(urgency: 'yellow', rhythm: {'irregular_af': 'yellow'}, patterns: {'AFIB': true}));
      expect(c.findings, hasLength(1));
      expect(c.extraNotices, contains(Notice.afConfirm));
      expect(c.steps.first.text.en, demoCase(Scenario.amber).steps.first.text.en);
    });

    test('no action step is new: all are the sourced texts', () {
      for (final j in [
        answerJson(),
        answerJson(urgency: 'red', rhythm: {'fast_wide_vt': 'red'}),
        answerJson(urgency: 'red', rhythm: {'irregular_af': 'red'}),
        for (final p in ['MI', 'STTC', 'CD', 'HYP', 'AFIB', 'NEW']) answerJson(urgency: 'yellow', patterns: {p: true}),
        answerJson(urgency: 'grey', verdict: 'retake'),
        answerJson(urgency: 'grey', failed: ['digitise']),
      ]) {
        final c = real(j);
        expect(c.steps, isNotEmpty);
        for (final s in c.steps) {
          expect(sourced, contains(s.text.en));
        }
        // ST-elevation transfer advice belongs to that finding only, which the server cannot make.
        expect(c.steps.map((s) => s.text.en), everyElement(isNot(contains('Arrange urgent transfer'))));
      }
    });

    test('grey shows no rate, keeps what was seen, and asks for a photo only when that helps', () {
      final poor = real(answerJson(urgency: 'grey', verdict: 'reject', hr: 35, rhythm: {'very_slow_avb': 'red'}));
      expect(poor.heartRate, isNull);
      expect(poor.findings.single.detail!.en, contains('not reliable'));
      expect(poor.steps.first.text.en, startsWith('Retake'));
      final crash = real(answerJson(urgency: 'grey', failed: ['digitise']));
      expect(crash.steps.map((s) => s.text.en), everyElement(isNot(startsWith('Retake'))));
    });

    test('green without the pattern network says that only the rhythm was checked', () {
      final c = real(answerJson(patternsStatus: 'unavailable', patterns: {}));
      expect(c.headline.en, contains('Only the rhythm'));
    });

    test('is kept with lead II and without the other samples; a damaged one is left out', () async {
      SharedPreferences.setMockInitialValues({});
      final c = real(answerJson(urgency: 'yellow', patterns: {'MI': true}, verdict: 'retake', reasons: ['blurry'], missing: ['V2'], patternsStatus: 'not_enough_leads'))
          .copyWith(age: 72, symptoms: {Symptom.chestPain});
      await CaseStore().save([c, demoCase(Scenario.green, id: 'C-1')]);
      final prefs = await SharedPreferences.getInstance();
      final raw = prefs.getString('cases.v1')!;
      expect(raw.length, lessThan(40000));
      final [back, demo] = (await CaseStore().load())!;
      expect((back.isDemo, back.urgency, back.age, back.id), (false, Urgency.amber, 72, c.id));
      expect(back.headline.en, c.headline.en);
      expect(back.answer!.missingLeads, ['V2']);
      expect(back.strip!.samples, hasLength(5000));
      expect(demo.isDemo, isTrue);

      final list = jsonDecode(raw) as List;
      ((list[0] as Map)['answer'] as Map)['urgency'] = 'green'; // tampered: not earned
      await prefs.setString('cases.v1', jsonEncode(list));
      expect((await CaseStore().load())!.map((e) => e.id), ['C-1']);
    });

    test('PDF builds for real results in every language', () async {
      for (final lang in ['en', 'ru', 'ky']) {
        await initializeDateFormatting(lang);
        for (final j in [
          answerJson(digitiser: 'REPLAY of saved outputs'),
          answerJson(urgency: 'red', verdict: 'retake', reasons: ['blurry', 'leads_missing'], missing: ['V1', 'V2'], rhythm: {'very_slow_avb': 'red'}, patternsStatus: 'not_enough_leads', patterns: {}),
          answerJson(urgency: 'grey', verdict: 'retake', failed: ['digitise'], hr: null, missing: leadNames),
        ]) {
          final bytes = await buildCasePdf(real(j), lookupAppLocalizations(Locale(lang)), lang);
          expect(String.fromCharCodes(bytes.take(5)), '%PDF-');
        }
      }
    });

    test('every reason of the contract has its own advice in every language', () {
      const codes = ['no_page', 'cut_off', 'too_small', 'blurry', 'too_dark', 'glare', 'uneven_light', 'folded',
        'upside_down', 'leads_missing', 'signal_implausible', 'unsupported_layout'];
      for (final lang in ['en', 'ru', 'ky']) {
        final l = lookupAppLocalizations(Locale(lang));
        expect({for (final c in [...codes, 'new_code']) reasonAdvice(l, c)}, hasLength(13));
      }
    });
  });

  group('EXIF', () {
    test('size of the upright photo for the eight orientations and both byte orders', () {
      expect(uprightPhotoSize(jpeg40x30), const Size(40, 30));
      for (var o = 1; o <= 8; o++) {
        for (final little in [true, false]) {
          expect(uprightPhotoSize(withOrientation(o, littleEndian: little)), o < 5 ? const Size(40, 30) : const Size(30, 40));
        }
      }
    });

    test('other files and damaged ones give null, not an exception', () {
      expect(uprightPhotoSize(Uint8List(0)), isNull);
      expect(uprightPhotoSize(utf8.encode('GIF89a and more')), isNull);
      expect(uprightPhotoSize(Uint8List.sublistView(jpeg40x30, 0, 20)), isNull);
    });

    test('the picture on the screen is upright too, so that the corners fit', () async {
      for (final o in [1, 3, 6, 8]) {
        final bytes = withOrientation(o);
        final codec = await ui.instantiateImageCodec(bytes, targetWidth: 2000, allowUpscaling: false);
        final image = (await codec.getNextFrame()).image;
        final size = uprightPhotoSize(bytes)!;
        expect(Size(image.width.toDouble(), image.height.toDouble()), size, reason: 'orientation $o');
        // The red quarter is top left in the stored picture.
        final px = (await image.toByteData())!;
        bool red(double fx, double fy) {
          final i = ((fy * image.height).floor() * image.width + (fx * image.width).floor()) * 4;
          return px.getUint8(i) > 180 && px.getUint8(i + 1) < 90;
        }

        final corner = switch (o) { 1 => (.2, .2), 3 => (.8, .8), 6 => (.8, .2), _ => (.2, .8) };
        expect(red(corner.$1, corner.$2), isTrue, reason: 'orientation $o');
      }
    });

    test('corners go to pixels of the upright photo and back', () {
      const q = PageQuad(Offset(.1, .2), Offset(.9, .2), Offset(.9, .8), Offset(.1, .75));
      final size = uprightPhotoSize(withOrientation(6))!;
      final px = quadToPixels(q, size);
      expect([px[0].$1, px[2].$2], [closeTo(3, 1e-9), closeTo(32, 1e-9)]);
      final back = quadFromPixels(px, size);
      expect((back.bl - q.bl).distance, lessThan(1e-9));
    });
  });
}
