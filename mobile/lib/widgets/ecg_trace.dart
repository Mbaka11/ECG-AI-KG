import 'dart:math' as math;

import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';

import '../l10n/app_localizations.dart';
import '../theme/tokens.dart';

/// Rhythm patterns used to draw demo traces. These are synthetic shapes for the
/// UI prototype only; they are not clinical examples.
enum DemoRhythm { sinus, sinusTachy, sinusBrady, af, stElevation, noisy }

final _synthCache = <(DemoRhythm, double, int, int), List<double>>{};

/// Generates a synthetic single-lead ECG (mV) sampled at [fs] Hz. Cached: the same trace is
/// drawn on several screens and on every repaint.
List<double> synthEcg(DemoRhythm rhythm, {double seconds = 10, int fs = 250, int seed = 7}) =>
    _synthCache[(rhythm, seconds, fs, seed)] ??= _synth(rhythm, seconds, fs, seed);

List<double> _synth(DemoRhythm rhythm, double seconds, int fs, int seed) {
  final rnd = math.Random(seed);
  final n = (seconds * fs).round();
  final out = List<double>.filled(n, 0);

  double g(double t, double c, double w, double a) =>
      a * math.exp(-math.pow(t - c, 2) / (2 * w * w));

  // Beat times.
  final beats = <double>[];
  var t = 0.35;
  while (t < seconds + 1) {
    beats.add(t);
    switch (rhythm) {
      case DemoRhythm.sinusTachy:
        t += 0.48 + rnd.nextDouble() * 0.02;
      case DemoRhythm.sinusBrady:
        t += 1.45 + rnd.nextDouble() * 0.04;
      case DemoRhythm.af:
        t += 0.42 + rnd.nextDouble() * 0.5;
      default:
        t += 0.85 + rnd.nextDouble() * 0.04;
    }
  }

  final hasP = rhythm != DemoRhythm.af;
  final ste = rhythm == DemoRhythm.stElevation;

  for (var i = 0; i < n; i++) {
    final x = i / fs;
    var v = 0.0;
    for (final b in beats) {
      final d = x - b;
      if (d < -0.4 || d > 0.6) continue;
      if (hasP) v += g(d, -0.17, 0.022, 0.13);
      v += g(d, -0.03, 0.008, -0.09); // Q
      v += g(d, 0.0, 0.011, ste ? 0.85 : 1.05); // R
      v += g(d, 0.032, 0.010, ste ? -0.05 : -0.22); // S
      if (ste) {
        // Raised ST segment merging into the T wave (illustrative only).
        final s = 1 / (1 + math.exp(-(d - 0.05) / 0.008));
        final e = 1 / (1 + math.exp((d - 0.30) / 0.03));
        v += 0.28 * s * e;
        v += g(d, 0.24, 0.05, 0.25);
      } else {
        v += g(d, 0.26, 0.048, 0.28); // T
      }
    }
    if (rhythm == DemoRhythm.af) {
      v += 0.045 * math.sin(2 * math.pi * 6.3 * x + 1.7 * math.sin(x)) +
          0.02 * (rnd.nextDouble() - 0.5);
    }
    if (rhythm == DemoRhythm.noisy) {
      v += 0.35 * math.sin(2 * math.pi * 0.3 * x) +
          0.18 * (rnd.nextDouble() - 0.5) +
          0.08 * math.sin(2 * math.pi * 50 * x);
      if (x > 3.2 && x < 4.6) v = 1.4; // clipped / missing part of the trace
    }
    out[i] = v + 0.008 * (rnd.nextDouble() - 0.5);
  }
  return out;
}

/// Samples of one lead in mV: read from a photo, or synthetic for a demo.
class EcgStrip {
  const EcgStrip(this.samples, this.fs, {this.isDemo = false});

  factory EcgStrip.demo(DemoRhythm rhythm, {double seconds = 10}) =>
      EcgStrip(synthEcg(rhythm, seconds: seconds), 250, isDemo: true);

  final List<double> samples;
  final int fs;
  final bool isDemo;

  double get seconds => samples.length / fs;
}

/// ECG paper with a trace drawn at 25 mm/s and 10 mm/mV.
class EcgPaper extends StatelessWidget {
  const EcgPaper({
    super.key,
    required this.strip,
    this.pxPerMm = 4,
    this.heightMm = 30,
    this.highlights = const [],
    this.leadLabel,
    this.traceColor = Tokens.ink,
    this.progress = 1,
  });

  final EcgStrip strip;
  final double pxPerMm;
  final double heightMm;

  /// Time ranges (seconds) to mark as "look here".
  final List<(double, double)> highlights;
  final String? leadLabel;
  final Color traceColor;

  /// 0..1: part of the trace already drawn (processing screen).
  final double progress;

  @override
  Widget build(BuildContext context) => SizedBox(
        width: strip.seconds * 25 * pxPerMm,
        height: heightMm * pxPerMm,
        child: CustomPaint(
          painter: _EcgPainter(
            strip: strip,
            pxPerMm: pxPerMm,
            highlights: highlights,
            leadLabel: leadLabel,
            traceColor: traceColor,
            progress: progress,
          ),
        ),
      );
}

void _paintHighlights(Canvas canvas, Size size, List<(double, double)> ranges, double pxPerSec, double bar) {
  for (final (a, b) in ranges) {
    final r = Rect.fromLTRB(a * pxPerSec, 0, b * pxPerSec, size.height);
    canvas.drawRect(r, Paint()..color = Tokens.reading.withValues(alpha: 0.10));
    canvas.drawRect(Rect.fromLTWH(r.left, 0, r.width, bar), Paint()..color = Tokens.reading);
    canvas.drawRect(Rect.fromLTWH(r.left, size.height - bar, r.width, bar), Paint()..color = Tokens.reading);
  }
}

Path _tracePath(EcgStrip strip, double pxPerSec, double pxPerMv, double base, double h, [double part = 1]) {
  final path = Path();
  final samples = strip.samples;
  final n = (samples.length * part).round();
  for (var i = 0; i < n; i++) {
    final x = i / strip.fs * pxPerSec;
    final y = (base - samples[i] * pxPerMv).clamp(1.0, h - 1);
    i == 0 ? path.moveTo(x, y) : path.lineTo(x, y);
  }
  return path;
}

class _EcgPainter extends CustomPainter {
  _EcgPainter({
    required this.strip,
    required this.pxPerMm,
    required this.highlights,
    required this.traceColor,
    required this.progress,
    this.leadLabel,
  });

  final EcgStrip strip;
  final double pxPerMm;
  final List<(double, double)> highlights;
  final Color traceColor;
  final double progress;
  final String? leadLabel;

  @override
  void paint(Canvas canvas, Size size) {
    canvas.drawRect(Offset.zero & size, Paint()..color = Tokens.paper);
    final minor = Paint()
      ..color = Tokens.gridMinor
      ..strokeWidth = 0.6;
    final major = Paint()
      ..color = Tokens.gridMajor
      ..strokeWidth = 1;
    for (var mm = 0; mm * pxPerMm <= size.width; mm++) {
      final x = mm * pxPerMm;
      canvas.drawLine(Offset(x, 0), Offset(x, size.height), mm % 5 == 0 ? major : minor);
    }
    for (var mm = 0; mm * pxPerMm <= size.height; mm++) {
      final y = mm * pxPerMm;
      canvas.drawLine(Offset(0, y), Offset(size.width, y), mm % 5 == 0 ? major : minor);
    }

    final pxPerSec = 25 * pxPerMm;
    _paintHighlights(canvas, size, highlights, pxPerSec, 4);
    final base = size.height * 0.62;
    canvas.drawPath(
        _tracePath(strip, pxPerSec, 10 * pxPerMm, base, size.height, progress),
        Paint()
          ..color = traceColor
          ..style = PaintingStyle.stroke
          ..strokeWidth = 2
          ..strokeJoin = StrokeJoin.round);
    if (progress > 0 && progress < 1) {
      final samples = strip.samples;
      final i = (samples.length * progress).round().clamp(1, samples.length) - 1;
      canvas.drawCircle(Offset(i / strip.fs * pxPerSec, base - samples[i] * 10 * pxPerMm), 5, Paint()..color = traceColor);
    }

    if (leadLabel != null) {
      final tp = TextPainter(
        text: TextSpan(text: leadLabel, style: AppType.print.copyWith(fontSize: 16)),
        textDirection: TextDirection.ltr,
      )..layout();
      tp.paint(canvas, const Offset(8, 8));
    }
  }

  @override
  bool shouldRepaint(covariant _EcgPainter old) =>
      old.strip.samples != strip.samples ||
      old.highlights != highlights ||
      old.progress != progress ||
      old.pxPerMm != pxPerMm ||
      old.traceColor != traceColor;
}

/// "Demo: synthetic ECG" or "Read from the photo": said next to every trace.
String traceSource(AppLocalizations l, EcgStrip s) => s.isDemo ? l.demoTrace : l.realTrace;

/// The result trace: a full-width strip that opens at the first marked place, and under it
/// the whole recording with a window that shows (and moves) the visible part.
class TraceViewer extends StatefulWidget {
  const TraceViewer({super.key, required this.strip, required this.highlights});
  final EcgStrip strip;
  final List<(double, double)> highlights;

  @override
  State<TraceViewer> createState() => _TraceViewerState();
}

class _TraceViewerState extends State<TraceViewer> {
  static const _pxPerMm = 4.2;
  double get _width => widget.strip.seconds * 25 * _pxPerMm;
  ScrollController? _scroll;

  @override
  void dispose() {
    _scroll?.dispose();
    super.dispose();
  }

  double _max(double view) => math.max(0, _width - view);

  /// Centre the first marked place, unless the mark covers the whole strip.
  double _start(double view) {
    if (widget.highlights.isEmpty) return 0;
    final (a, b) = widget.highlights.first;
    return ((a + b) / 2 / widget.strip.seconds * _width - view / 2).clamp(0, _max(view));
  }

  void _jump(double x, double view) =>
      _scroll!.jumpTo((x / view * _width - view / 2).clamp(0, _max(view)));

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final viewer = LayoutBuilder(builder: (context, box) {
      final view = box.maxWidth;
      _scroll ??= ScrollController(
          initialScrollOffset:
              widget.highlights.any((h) => h.$2 - h.$1 >= widget.strip.seconds) ? 0 : _start(view));
      return Semantics(
        image: true,
        label: '${l.ecgTrace}. ${traceSource(l, widget.strip)}',
        child: ExcludeSemantics(
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            // Flutter does not let a mouse drag a scroll view unless told so.
            ScrollConfiguration(
              behavior: ScrollConfiguration.of(context).copyWith(dragDevices: PointerDeviceKind.values.toSet()),
              child: SingleChildScrollView(
                controller: _scroll,
                scrollDirection: Axis.horizontal,
                child: EcgPaper(
                  strip: widget.strip,
                  pxPerMm: _pxPerMm,
                  heightMm: 34,
                  highlights: widget.highlights,
                  leadLabel: 'II',
                ),
              ),
            ),
            if (_max(view) > 0)
              GestureDetector(
                behavior: HitTestBehavior.opaque,
                onTapDown: (d) => _jump(d.localPosition.dx, view),
                onHorizontalDragUpdate: (d) => _jump(d.localPosition.dx, view),
                child: SizedBox(
                  height: Tokens.touchMin,
                  child: CustomPaint(
                    painter: _OverviewPainter(
                      strip: widget.strip,
                      highlights: widget.highlights,
                      scroll: _scroll!,
                      visible: view / _width,
                    ),
                  ),
                ),
              ),
          ]),
        ),
      );
    });
    // A window wider than the paper: the whole strip, centred.
    return Tokens.isWide(context)
        ? Center(child: ConstrainedBox(constraints: BoxConstraints(maxWidth: _width), child: viewer))
        : viewer;
  }
}

class _OverviewPainter extends CustomPainter {
  _OverviewPainter({required this.strip, required this.highlights, required this.scroll, required this.visible})
      : super(repaint: scroll);
  final EcgStrip strip;
  final List<(double, double)> highlights;
  final ScrollController scroll;
  final double visible;

  @override
  void paint(Canvas canvas, Size size) {
    canvas.drawRect(Offset.zero & size, Paint()..color = Tokens.band);
    final pxPerSec = size.width / strip.seconds;
    _paintHighlights(canvas, size, highlights, pxPerSec, 2);
    canvas.drawPath(
        _tracePath(strip, pxPerSec, size.height * 0.42, size.height * 0.66, size.height),
        Paint()
          ..color = Tokens.inkMuted
          ..style = PaintingStyle.stroke
          ..strokeWidth = 1);
    final at = scroll.hasClients ? scroll.offset : scroll.initialScrollOffset;
    final w = size.width * visible;
    final left = (at / (strip.seconds * 25 * _TraceViewerState._pxPerMm) * size.width).clamp(0.0, size.width - w);
    canvas.drawRRect(
        RRect.fromRectAndRadius(Rect.fromLTWH(left, 0, w, size.height).deflate(1.5), const Radius.circular(4)),
        Paint()
          ..color = Tokens.ink
          ..style = PaintingStyle.stroke
          ..strokeWidth = 2.5);
  }

  @override
  bool shouldRepaint(covariant _OverviewPainter old) =>
      old.strip.samples != strip.samples || old.visible != visible || old.highlights != highlights;
}

/// Full-screen trace with pinch zoom, for checking against the paper.
class TraceFullScreen extends StatelessWidget {
  const TraceFullScreen({super.key, required this.strip, required this.highlights});
  final EcgStrip strip;
  final List<(double, double)> highlights;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    return Scaffold(
      backgroundColor: Tokens.night,
      body: SafeArea(
        child: Column(children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(Tokens.s4, Tokens.s2, Tokens.s2, Tokens.s2),
            child: Row(children: [
              Expanded(
                child: Text('${l.ecgTrace} · ${traceSource(l, strip)}', style: AppType.strong.copyWith(color: Colors.white)),
              ),
              TextButton.icon(
                style: TextButton.styleFrom(foregroundColor: Colors.white),
                onPressed: () => Navigator.pop(context),
                icon: const Icon(Icons.close),
                label: Text(l.close),
              ),
            ]),
          ),
          Expanded(
            child: Semantics(
              image: true,
              label: l.ecgTrace,
              child: LayoutBuilder(
                builder: (context, box) => InteractiveViewer(
                  constrained: false,
                  minScale: 0.3,
                  maxScale: 4,
                  boundaryMargin: const EdgeInsets.all(Tokens.s7),
                  child: SizedBox(
                    height: box.maxHeight,
                    child: Center(
                      child: EcgPaper(
                          strip: strip, pxPerMm: 7, heightMm: 40, highlights: highlights, leadLabel: 'II'),
                    ),
                  ),
                ),
              ),
            ),
          ),
        ]),
      ),
    );
  }
}
