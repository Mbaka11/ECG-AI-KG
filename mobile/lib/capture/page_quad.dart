import 'dart:math' as math;
import 'dart:ui';

import 'package:flutter/widgets.dart' show Matrix4;

/// Four corners of the ECG area in a photo, in fractions of the photo size (0..1).
/// Order: top left, top right, bottom right, bottom left.
class PageQuad {
  const PageQuad(this.tl, this.tr, this.br, this.bl);

  factory PageQuad.inset(double f) =>
      PageQuad(Offset(f, f), Offset(1 - f, f), Offset(1 - f, 1 - f), Offset(f, 1 - f));

  final Offset tl, tr, br, bl;

  List<Offset> get corners => [tl, tr, br, bl];

  PageQuad withCorner(int i, Offset p) {
    final c = [...corners];
    c[i] = Offset(p.dx.clamp(0.0, 1.0), p.dy.clamp(0.0, 1.0));
    return PageQuad(c[0], c[1], c[2], c[3]);
  }

  /// The corners in pixels of an image or widget of the given [size].
  List<Offset> scaled(Size size) =>
      [for (final p in corners) Offset(p.dx * size.width, p.dy * size.height)];

  /// Convex, not mirrored and not tiny: only then can the page be flattened.
  bool get isUsable {
    final c = corners;
    var area = 0.0;
    for (var i = 0; i < 4; i++) {
      final a = c[i], b = c[(i + 1) % 4], d = c[(i + 2) % 4];
      final cross = (b.dx - a.dx) * (d.dy - b.dy) - (b.dy - a.dy) * (d.dx - b.dx);
      if (cross <= 1e-4) return false;
      area += a.dx * b.dy - b.dx * a.dy;
    }
    return area / 2 > 0.02;
  }

  /// Width / height of the flattened page, estimated from the side lengths.
  double aspect(Size photo) {
    final c = scaled(photo);
    final w = ((c[1] - c[0]).distance + (c[2] - c[3]).distance) / 2;
    final h = ((c[3] - c[0]).distance + (c[2] - c[1]).distance) / 2;
    return (w / math.max(h, 1)).clamp(0.5, 6.0);
  }

  @override
  bool operator ==(Object other) =>
      other is PageQuad && other.tl == tl && other.tr == tr && other.br == br && other.bl == bl;

  @override
  int get hashCode => Object.hash(tl, tr, br, bl);
}

/// Perspective transform that maps the rectangle (0,0)-[from] onto the four points [to]
/// (top left, top right, bottom right, bottom left). Closed form after Heckbert, 1989.
/// Invert it to flatten a photographed page.
Matrix4 rectToQuad(Size from, List<Offset> to) {
  final [p0, p1, p2, p3] = to;
  final d1 = p1 - p2, d2 = p3 - p2, s = p0 - p1 + p2 - p3;
  final den = d1.dx * d2.dy - d2.dx * d1.dy;
  final g = (s.dx * d2.dy - d2.dx * s.dy) / den;
  final h = (d1.dx * s.dy - s.dx * d1.dy) / den;
  final a = p1.dx - p0.dx + g * p1.dx, b = p3.dx - p0.dx + h * p3.dx;
  final d = p1.dy - p0.dy + g * p1.dy, e = p3.dy - p0.dy + h * p3.dy;
  final w = from.width, t = from.height;
  // Column-major 4×4 with an untouched z axis.
  return Matrix4(
    a / w, d / w, 0, g / w, //
    b / t, e / t, 0, h / t, //
    0, 0, 1, 0, //
    p0.dx, p0.dy, 0, 1,
  );
}

/// Applies a perspective transform to a point.
Offset applyTransform(Matrix4 m, Offset p) {
  final s = m.storage;
  final w = s[3] * p.dx + s[7] * p.dy + s[15];
  return Offset((s[0] * p.dx + s[4] * p.dy + s[12]) / w, (s[1] * p.dx + s[5] * p.dy + s[13]) / w);
}
