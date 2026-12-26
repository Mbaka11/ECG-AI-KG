import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

import 'analysis_answer.dart';
import 'test_access.dart';

/// Why there is no answer. Every kind has its own text; none of them has a colour or a result.
enum FailureKind { unreachable, timeout, busy, loading, modelFailed, broken, badPhoto, tooLarge, badCorners, server, login, tooOften }

class AnalysisFailure implements Exception {
  const AnalysisFailure(this.kind);
  final FailureKind kind;

  @override
  String toString() => 'AnalysisFailure(${kind.name})';
}

enum ServerState { ready, testMode, loading, failed, unreachable, login }

/// The analysis server, seen from the app. Tests replace it through [analysisApiProvider].
abstract interface class AnalysisApi {
  /// Throws [AnalysisFailure], and nothing else. [corners]: pixels of the upright photo, only
  /// when the user moved them. [cancel] stops waiting for the answer.
  Future<AnalysisAnswer> analyse(Uint8List photo, {List<(double, double)>? corners, Future<void>? cancel});

  Future<ServerState> state();
}

class HttpAnalysisApi implements AnalysisApi {
  HttpAnalysisApi(this.address, {http.Client? client, this.timeout = const Duration(minutes: 5), this.testAccess = false})
      : _client = client ?? http.Client();
  final Uri address;

  /// In a test build a tunnel may answer with its own HTML page: the login has ended.
  final bool testAccess;
  bool _loginPage(http.Response r) =>
      testAccess && (r.headers['content-type'] ?? '').startsWith('text/html') && r.statusCode < 500;

  final http.Client _client;

  /// Above the server's own limit for two passes of the network, so that it answers first.
  final Duration timeout;
  static const _healthTimeout = Duration(seconds: 5);

  @override
  Future<AnalysisAnswer> analyse(Uint8List photo, {List<(double, double)>? corners, Future<void>? cancel}) async {
    final stop = Completer<void>();
    void abort() => stop.isCompleted ? null : stop.complete();
    cancel?.then((_) => abort());
    // The file name of the phone is not sent: it can hold a date or a name.
    final request = http.AbortableMultipartRequest('POST', address.resolve('/v1/analyses'), abortTrigger: stop.future)
      ..files.add(http.MultipartFile.fromBytes('photo', photo, filename: 'photo'));
    if (corners != null) {
      request.fields['corners'] = jsonEncode([for (final (x, y) in corners) [x, y]]);
    }
    try {
      final r = await _client.send(request).then(http.Response.fromStream).timeout(timeout);
      if (_loginPage(r)) throw const AnalysisFailure(FailureKind.login);
      if (r.statusCode == 200) return AnalysisAnswer.fromJson(jsonDecode(utf8.decode(r.bodyBytes)));
      throw AnalysisFailure(await _error(r));
    } on AnalysisFailure {
      rethrow;
    } on TimeoutException {
      abort();
      throw const AnalysisFailure(FailureKind.timeout);
    } on FormatException {
      throw const AnalysisFailure(FailureKind.broken);
    } catch (_) {
      throw const AnalysisFailure(FailureKind.unreachable);
    }
  }

  Future<FailureKind> _error(http.Response r) async {
    String? code;
    try {
      code = ((jsonDecode(utf8.decode(r.bodyBytes)) as Map)['error'] as Map)['code'] as String;
    } catch (_) {
      // Not an answer of our server; the status is all we have.
    }
    return switch (code) {
      'busy' => FailureKind.busy,
      'model_not_ready' => await state() == ServerState.failed ? FailureKind.modelFailed : FailureKind.loading,
      'unreadable_image' => FailureKind.badPhoto,
      'too_large' || 'too_many_pixels' => FailureKind.tooLarge,
      'bad_corners' => FailureKind.badCorners,
      'login_required' => FailureKind.login,
      'rate_limited' => FailureKind.tooOften,
      _ => FailureKind.server,
    };
  }

  @override
  Future<ServerState> state() async {
    try {
      final r = await _client.get(address.resolve('/v1/health')).timeout(_healthTimeout);
      if (_loginPage(r) || testAccess && r.statusCode == 401) return ServerState.login;
      final m = jsonDecode(utf8.decode(r.bodyBytes)) as Map<String, dynamic>;
      return switch (m['status']) {
        'ready' => ((m['parts'] as Map)['digitiser'] as Map)['source'] == 'real' ? ServerState.ready : ServerState.testMode,
        'loading' => ServerState.loading,
        'failed' => ServerState.failed,
        _ => ServerState.unreachable,
      };
    } catch (_) {
      return ServerState.unreachable;
    }
  }
}

/// Where the server is. Only this computer: the server listens nowhere else, and a typing error
/// must not send an ECG photo to a stranger. A test build has one other address, fixed at build time.
class ServerAddress extends Notifier<Uri> {
  static const _key = 'server.v1';
  static const _hosts = {'127.0.0.1', 'localhost', '10.0.2.2'};
  static const _built = String.fromEnvironment('ECG_SERVER');

  /// `flutter run --dart-define=ECG_SERVER=http://127.0.0.1:8001` changes the default.
  static Uri get standard =>
      parse(_built) ??
      Uri.parse(!kIsWeb && defaultTargetPlatform == TargetPlatform.android
          ? 'http://10.0.2.2:8000' // this computer, seen from the Android emulator
          : 'http://127.0.0.1:8000');

  /// Null when the text is not an allowed address.
  static Uri? parse(String text) {
    final u = Uri.tryParse(text.trim());
    if (u == null || u.scheme != 'http' || !_hosts.contains(u.host) || u.userInfo.isNotEmpty) return null;
    if (!const {'', '/'}.contains(u.path) || u.hasQuery || u.hasFragment) return null;
    return Uri(scheme: 'http', host: u.host, port: u.port);
  }

  @override
  Uri build() {
    final fixed = ref.watch(testAccessProvider);
    if (fixed != null) return fixed; // a saved address of another build does not count
    _restore();
    return standard;
  }

  Future<void> _restore() async {
    try {
      final saved = parse((await SharedPreferences.getInstance()).getString(_key) ?? '');
      if (saved != null && ref.mounted) state = saved;
    } catch (_) {
      // Storage is a convenience: the default address stays.
    }
  }

  /// False, and no change, when the address is not allowed.
  bool set(String text) {
    final u = parse(text);
    if (u == null || ref.read(testAccessProvider) != null) return false;
    state = u;
    SharedPreferences.getInstance().then((p) => p.setString(_key, '$u')).ignore();
    return true;
  }
}

final serverAddressProvider = NotifierProvider<ServerAddress, Uri>(ServerAddress.new);

final analysisApiProvider = Provider<AnalysisApi>((ref) => HttpAnalysisApi(
    ref.watch(serverAddressProvider),
    testAccess: ref.watch(testAccessProvider) != null));

/// Asked when a screen that shows it opens, and again on tap.
final serverStateProvider = FutureProvider.autoDispose<ServerState>((ref) => ref.watch(analysisApiProvider).state());
