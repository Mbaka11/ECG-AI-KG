import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';

import '../models/ecg_case.dart';

/// Design tokens, v3. Every colour has one job:
///  - ink: structure, text and the button to press;
///  - reading (cobalt): what the app read from the paper, and nothing else;
///  - paper + grid: a real ECG surface, never decoration;
///  - red / amber / green / grey: a result, never anything else (a good photo is not green).
/// Contrast ratios are listed in docs/design/README.md.
class Tokens {
  // Structure.
  static const ink = Color(0xFF12202E);
  static const inkMuted = Color(0xFF4B5967);
  static const page = Colors.white;
  static const band = Color(0xFFEEF2F6); // grouped areas, footers
  static const outline = Color(0xFFD3DBE3); // hairlines (decorative)
  static const control = Color(0xFF76838F); // borders of controls: ≥ 3:1 on page and band
  static const disabled = Color(0xFFDDE3E9);

  // What the app read from the paper.
  static const reading = Color(0xFF1F4FD8);
  static const readingSoft = Color(0xFFE8EEFE);

  // Dark capture surfaces.
  static const night = Color(0xFF0B141C);
  static const nightRaised = Color(0xFF1A2733);
  static const nightMuted = Color(0xFFB4C0CB);
  static const nightReading = Color(0xFF8FB0FF);

  // ECG paper.
  static const paper = Color(0xFFFFF6F5);
  static const gridMinor = Color(0xFFF7D3D0);
  static const gridMajor = Color(0xFFEBA9A5);

  // Warnings that are not an urgency level: photo quality, research notice.
  static const caution = Color(0xFF8A5A00);
  static const cautionSoft = Color(0xFFFFF6E0);

  // Spacing scale (dp).
  static const s1 = 4.0;
  static const s2 = 8.0;
  static const s3 = 12.0;
  static const s4 = 16.0;
  static const s5 = 24.0;
  static const s6 = 32.0;
  static const s7 = 48.0;

  /// Content never gets wider than this (tablets, web).
  static const maxContent = 640.0;

  /// A single button never gets wider than this on a wide window.
  static const maxButton = 360.0;

  static const radiusSmall = 6.0; // tags, urgency marks
  static const radius = 10.0; // buttons, notices, panels

  static const touch = 56.0; // primary buttons
  static const touchMin = 48.0; // everything else

  // Motion.
  static const fast = Duration(milliseconds: 160);
  static const base = Duration(milliseconds: 280);
  static const curve = Curves.easeOutCubic;

  /// Reduced motion means no motion, not slower motion.
  static Duration motion(BuildContext context, Duration d) =>
      MediaQuery.disableAnimationsOf(context) ? Duration.zero : d;

  /// Side gutters that also keep the content column readable on wide screens.
  static double gutter(BuildContext context) {
    final w = MediaQuery.sizeOf(context).width;
    return w > maxContent + 2 * s4 ? (w - maxContent) / 2 : s4;
  }

  /// Mouse, keyboard and files instead of a camera. An iPad does not count: Flutter reports it as iOS.
  static bool isComputer(BuildContext context) =>
      const {TargetPlatform.windows, TargetPlatform.macOS, TargetPlatform.linux}.contains(defaultTargetPlatform) &&
      MediaQuery.sizeOf(context).width >= 600;

  /// A tablet or a computer window wider than the content column. Never a phone, not even held sideways.
  static bool isWide(BuildContext context) =>
      gutter(context) > s4 && (isComputer(context) || MediaQuery.sizeOf(context).shortestSide >= 600);

  static UrgencyStyle urgency(Urgency u) => switch (u) {
        Urgency.red => const UrgencyStyle(
            bg: Color(0xFFB3261E), fg: Colors.white, onSoft: Color(0xFF8C1D18)),
        Urgency.amber => const UrgencyStyle(
            bg: Color(0xFFFFC107), fg: Color(0xFF1F1F1F), onSoft: Color(0xFF6B4700)),
        Urgency.green => const UrgencyStyle(
            bg: Color(0xFF1B6E3C), fg: Colors.white, onSoft: Color(0xFF14532D)),
        // Grey is outlined (dashed), not filled: "no result" must not look like a result colour.
        Urgency.grey => const UrgencyStyle(
            bg: Color(0xFFECEEF1), fg: Color(0xFF3C4043), onSoft: Color(0xFF3C4043),
            border: Color(0xFF5F6368)),
      };
}

class UrgencyStyle {
  const UrgencyStyle({required this.bg, required this.fg, required this.onSoft, this.border});
  final Color bg;
  final Color fg;

  /// Text colour of the level on the white page.
  final Color onSoft;

  /// Only grey has a border: it is outlined instead of filled.
  final Color? border;
}

/// Type scale. One family (Noto Sans, bundled); its width axis gives a condensed voice for
/// headlines and numbers, which also lets long Russian and Kyrgyz words fit in large type.
class AppType {
  static const family = 'NotoSans';
  static const _condensed = [FontVariation('wdth', 78)];
  static const _semi = [FontVariation('wdth', 88)];

  /// The urgency word.
  static const display = TextStyle(
      fontFamily: family, fontVariations: _condensed, fontSize: 34, height: 1.1,
      fontWeight: FontWeight.w800, letterSpacing: -0.2, color: Tokens.ink);

  /// Screen titles.
  static const title = TextStyle(
      fontFamily: family, fontVariations: _condensed, fontSize: 28, height: 1.15,
      fontWeight: FontWeight.w800, letterSpacing: -0.1, color: Tokens.ink);

  /// Section headings.
  static const heading = TextStyle(
      fontFamily: family, fontVariations: _semi, fontSize: 20, height: 1.25,
      fontWeight: FontWeight.w700, letterSpacing: 0, color: Tokens.ink);

  /// Large readings: heart rate, step numbers.
  static const number = TextStyle(
      fontFamily: family, fontVariations: _condensed, fontSize: 40, height: 1,
      fontWeight: FontWeight.w700, letterSpacing: -0.5, color: Tokens.ink,
      fontFeatures: [FontFeature.tabularFigures()]);

  static const lead = TextStyle(
      fontFamily: family, fontSize: 18, height: 1.35, fontWeight: FontWeight.w600, letterSpacing: 0, color: Tokens.ink);
  static const body = TextStyle(
      fontFamily: family, fontSize: 16, height: 1.4, fontWeight: FontWeight.w400, letterSpacing: 0, color: Tokens.ink);
  static const strong = TextStyle(
      fontFamily: family, fontSize: 16, height: 1.35, fontWeight: FontWeight.w600, letterSpacing: 0, color: Tokens.ink);
  static const button = TextStyle(
      fontFamily: family, fontVariations: _semi, fontSize: 18, height: 1.2, fontWeight: FontWeight.w700, letterSpacing: 0);
  static const small = TextStyle(
      fontFamily: family, fontSize: 14, height: 1.35, fontWeight: FontWeight.w400, letterSpacing: 0, color: Tokens.inkMuted);

  /// Printed on the ECG paper and next to values.
  static const print = TextStyle(
      fontFamily: family, fontVariations: _condensed, fontSize: 13, height: 1.2,
      fontWeight: FontWeight.w600, letterSpacing: 0.1, color: Tokens.ink);
}
