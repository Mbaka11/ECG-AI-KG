import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../l10n/app_localizations.dart';
import '../state/app_state.dart';
import '../theme/tokens.dart';

String langOf(WidgetRef ref) => ref.watch(settingsProvider).lang;

/// True when two labels side by side would break inside a Russian or Kyrgyz word.
bool isTight(BuildContext context) {
  final mq = MediaQuery.of(context);
  return mq.size.width / mq.textScaler.scale(1) < 370;
}

/// True when the screen is too short to pin buttons as well as the disclaimer.
bool isShort(BuildContext context) {
  final mq = MediaQuery.of(context);
  return mq.size.height / mq.textScaler.scale(1) < 620;
}

/// Text that never breaks inside a word: it uses the largest of [sizes] whose longest word
/// fits on one line. The system font scale still applies to every size.
class FitWords extends StatelessWidget {
  const FitWords(this.text, {super.key, required this.style, required this.sizes, this.textAlign});
  final String text;
  final TextStyle style;
  final List<double> sizes;
  final TextAlign? textAlign;

  @override
  Widget build(BuildContext context) => LayoutBuilder(builder: (context, box) {
        final scaler = MediaQuery.textScalerOf(context);
        final size = sizes.firstWhere((s) {
          final p = TextPainter(
            text: TextSpan(text: text, style: style.copyWith(fontSize: s)),
            textDirection: TextDirection.ltr,
            textScaler: scaler,
          )..layout();
          final fits = p.minIntrinsicWidth <= box.maxWidth;
          p.dispose();
          return fits;
        }, orElse: () => sizes.last);
        return Text(text, textAlign: textAlign, style: style.copyWith(fontSize: size));
      });
}

/// Heading of a section. Plain text: the hierarchy comes from size and space, not icons.
class SectionTitle extends StatelessWidget {
  const SectionTitle(this.text, {super.key, this.trailing, this.top = Tokens.s6});
  final String text;
  final Widget? trailing;
  final double top;

  @override
  Widget build(BuildContext context) => Padding(
        padding: EdgeInsets.only(top: top, bottom: Tokens.s2),
        child: Row(children: [
          Expanded(child: Semantics(header: true, child: Text(text, style: AppType.heading))),
          ?trailing,
        ]),
      );
}

/// Fixed disclaimer (D2) shown on every result, optionally with the main action under it.
class DisclaimerBar extends StatelessWidget {
  const DisclaimerBar({super.key, this.actions});
  final Widget? actions;

  @override
  Widget build(BuildContext context) {
    final g = Tokens.gutter(context);
    return Container(
      width: double.infinity,
      decoration: const BoxDecoration(
        color: Tokens.band,
        border: Border(top: BorderSide(color: Tokens.outline)),
      ),
      padding: EdgeInsets.fromLTRB(g, Tokens.s2 + 2, g, Tokens.s3),
      child: SafeArea(
        top: false,
        child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Text(AppLocalizations.of(context).disclaimerResult, style: AppType.small.copyWith(color: Tokens.ink)),
          if (actions != null) ...[const SizedBox(height: Tokens.s3), actions!],
        ]),
      ),
    );
  }
}

/// Notice on a tinted panel. [tone] colours the icon; the text stays dark.
class NoticeBox extends StatelessWidget {
  const NoticeBox({
    super.key,
    required this.text,
    this.icon = Icons.info_outline,
    this.tone = Tokens.inkMuted,
    this.fill = Tokens.band,
    this.strong = false,
    this.action,
  });

  /// Photo quality, research prototype, draft translation.
  const NoticeBox.caution({
    super.key,
    required this.text,
    this.icon = Icons.warning_amber_rounded,
    this.strong = false,
    this.action,
  })  : tone = Tokens.caution,
        fill = Tokens.cautionSoft;

  final String text;
  final IconData icon;
  final Color tone;
  final Color fill;

  /// Mandatory or safety notices: outlined and semibold.
  final bool strong;
  final Widget? action;

  @override
  Widget build(BuildContext context) => Container(
        width: double.infinity,
        padding: const EdgeInsets.all(Tokens.s3 + 2),
        decoration: BoxDecoration(
          color: fill,
          borderRadius: BorderRadius.circular(Tokens.radius),
          border: strong ? Border.all(color: tone, width: 1.5) : null,
        ),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            ExcludeSemantics(child: Icon(icon, color: tone, size: 24)),
            const SizedBox(width: Tokens.s3),
            Expanded(child: Text(text, style: strong ? AppType.strong : AppType.body)),
          ]),
          ?action,
        ]),
      );
}

class EmptyState extends StatelessWidget {
  const EmptyState({super.key, required this.text});
  final String text;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.symmetric(vertical: Tokens.s5),
        child: Text(text, style: AppType.body.copyWith(color: Tokens.inkMuted)),
      );
}

/// One choice out of a few, as equal cells. The chosen cell is filled with ink, so the state
/// does not depend on a tint. Tapping it again clears it when [onClear] is set.
class OptionBar<T> extends StatelessWidget {
  const OptionBar({
    super.key,
    required this.options,
    required this.selected,
    required this.onSelected,
    this.onClear,
    this.dark = false,
  });
  final List<(T, String)> options;
  final T? selected;
  final ValueChanged<T> onSelected;
  final VoidCallback? onClear;
  final bool dark;

  @override
  Widget build(BuildContext context) {
    final line = dark ? Tokens.nightMuted : Tokens.control;
    final shape = BorderRadius.circular(Tokens.radius);
    return DecoratedBox(
      position: DecorationPosition.foreground,
      decoration: BoxDecoration(border: Border.all(color: line, width: 1.5), borderRadius: shape),
      child: ClipRRect(
        borderRadius: shape,
        child: IntrinsicHeight(
        child: Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          for (final (i, (value, label)) in options.indexed) ...[
            if (i > 0) VerticalDivider(width: 1.5, thickness: 1.5, color: line),
            Expanded(child: _cell(context, value, label)),
          ],
        ]),
        ),
      ),
    );
  }

  Widget _cell(BuildContext context, T value, String label) {
    final on = value == selected;
    final (fill, text) = switch ((on, dark)) {
      (true, false) => (Tokens.ink, Colors.white),
      (true, true) => (Colors.white, Tokens.ink),
      (false, false) => (Tokens.page, Tokens.ink),
      (false, true) => (Tokens.night, Colors.white),
    };
    return Semantics(
      button: true,
      inMutuallyExclusiveGroup: true,
      selected: on,
      child: Material(
        color: fill,
        child: InkWell(
          onTap: () => on && onClear != null ? onClear!() : onSelected(value),
          child: ConstrainedBox(
            constraints: const BoxConstraints(minHeight: Tokens.touch - 4),
            child: Center(
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: Tokens.s1, vertical: Tokens.s2),
                child: Text(label,
                    textAlign: TextAlign.center,
                    style: (isTight(context) ? AppType.print : AppType.button).copyWith(fontSize: 16, color: text)),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// A large on/off tile with a check box.
class CheckTile extends StatelessWidget {
  const CheckTile({super.key, required this.label, required this.value, required this.onChanged});
  final String label;
  final bool value;
  final ValueChanged<bool> onChanged;

  @override
  Widget build(BuildContext context) => Semantics(
        checked: value,
        child: Material(
          color: value ? Tokens.ink : Tokens.page,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(Tokens.radius),
            side: BorderSide(color: value ? Tokens.ink : Tokens.control, width: 1.5),
          ),
          clipBehavior: Clip.antiAlias,
          child: InkWell(
            onTap: () => onChanged(!value),
            child: ConstrainedBox(
              constraints: const BoxConstraints(minHeight: Tokens.touch),
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: Tokens.s3, vertical: Tokens.s2),
                child: Row(children: [
                  Icon(value ? Icons.check_box : Icons.check_box_outline_blank,
                      color: value ? Colors.white : Tokens.inkMuted),
                  const SizedBox(width: Tokens.s2),
                  Expanded(
                      child: Text(label,
                          style: AppType.strong.copyWith(color: value ? Colors.white : Tokens.ink))),
                ]),
              ),
            ),
          ),
        ),
      );
}

/// A row that opens something: icon, label, chevron.
class NavRow extends StatelessWidget {
  const NavRow({super.key, required this.icon, required this.label, required this.onTap});
  final IconData icon;
  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => Semantics(
        button: true,
        child: InkWell(
          onTap: onTap,
          child: ConstrainedBox(
            constraints: const BoxConstraints(minHeight: Tokens.touch + 4),
            child: Row(children: [
              Icon(icon, color: Tokens.ink, size: 26),
              const SizedBox(width: Tokens.s4),
              Expanded(child: Text(label, style: AppType.strong)),
              const Icon(Icons.chevron_right, color: Tokens.inkMuted),
            ]),
          ),
        ),
      );
}

/// Label and value, aligned like a printed table.
class ValueRow extends StatelessWidget {
  const ValueRow(this.label, this.value, {super.key, this.warn = false});
  final String label;
  final String value;
  final bool warn;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.symmetric(vertical: Tokens.s2 + 2),
        child: Row(children: [
          Expanded(child: Text(label, style: AppType.body.copyWith(color: Tokens.inkMuted))),
          const SizedBox(width: Tokens.s3),
          Expanded(
            child: Text(value,
                textAlign: TextAlign.end,
                style: AppType.heading.copyWith(fontSize: 18, color: warn ? Tokens.caution : Tokens.ink)),
          ),
          if (warn) ...[
            const SizedBox(width: Tokens.s1),
            const Icon(Icons.warning_amber_rounded, size: 20, color: Tokens.caution),
          ],
        ]),
      );
}

/// App mark: one heartbeat on an ink square. Drawn in code, so no image asset.
/// tool/gen_icons.py draws the same shape for the launcher and web icons.
class AppMark extends StatelessWidget {
  const AppMark({super.key, this.size = 48});
  final double size;

  @override
  Widget build(BuildContext context) => SizedBox.square(
        dimension: size,
        child: const CustomPaint(painter: _AppMarkPainter()),
      );
}

/// The heartbeat polyline of the app mark, in unit coordinates (0..1).
const appMarkBeat = [
  (0.14, 0.56), (0.31, 0.56), (0.36, 0.48), (0.41, 0.56), (0.45, 0.56), (0.50, 0.22),
  (0.56, 0.76), (0.60, 0.56), (0.66, 0.56), (0.72, 0.44), (0.78, 0.56), (0.86, 0.56),
];

class _AppMarkPainter extends CustomPainter {
  const _AppMarkPainter();

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final r = RRect.fromRectAndRadius(Offset.zero & size, Radius.circular(w * 0.2));
    canvas.drawRRect(r, Paint()..color = Tokens.ink);
    final p = Path()..moveTo(appMarkBeat.first.$1 * w, appMarkBeat.first.$2 * w);
    for (final (x, y) in appMarkBeat.skip(1)) {
      p.lineTo(x * w, y * w);
    }
    canvas.drawPath(
        p,
        Paint()
          ..color = Colors.white
          ..style = PaintingStyle.stroke
          ..strokeWidth = w * 0.075
          ..strokeCap = StrokeCap.round
          ..strokeJoin = StrokeJoin.round);
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

/// "ECG-AI KG" wordmark next to the app mark.
class Wordmark extends StatelessWidget {
  const Wordmark({super.key, this.markSize = 40});
  final double markSize;

  @override
  Widget build(BuildContext context) => Row(mainAxisSize: MainAxisSize.min, children: [
        AppMark(size: markSize),
        SizedBox(width: markSize * 0.27),
        Text('ECG-AI KG', style: AppType.heading.copyWith(fontSize: markSize * 0.58)),
      ]);
}

/// Top of every capture step: back, screen title, "Step n of 4" and a segmented bar.
/// Not an AppBar, because its height has to follow the system font size.
class FlowHeader extends StatelessWidget {
  const FlowHeader({super.key, required this.title, this.step, this.dark = false, this.trailing});
  final String title;
  final int? step;
  final bool dark;
  final Widget? trailing;

  static const total = 4;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final fg = dark ? Colors.white : Tokens.ink;
    return SafeArea(
      bottom: false,
      child: Padding(
        // On a wide window the header lines up with the content column; the arrow hangs to its left.
        padding: Tokens.isWide(context)
            ? EdgeInsets.fromLTRB(
                (Tokens.gutter(context) - Tokens.touchMin - Tokens.s1).clamp(Tokens.s1, double.infinity),
                Tokens.s2, Tokens.gutter(context), Tokens.s2)
            : const EdgeInsets.fromLTRB(Tokens.s1, Tokens.s2, Tokens.s4, Tokens.s2),
        child: Column(children: [
          Row(children: [
            IconButton(
              constraints: const BoxConstraints(minWidth: Tokens.touchMin, minHeight: Tokens.touchMin),
              icon: Icon(Icons.arrow_back, color: fg),
              tooltip: MaterialLocalizations.of(context).backButtonTooltip,
              onPressed: () => Navigator.maybePop(context),
            ),
            const SizedBox(width: Tokens.s1),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                if (step != null)
                  Text(l.stepOf(step!, total),
                      style: AppType.small.copyWith(color: dark ? Tokens.nightMuted : Tokens.inkMuted)),
                Semantics(
                    header: true,
                    child: FitWords(title, style: AppType.title.copyWith(color: fg), sizes: const [24, 20, 17])),
              ]),
            ),
            ?trailing,
          ]),
          if (step != null) ...[
            const SizedBox(height: Tokens.s2),
            ExcludeSemantics(
              child: Padding(
                padding: const EdgeInsets.only(left: Tokens.s3),
                child: Row(children: [
                  for (var i = 1; i <= total; i++) ...[
                    if (i > 1) const SizedBox(width: Tokens.s1),
                    Expanded(
                      child: ColoredBox(
                        color: i <= step! ? fg : (dark ? Tokens.nightRaised : Tokens.outline),
                        child: const SizedBox(height: 4),
                      ),
                    ),
                  ],
                ]),
              ),
            ),
          ],
        ]),
      ),
    );
  }
}

/// Bottom area with the main action of a screen, always within thumb reach.
class BottomActions extends StatelessWidget {
  const BottomActions({super.key, required this.child, this.dark = false});
  final Widget child;
  final bool dark;

  @override
  Widget build(BuildContext context) {
    final g = Tokens.gutter(context);
    return ColoredBox(
      color: dark ? Tokens.night : Tokens.page,
      child: SafeArea(
        top: false,
        child: Padding(padding: EdgeInsets.fromLTRB(g, Tokens.s2, g, Tokens.s4),
            child: child is ButtonStyleButton ? SingleAction(child) : child),
      ),
    );
  }
}

/// One button alone: as wide as the column on a phone, a normal button on a wide window.
class SingleAction extends StatelessWidget {
  const SingleAction(this.child, {super.key});
  final Widget child;

  @override
  Widget build(BuildContext context) => Tokens.isWide(context)
      ? Center(
          heightFactor: 1,
          child: ConstrainedBox(constraints: const BoxConstraints(maxWidth: Tokens.maxButton), child: child),
        )
      : child;
}

/// Two buttons side by side; stacked (primary on top) when the screen is narrow or the
/// system font is large, so Russian/Kyrgyz labels never break inside a word.
class ActionPair extends StatelessWidget {
  const ActionPair({super.key, required this.secondary, required this.primary});
  final Widget secondary;
  final Widget primary;

  @override
  Widget build(BuildContext context) {
    if (isTight(context)) {
      return Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        primary,
        const SizedBox(height: Tokens.s2),
        secondary,
      ]);
    }
    return Row(children: [
      Expanded(child: secondary),
      const SizedBox(width: Tokens.s3),
      Expanded(child: primary),
    ]);
  }
}
