import 'dart:ui' as ui;

import 'package:flutter/material.dart';

import '../models/ecg_case.dart';
import '../theme/tokens.dart';
import '../widgets/ecg_trace.dart';
import 'page_quad.dart';

DemoRhythm rhythmFor(Scenario s) => switch (s) {
      Scenario.red => DemoRhythm.stElevation,
      Scenario.amber => DemoRhythm.af,
      Scenario.green => DemoRhythm.sinus,
      Scenario.grey => DemoRhythm.noisy,
    };

/// A drawn "phone photo" of a synthetic 12-lead sheet on a dark table. It stands in for a
/// camera image, so cropping and flattening can be shown without a real ECG photo.
class DemoPhoto {
  static const size = Size(1600, 1200);

  /// Sheet corners in the photo: slightly turned and seen at an angle, like a real one.
  static const sheetQuad =
      PageQuad(Offset(0.115, 0.165), Offset(0.905, 0.125), Offset(0.945, 0.835), Offset(0.065, 0.875));

  static final Matrix4 _sheetToPhoto = rectToQuad(EcgSheet.sizeMm, sheetQuad.scaled(size));

  /// Corners of the ECG grid (not of the sheet): this is the area the reader needs.
  static final PageQuad gridQuad = () {
    const g = EcgSheet.grid;
    Offset at(Offset mm) {
      final p = applyTransform(_sheetToPhoto, mm);
      return Offset(p.dx / size.width, p.dy / size.height);
    }

    return PageQuad(at(g.topLeft), at(g.topRight), at(g.bottomRight), at(g.bottomLeft));
  }();

  static final _cache = <Scenario, ui.Image>{};

  static ui.Image image(Scenario s) => _cache[s] ??= _render(s);

  static ui.Image _render(Scenario s) {
    final rec = ui.PictureRecorder();
    final canvas = Canvas(rec, Offset.zero & size);
    final all = Offset.zero & size;
    canvas.drawRect(all, Paint()..color = const Color(0xFF29333B));
    final folded = s == Scenario.grey;

    if (folded) {
      // Two halves that do not lie in one plane: the crease is pushed out of line.
      const mm = EcgSheet.sizeMm;
      final [tl, tr, br, bl] = sheetQuad.scaled(size);
      final top = Offset.lerp(tl, tr, 0.54)! + const Offset(0, 62);
      final bottom = Offset.lerp(bl, br, 0.54)! + const Offset(0, 48);
      final cut = mm.width * 0.54;
      _shadow(canvas, [tl, top, tr, br, bottom, bl]);
      for (final (left, quad) in [
        (true, [tl, top, bottom, bl]),
        (false, [top, tr, br, bottom]),
      ]) {
        canvas.save();
        canvas.transform(rectToQuad(Size(left ? cut : mm.width - cut, mm.height), quad).storage);
        canvas.clipRect(Rect.fromLTWH(0, 0, left ? cut : mm.width - cut, mm.height));
        if (!left) canvas.translate(-cut, 0);
        EcgSheet.paint(canvas, s);
        // The crease swallows part of the trace and throws a shadow.
        final crease = Rect.fromLTRB(cut - (left ? 34 : 0), 0, cut + (left ? 0 : 30), mm.height);
        canvas.drawRect(
            crease,
            Paint()
              ..shader = ui.Gradient.linear(
                  crease.topLeft, crease.topRight, left
                      ? [Colors.black.withValues(alpha: 0), Colors.black.withValues(alpha: 0.62)]
                      : [Colors.white.withValues(alpha: 0.95), Colors.white.withValues(alpha: 0)]));
        canvas.restore();
      }
    } else {
      _shadow(canvas, sheetQuad.scaled(size));
      canvas.save();
      canvas.transform(_sheetToPhoto.storage);
      EcgSheet.paint(canvas, s);
      canvas.restore();
    }
    // Uneven room light.
    canvas.drawRect(
        all,
        Paint()
          ..shader = ui.Gradient.linear(all.topLeft, all.bottomRight, [
            Colors.white.withValues(alpha: 0.06),
            Colors.black.withValues(alpha: folded ? 0.40 : 0.16),
          ]));
    return rec.endRecording().toImageSync(size.width.toInt(), size.height.toInt());
  }

  static void _shadow(Canvas canvas, List<Offset> outline) => canvas.drawPath(
      (Path()..addPolygon(outline, true)).shift(const Offset(8, 16)),
      Paint()
        ..color = Colors.black.withValues(alpha: 0.5)
        ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 18));

  /// Draws only the traces, in the "app reading" colour, on the flattened page.
  /// [quad] is the crop the user chose, so the overlay stays on the paper trace.
  static void paintReading(Canvas canvas, Size page, PageQuad quad, Scenario s) {
    canvas.save();
    canvas.transform(Matrix4.inverted(rectToQuad(page, quad.scaled(size))).storage);
    canvas.transform(_sheetToPhoto.storage);
    EcgSheet.paintTraces(canvas, s, Tokens.reading, 0.75);
    canvas.restore();
  }
}

/// A landscape sheet with a 3×4 + II layout, drawn in millimetres. Synthetic, marked DEMO.
class EcgSheet {
  static const sizeMm = Size(280, 200);
  static const grid = Rect.fromLTWH(15, 30, 250, 155);
  static const _rowMm = 38.0;

  static const _leads = [
    [('I', 0.6), ('aVR', -0.7), ('V1', -0.6), ('V4', 1.0)],
    [('II', 1.0), ('aVL', 0.4), ('V2', -0.4), ('V5', 1.0)],
    [('III', 0.6), ('aVF', 0.8), ('V3', 0.5), ('V6', 0.8)],
  ];

  static void paint(Canvas canvas, Scenario s) {
    canvas.drawRect(Offset.zero & sizeMm, Paint()..color = const Color(0xFFFDFCFA));
    _text(canvas, 'DEMO · synthetic ECG, no patient', const Offset(15, 9), 7);
    _text(canvas, s == Scenario.grey ? '25 mm/s' : '25 mm/s   10 mm/mV', const Offset(15, 19), 6);
    canvas.drawRect(grid, Paint()..color = Tokens.paper);
    final minor = Paint()
      ..color = Tokens.gridMinor
      ..strokeWidth = 0.15;
    final major = Paint()
      ..color = Tokens.gridMajor
      ..strokeWidth = 0.35;
    for (var i = 0; i <= grid.width; i++) {
      final x = grid.left + i;
      canvas.drawLine(Offset(x, grid.top), Offset(x, grid.bottom), i % 5 == 0 ? major : minor);
    }
    for (var i = 0; i <= grid.height; i++) {
      final y = grid.top + i;
      canvas.drawLine(Offset(grid.left, y), Offset(grid.right, y), i % 5 == 0 ? major : minor);
    }
    paintTraces(canvas, s, const Color(0xFF1B1B1F), 0.55);
    for (var r = 0; r < 3; r++) {
      for (var c = 0; c < 4; c++) {
        _text(canvas, _leads[r][c].$1, Offset(grid.left + c * 62.5 + 2, grid.top + r * _rowMm + 1), 6.5);
      }
    }
    _text(canvas, 'II', Offset(grid.left + 2, grid.top + 3 * _rowMm + 3), 6.5);
    // Inside the grid, so the mark survives the crop.
    _text(canvas, 'DEMO · synthetic', Offset(grid.right - 50, grid.bottom - 9), 6.5);
  }

  static void paintTraces(Canvas canvas, Scenario s, Color color, double width) {
    final rhythm = rhythmFor(s);
    final pen = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = width
      ..strokeJoin = StrokeJoin.round;
    final plain = synthEcg(rhythm == DemoRhythm.stElevation ? DemoRhythm.sinus : rhythm);
    final full = synthEcg(rhythm);
    void run(List<double> v, double gain, double x0, double base, int from, int to) {
      final p = Path();
      for (var i = from; i < to; i++) {
        final x = x0 + (i - from) / 250 * 25;
        final y = base - v[i] * gain * 10;
        i == from ? p.moveTo(x, y) : p.lineTo(x, y);
      }
      canvas.drawPath(p, pen);
    }

    for (var r = 0; r < 3; r++) {
      for (var c = 0; c < 4; c++) {
        final (name, gain) = _leads[r][c];
        final inferior = const {'II', 'III', 'aVF'}.contains(name);
        run(inferior ? full : plain, gain, grid.left + c * 62.5, grid.top + r * _rowMm + 22, c * 625, (c + 1) * 625);
      }
    }
    run(full, 1, grid.left, grid.top + 3 * _rowMm + 26, 0, 2500);
  }

  static void _text(Canvas canvas, String s, Offset at, double size) {
    (TextPainter(
      text: TextSpan(text: s, style: AppType.print.copyWith(fontSize: size, color: const Color(0xFF33363B))),
      textDirection: TextDirection.ltr,
    )..layout())
        .paint(canvas, at);
  }
}
