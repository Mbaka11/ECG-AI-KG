import 'dart:async';
import 'dart:io';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

/// Loads the bundled font for every test: the default test font draws square boxes, so text
/// would be much wider than on a phone and overflow checks would mean nothing.
Future<void> testExecutable(FutureOr<void> Function() testMain) async {
  TestWidgetsFlutterBinding.ensureInitialized();
  final bytes = File('assets/fonts/NotoSans.ttf').readAsBytesSync();
  await (FontLoader('NotoSans')..addFont(Future.value(ByteData.sublistView(bytes)))).load();
  await testMain();
}
