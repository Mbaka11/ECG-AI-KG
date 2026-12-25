import 'dart:ui' as ui;

import 'package:flutter/material.dart';

import '../models/ecg_case.dart';
import 'demo_photo.dart';
import 'page_quad.dart';

/// The whole photo, scaled to the widget.
class PhotoPainter extends CustomPainter {
  const PhotoPainter(this.image);
  final ui.Image image;

  @override
  void paint(Canvas canvas, Size size) => canvas.drawImageRect(
      image, Offset.zero & imageSize(image), Offset.zero & size, Paint()..filterQuality = FilterQuality.medium);

  @override
  bool shouldRepaint(covariant PhotoPainter old) => old.image != image;
}

Size imageSize(ui.Image i) => Size(i.width.toDouble(), i.height.toDouble());

/// The area inside [quad], straightened to a flat page. This is a real perspective
/// correction, also for the user's own photo; only the detection of the corners is a stub.
class FlatPage extends StatelessWidget {
  const FlatPage({super.key, required this.image, required this.quad, this.readingOf, this.semanticLabel});
  final ui.Image image;
  final PageQuad quad;

  /// Demo photos only: also draw what the app "read", on top of the paper.
  final Scenario? readingOf;
  final String? semanticLabel;

  @override
  Widget build(BuildContext context) => Semantics(
        image: true,
        label: semanticLabel,
        child: AspectRatio(
          aspectRatio: quad.aspect(imageSize(image)),
          child: ClipRect(child: CustomPaint(painter: _FlatPainter(image, quad, readingOf))),
        ),
      );
}

class _FlatPainter extends CustomPainter {
  const _FlatPainter(this.image, this.quad, this.readingOf);
  final ui.Image image;
  final PageQuad quad;
  final Scenario? readingOf;

  @override
  void paint(Canvas canvas, Size size) {
    if (!quad.isUsable || size.isEmpty) return;
    final photo = imageSize(image);
    canvas.save();
    canvas.transform(Matrix4.inverted(rectToQuad(size, quad.scaled(photo))).storage);
    canvas.drawImage(image, Offset.zero, Paint()..filterQuality = FilterQuality.medium);
    canvas.restore();
    if (readingOf != null) DemoPhoto.paintReading(canvas, size, quad, readingOf!);
  }

  @override
  bool shouldRepaint(covariant _FlatPainter old) =>
      old.image != image || old.quad != quad || old.readingOf != readingOf;
}
