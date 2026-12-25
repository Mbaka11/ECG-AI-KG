import 'dart:ui' as ui;

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/ecg_case.dart';
import 'demo_photo.dart';
import 'page_quad.dart';

/// Where the ECG grid is in a photo.
class PageDetection {
  const PageDetection({required this.quad, required this.isStub, this.foldSuspected = false});

  /// Suggested corners. The user always sees them and can move them.
  final PageQuad quad;

  /// True while no real detector has looked at the photo. The crop screen says so.
  final bool isStub;

  /// The sheet looks folded: the main reason a photo cannot be read.
  final bool foldSuspected;
}

/// Finds the ECG grid in a photo. Replace [StubPageDetector] through [pageDetectorProvider];
/// no screen needs to change.
abstract interface class PageDetector {
  /// [demo] is set when the image is a drawn demo photo and null for a photo of the user.
  Future<PageDetection> detect(ui.Image photo, {Scenario? demo});
}

/// STUB. Looks at nothing: returns the known corners of the drawn demo photos, and a plain
/// inset rectangle for any other photo.
class StubPageDetector implements PageDetector {
  const StubPageDetector();

  @override
  Future<PageDetection> detect(ui.Image photo, {Scenario? demo}) async => PageDetection(
        quad: demo == null ? PageQuad.inset(0.1) : DemoPhoto.gridQuad,
        isStub: true,
        foldSuspected: demo == Scenario.grey,
      );
}

final pageDetectorProvider = Provider<PageDetector>((ref) => const StubPageDetector());
