import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../l10n/app_localizations.dart';
import '../models/ecg_case.dart';
import '../theme/tokens.dart';

String urgencyLabel(AppLocalizations l, Urgency u) => switch (u) {
      Urgency.red => l.urgencyRed,
      Urgency.amber => l.urgencyAmber,
      Urgency.green => l.urgencyGreen,
      Urgency.grey => l.urgencyGrey,
    };

/// The urgency sign. Four silhouettes that stay different without colour:
/// octagon with "!", triangle with "!", circle with a tick, dashed square with "?".
/// Always used next to the urgency word.
class UrgencyMark extends StatelessWidget {
  const UrgencyMark(this.urgency, {super.key, this.size = 56, this.onLevel = false});
  final Urgency urgency;
  final double size;

  /// True on a background in the level colour: the sign is drawn in the text colour.
  final bool onLevel;

  @override
  Widget build(BuildContext context) {
    final s = Tokens.urgency(urgency);
    final grey = urgency == Urgency.grey;
    // On white, the amber sign keeps its yellow fill and gets a dark outline (yellow on
    // white alone is below 3:1).
    final shape = grey ? s.fg : (onLevel ? s.fg : s.bg);
    final glyph = grey ? s.fg : (onLevel ? s.bg : s.fg);
    return ExcludeSemantics(
      child: CustomPaint(
        size: Size.square(size),
        painter: _MarkPainter(urgency, shape, glyph, outline: !onLevel && urgency == Urgency.amber ? s.fg : null),
      ),
    );
  }
}

class _MarkPainter extends CustomPainter {
  const _MarkPainter(this.u, this.shape, this.glyph, {this.outline});
  final Urgency u;
  final Color shape;
  final Color glyph;
  final Color? outline;

  @override
  void paint(Canvas canvas, Size size) {
    final n = size.width;
    final fill = Paint()..color = shape;
    final pen = Paint()
      ..color = glyph
      ..style = PaintingStyle.stroke
      ..strokeWidth = n * 0.11
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;

    void rounded(Path p) {
      if (outline != null) {
        canvas.drawPath(
            p,
            Paint()
              ..color = outline!
              ..style = PaintingStyle.stroke
              ..strokeWidth = n * 0.14
              ..strokeJoin = StrokeJoin.round);
      }
      canvas.drawPath(p, fill);
      canvas.drawPath(
          p,
          Paint()
            ..color = shape
            ..style = PaintingStyle.stroke
            ..strokeWidth = n * 0.06
            ..strokeJoin = StrokeJoin.round);
    }

    void bang(double top, double bottom, double dot) {
      canvas.drawLine(Offset(n / 2, n * top), Offset(n / 2, n * bottom), pen);
      canvas.drawCircle(Offset(n / 2, n * dot), n * 0.065, Paint()..color = glyph);
    }

    switch (u) {
      case Urgency.red:
        final p = Path()
          ..addPolygon([
            for (var i = 0; i < 8; i++)
              Offset(n / 2 + n * 0.49 * math.cos(math.pi / 8 + i * math.pi / 4),
                  n / 2 + n * 0.49 * math.sin(math.pi / 8 + i * math.pi / 4)),
          ], true);
        rounded(p);
        bang(0.27, 0.53, 0.72);
      case Urgency.amber:
        rounded(Path()
          ..addPolygon([Offset(n * 0.5, n * 0.09), Offset(n * 0.95, n * 0.88), Offset(n * 0.05, n * 0.88)], true));
        bang(0.40, 0.58, 0.755);
      case Urgency.green:
        canvas.drawCircle(Offset(n / 2, n / 2), n * 0.49, fill);
        canvas.drawPath(
            Path()
              ..moveTo(n * 0.29, n * 0.52)
              ..lineTo(n * 0.44, n * 0.67)
              ..lineTo(n * 0.72, n * 0.36),
            pen);
      case Urgency.grey:
        DashedBorderPainter(color: shape, radius: n * 0.16, width: n * 0.065, dash: n * 0.17, gap: n * 0.11)
            .paint(canvas, size);
        final q = TextPainter(
          text: TextSpan(text: '?', style: AppType.number.copyWith(fontSize: n * 0.66, color: glyph, fontWeight: FontWeight.w800)),
          textDirection: TextDirection.ltr,
        )..layout();
        q.paint(canvas, Offset((n - q.width) / 2, (n - q.height) / 2));
    }
  }

  @override
  bool shouldRepaint(covariant _MarkPainter old) => old.u != u || old.shape != shape || old.glyph != glyph;
}

/// Dashed rounded-rectangle outline (used only for the grey "no result" state).
class DashedBorderPainter extends CustomPainter {
  const DashedBorderPainter(
      {required this.color, required this.radius, this.width = 2.5, this.dash = 10, this.gap = 7});
  final Color color;
  final double radius, width, dash, gap;

  @override
  void paint(Canvas canvas, Size size) {
    final rect = (Offset.zero & size).deflate(width / 2);
    final path = Path()..addRRect(RRect.fromRectAndRadius(rect, Radius.circular(radius)));
    final paint = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = width;
    for (final m in path.computeMetrics()) {
      for (var d = 0.0; d < m.length; d += dash + gap) {
        canvas.drawPath(m.extractPath(d, math.min(d + dash, m.length)), paint);
      }
    }
  }

  @override
  bool shouldRepaint(covariant DashedBorderPainter old) => old.color != color || old.radius != radius;
}
