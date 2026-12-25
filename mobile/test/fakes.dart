import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:ecg_ai_kg/server/analysis_answer.dart';
import 'package:ecg_ai_kg/server/analysis_api.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';

/// 40x30 grey JPEG without EXIF (made with Pillow).
final jpeg40x30 = base64Decode(_jpeg);
const _jpeg = '/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAA0JCgsKCA0LCgsODg0PEyAVExISEyccHhcgLikxMC4pLSwzOko+MzZGNywtQFdBRkxOUlNSMj5aYVpQYEpRUk//2wBDAQ4ODhMREyYVFSZPNS01T09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT0//wAARCAAeACgDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwDGop3lSf8APNvyo8qT/nm35V53Kz7P2sO6LFl/H+FWqrWasu/cpHTqKs120vgR8zmDTxMmvL8kFFFFaHEFFFFABRRRQAUUUUAf/9k=';

/// The same picture with an EXIF block that gives [orientation], inserted after the SOI marker.
Uint8List withOrientation(int orientation, {bool littleEndian = true}) {
  List<int> u16(int v) => littleEndian ? [v & 255, v >> 8] : [v >> 8, v & 255];
  List<int> u32(int v) => littleEndian ? [v, 0, 0, 0] : [0, 0, 0, v];
  final tiff = [
    ...(littleEndian ? [0x49, 0x49] : [0x4D, 0x4D]), ...u16(42), ...u32(8), //
    ...u16(1), ...u16(0x0112), ...u16(3), ...u32(1), ...u16(orientation), 0, 0, ...u32(0),
  ];
  final body = [0x45, 0x78, 0x69, 0x66, 0, 0, ...tiff];
  final n = body.length + 2;
  return Uint8List.fromList(
      [...jpeg40x30.take(2), 0xFF, 0xE1, n >> 8, n & 255, ...body, ...jpeg40x30.skip(2)]);
}

/// An answer of the server, as JSON. The defaults are a complete green one.
Map<String, dynamic> answerJson({
  String id = '1f0c9d3e-0000-4000-8000-000000000000',
  String urgency = 'green',
  String verdict = 'good',
  List<String> reasons = const [],
  double? hr = 72.4,
  Map<String, String> rhythm = const {},
  Map<String, bool> patterns = const {'MI': false},
  String patternsStatus = 'ok',
  List<String> missing = const [],
  List<String> failed = const [],
  List<List<double>>? corners = const [[4, 3], [36, 3], [36, 27], [4, 27]],
  String digitiser = 'ECG-Digitiser',
}) =>
    {
      'id': id,
      'api_version': '1',
      'status': 'done',
      'urgency': urgency,
      'quality': {'verdict': verdict, 'reasons': reasons, 'metrics': <String, double>{}},
      'rhythm': {
        'heart_rate_bpm': hr,
        'findings': [for (final e in rhythm.entries) {'rule': e.key, 'urgency': e.value}],
      },
      'patterns': [
        for (final e in patterns.entries) {'code': e.key, 'probability': 0.8137, 'above_threshold': e.value},
      ],
      'patterns_status': patternsStatus,
      'signals': {
        'fs': 500,
        'leads': {
          for (final n in leadNames)
            if (!missing.contains(n)) n: [for (var i = 0; i < (n == 'II' ? 5000 : 1250); i++) (i % 400) / 400],
        },
      },
      'crop': corners == null ? null : {'corners': corners, 'method': 'auto'},
      'failed_steps': failed,
      'model_versions': {'digitiser': digitiser, 'rules': 'ecg-rules 0.1.0', 'classifier': 'mixed'},
      'disclaimer': 'Decision support only, not a diagnosis.',
      'timings_ms': {'total': 900.0},
    };

AnalysisAnswer answer(Map<String, dynamic> json) => AnalysisAnswer.fromJson(jsonDecode(jsonEncode(json)));

/// Gives the prepared replies in order (the last one repeats): JSON, a [FailureKind], or a
/// [Completer] of JSON that the test finishes itself.
class FakeApi implements AnalysisApi {
  FakeApi(this.replies);
  List<Object> replies;
  ServerState server = ServerState.ready;

  /// Corners of each request; null when the server had to look for them.
  final sent = <List<(double, double)>?>[];
  int cancelled = 0;

  @override
  Future<AnalysisAnswer> analyse(Uint8List photo, {List<(double, double)>? corners, Future<void>? cancel}) async {
    final reply = replies[sent.length.clamp(0, replies.length - 1)];
    sent.add(corners);
    cancel?.then((_) => cancelled++);
    if (reply is FailureKind) throw AnalysisFailure(reply);
    return answer(reply is Completer<Map<String, dynamic>> ? await reply.future : reply as Map<String, dynamic>);
  }

  @override
  Future<ServerState> state() async => server;
}

/// Lets the engine decode the photo (real time), then settles the screens.
Future<void> settlePhoto(WidgetTester tester) async {
  for (var i = 0; i < 6; i++) {
    await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 20)));
    await tester.pump(const Duration(milliseconds: 100));
  }
}

/// Scrolls the page of the screen until [f] is built and visible.
Future<void> reveal(WidgetTester tester, Finder f) =>
    tester.scrollUntilVisible(f, 200, scrollable: find.byType(Scrollable).first);
