import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Build for the test-access mode of the server (section 5 of the contract), chosen with
/// `--dart-define=ECG_TEST_ACCESS=same-origin` (web) or `=https://one.exact.host`. Empty in the usual build.
const _define = String.fromEnvironment('ECG_TEST_ACCESS');

/// Also the mark by which the server recognises a build for this mode (`BUILD_MARK` in access.py).
const appTitle = _define == '' ? 'ECG-AI KG' : 'ECG-AI KG - test pages only';

/// The one address of a test build, or null when [define] is empty. A wrong value stops the app: it
/// must not fall back to the usual build, which has no notice about test pages.
Uri? testAddress(String define, {required Uri page, required bool web}) {
  if (define.isEmpty) return null;
  final Uri? u;
  if (define == 'same-origin') {
    // http only on this computer, to try the build before a tunnel is opened.
    final local = page.scheme == 'http' && const {'127.0.0.1', 'localhost'}.contains(page.host);
    u = web && (page.scheme == 'https' || local) && page.host.isNotEmpty ? Uri.parse(page.origin) : null;
  } else {
    final v = Uri.tryParse(define);
    final ok = v != null &&
        v.scheme == 'https' &&
        v.host.contains('.') &&
        !v.host.contains('*') &&
        v.userInfo.isEmpty &&
        const {'', '/'}.contains(v.path) &&
        !v.hasQuery &&
        !v.hasFragment;
    u = ok ? Uri.parse(v.origin) : null;
  }
  return u ?? (throw StateError('ECG_TEST_ACCESS is not an allowed address for this page'));
}

/// Stops the start of a test build with a wrong address. Nothing in the usual build.
void checkTestBuild() => testAddress(_define, page: Uri.base, web: kIsWeb);

/// Null in the usual build. Tests replace it.
final testAccessProvider = Provider<Uri?>((_) => testAddress(_define, page: Uri.base, web: kIsWeb));
