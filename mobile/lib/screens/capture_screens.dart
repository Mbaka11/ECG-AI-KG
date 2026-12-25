import 'dart:ui' as ui;

import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:image_picker/image_picker.dart';

import '../capture/demo_photo.dart';
import '../capture/page_detector.dart';
import '../capture/page_quad.dart';
import '../capture/photo_view.dart';
import '../data/demo_cases.dart';
import '../l10n/app_localizations.dart';
import '../models/ecg_case.dart';
import '../state/app_state.dart';
import '../theme/tokens.dart';
import '../widgets/common.dart';

/// The photo of the current draft: the user's own, or the drawn demo sheet.
final photoProvider = FutureProvider.autoDispose<ui.Image>((ref) async {
  final bytes = ref.watch(draftProvider.select((d) => d.photo));
  final scenario = ref.watch(draftProvider.select((d) => d.scenario));
  if (bytes == null) return DemoPhoto.image(scenario);
  // Decoded below full size to stay within the memory of low-end phones.
  final codec = await ui.instantiateImageCodec(bytes, targetWidth: 2000, allowUpscaling: false);
  return (await codec.getNextFrame()).image;
});

final detectionProvider = FutureProvider.autoDispose<PageDetection>((ref) async {
  final photo = await ref.watch(photoProvider.future);
  final own = ref.watch(draftProvider.select((d) => d.photo)) != null;
  final scenario = ref.watch(draftProvider.select((d) => d.scenario));
  return ref.watch(pageDetectorProvider).detect(photo, demo: own ? null : scenario);
});

/// System camera or gallery, then the crop step.
Future<void> pickPhoto(BuildContext context, WidgetRef ref, ImageSource source) async {
  final draft = ref.read(draftProvider.notifier);
  final file = await ImagePicker().pickImage(source: source, maxWidth: 3000);
  if (file == null) return;
  draft.setPhoto(await file.readAsBytes());
  if (context.mounted) context.push('/new/crop');
}

/// Back to the camera with the same patient data, whatever screens are open.
void retakePhoto(BuildContext context, WidgetRef ref) {
  ref.read(draftProvider.notifier).retake();
  context.go('/home');
  context.push('/new/camera');
}

/// Before the first photo, and under "How to take a photo": one picture of a good photo with
/// four numbers, and the four rules next to the same numbers.
class CaptureGuideScreen extends ConsumerWidget {
  const CaptureGuideScreen({super.key, this.fromCamera = false});
  final bool fromCamera;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final g = Tokens.gutter(context);
    final tips = [
      (l.tipFlat, l.tipFlatSub),
      (l.tipDark, l.tipDarkSub),
      (l.tipCorners, l.tipCornersSub),
      (l.tipLight, l.tipLightSub),
    ];
    return Scaffold(
      body: Column(children: [
        FlowHeader(title: l.guideTitle),
        Expanded(
          child: ListView(padding: EdgeInsets.zero, children: [
            const _GuidePicture(),
            Padding(
              padding: EdgeInsets.fromLTRB(g, Tokens.s2, g, Tokens.s4),
              child: Column(children: [
                for (final (i, (title, sub)) in tips.indexed)
                  Padding(
                    padding: const EdgeInsets.symmetric(vertical: Tokens.s2 + 2),
                    child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      _Number(i + 1),
                      const SizedBox(width: Tokens.s3),
                      Expanded(
                        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                          Text(title, style: AppType.lead),
                          Text(sub, style: AppType.body.copyWith(color: Tokens.inkMuted)),
                        ]),
                      ),
                    ]),
                  ),
                const SizedBox(height: Tokens.s2),
                // Said before the photo is taken, not only on the patient screen.
                NoticeBox(text: l.noNameNote, icon: Icons.lock_outline),
              ]),
            ),
          ]),
        ),
      ]),
      bottomNavigationBar: BottomActions(
        child: FilledButton.icon(
          icon: const Icon(Icons.photo_camera_outlined),
          onPressed: () {
            ref.read(settingsProvider.notifier).markGuideSeen();
            fromCamera && context.canPop() ? context.pop() : context.pushReplacement('/new/camera');
          },
          label: Text(l.openCamera),
        ),
      ),
    );
  }
}

class _Number extends StatelessWidget {
  const _Number(this.n);
  final int n;

  @override
  Widget build(BuildContext context) => Container(
        width: 32,
        height: 32,
        alignment: Alignment.center,
        decoration: BoxDecoration(
          color: Tokens.ink,
          shape: BoxShape.circle,
          border: Border.all(color: Colors.white, width: 2),
        ),
        // Inside a fixed badge; the number repeats the reading order, so it need not scale.
        child: Text('$n', textScaler: TextScaler.noScaling, style: AppType.print.copyWith(fontSize: 16, color: Colors.white)),
      );
}

class _GuidePicture extends StatelessWidget {
  const _GuidePicture();

  @override
  Widget build(BuildContext context) => ExcludeSemantics(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxHeight: 340),
          child: AspectRatio(
            aspectRatio: 1.42,
            child: Stack(fit: StackFit.expand, children: [
              CustomPaint(
                foregroundPainter: const CornerMarksPainter(color: Colors.white, inset: 10, length: 28, width: 4),
                child: RawImage(image: DemoPhoto.image(Scenario.green), fit: BoxFit.cover),
              ),
              const Align(alignment: Alignment(0, 0.1), child: _Number(1)),
              const Align(alignment: Alignment(0, 0.93), child: _Number(2)),
              const Align(alignment: Alignment(0.86, -0.78), child: _Number(3)),
              const Align(alignment: Alignment(-0.3, -0.93), child: _Number(4)),
            ]),
          ),
        ),
      );
}

/// Corner marks of the viewfinder.
class CornerMarksPainter extends CustomPainter {
  const CornerMarksPainter({required this.color, required this.inset, required this.length, required this.width});
  final Color color;
  final double inset, length, width;

  @override
  void paint(Canvas canvas, Size size) {
    final p = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = width
      ..strokeCap = StrokeCap.square;
    final r = (Offset.zero & size).deflate(inset);
    for (final (c, dx, dy) in [
      (r.topLeft, 1.0, 1.0),
      (r.topRight, -1.0, 1.0),
      (r.bottomLeft, 1.0, -1.0),
      (r.bottomRight, -1.0, -1.0),
    ]) {
      canvas.drawLine(c, c + Offset(dx * length, 0), p);
      canvas.drawLine(c, c + Offset(0, dy * length), p);
    }
  }

  @override
  bool shouldRepaint(covariant CornerMarksPainter old) => old.color != color;
}

/// Step 1: simulated camera (the prototype has no live camera), or the phone camera / gallery.
class CameraScreen extends ConsumerWidget {
  const CameraScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final scenario = ref.watch(draftProvider).scenario;

    final view = Center(
      child: AspectRatio(
        aspectRatio: 4 / 3,
        child: Semantics(
          image: true,
          label: SamplePicker.name(l, scenario),
          child: CustomPaint(
            foregroundPainter: const CornerMarksPainter(color: Colors.white, inset: 12, length: 32, width: 5),
            child: RawImage(image: DemoPhoto.image(scenario), fit: BoxFit.cover),
          ),
        ),
      ),
    );
    final hints = Padding(
      padding: const EdgeInsets.all(Tokens.s4),
      child: Column(mainAxisSize: MainAxisSize.min, children: [
        Text(l.cameraHint, textAlign: TextAlign.center, style: AppType.lead.copyWith(color: Colors.white)),
        const SizedBox(height: Tokens.s2),
        // The guide shows the same three points; a short screen keeps the shutter in reach.
        if (!isShort(context)) Wrap(alignment: WrapAlignment.center, spacing: Tokens.s4, runSpacing: Tokens.s1, children: [
          for (final (icon, text) in [
            (Icons.layers_clear_outlined, l.hintFlat),
            (Icons.contrast, l.hintDark),
            (Icons.crop_landscape, l.hintSideways),
          ])
            Row(mainAxisSize: MainAxisSize.min, children: [
              Icon(icon, size: 20, color: Tokens.nightMuted),
              const SizedBox(width: Tokens.s1 + 2),
              Text(text, style: AppType.body.copyWith(color: Tokens.nightMuted)),
            ]),
        ]),
      ]),
    );
    final shutter = Semantics(
      button: true,
      label: l.takePhoto,
      child: InkWell(
        customBorder: const CircleBorder(),
        onTap: () {
          HapticFeedback.mediumImpact();
          ref.read(draftProvider.notifier).setPhoto(null);
          context.push('/new/crop');
        },
        child: Container(
          width: 84,
          height: 84,
          padding: const EdgeInsets.all(5),
          decoration: BoxDecoration(shape: BoxShape.circle, border: Border.all(color: Colors.white, width: 5)),
          child: const DecoratedBox(decoration: BoxDecoration(color: Colors.white, shape: BoxShape.circle)),
        ),
      ),
    );
    final gallery = _CameraAction(
        icon: Icons.photo_library_outlined, label: l.gallery, onTap: () => pickPhoto(context, ref, ImageSource.gallery));
    final phone = _CameraAction(
        icon: Icons.photo_camera_outlined, label: l.usePhoneCamera, onTap: () => pickPhoto(context, ref, ImageSource.camera));

    return Scaffold(
      backgroundColor: Tokens.night,
      body: Column(children: [
        FlowHeader(
          title: l.takePhoto,
          step: 1,
          dark: true,
          trailing: IconButton(
            tooltip: l.howToPhoto,
            constraints: const BoxConstraints(minWidth: Tokens.touchMin, minHeight: Tokens.touchMin),
            icon: const Icon(Icons.help_outline, color: Colors.white),
            onPressed: () => context.push('/new/guide?from=camera'),
          ),
        ),
        Expanded(
          child: SafeArea(
            top: false,
            child: LayoutBuilder(builder: (context, box) {
              // Phone held sideways, as the guide asks: controls move to the right edge.
              if (box.maxWidth > box.maxHeight) {
                return Row(children: [
                  Expanded(child: view),
                  SizedBox(
                    width: 200,
                    child: Center(
                      child: SingleChildScrollView(
                        child: Column(children: [const SamplePicker(dark: true), phone, shutter, gallery]),
                      ),
                    ),
                  ),
                ]);
              }
              return Column(children: [
                const Padding(
                  padding: EdgeInsets.symmetric(vertical: Tokens.s1),
                  child: SamplePicker(dark: true),
                ),
                // Only the picture and the hint scroll; the shutter never leaves the screen.
                Expanded(
                  child: Center(child: SingleChildScrollView(child: Column(children: [view, hints]))),
                ),
                Padding(
                  padding: const EdgeInsets.fromLTRB(Tokens.s2, Tokens.s1, Tokens.s2, Tokens.s4),
                  child: Row(children: [
                    Expanded(child: gallery),
                    shutter,
                    Expanded(child: phone),
                  ]),
                ),
              ]);
            }),
          ),
        ),
      ]),
    );
  }
}

class _CameraAction extends StatelessWidget {
  const _CameraAction({required this.icon, required this.label, required this.onTap});
  final IconData icon;
  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => Semantics(
        button: true,
        child: InkWell(
          borderRadius: BorderRadius.circular(Tokens.radius),
          onTap: onTap,
          child: ConstrainedBox(
            constraints: const BoxConstraints(minHeight: Tokens.touch),
            child: Padding(
              padding: const EdgeInsets.all(Tokens.s2),
              child: Column(mainAxisSize: MainAxisSize.min, children: [
                Icon(icon, color: Colors.white, size: 28),
                const SizedBox(height: Tokens.s1),
                Text(label, textAlign: TextAlign.center, style: AppType.print.copyWith(fontSize: 15, color: Colors.white)),
              ]),
            ),
          ),
        ),
      );
}

/// Demo only: picks which canned scenario the "analysis" returns.
class SamplePicker extends ConsumerWidget {
  const SamplePicker({super.key, this.dark = false});
  final bool dark;

  static String name(AppLocalizations l, Scenario s) => switch (s) {
        Scenario.red => l.sampleSt,
        Scenario.amber => l.sampleAf,
        Scenario.green => l.sampleSinus,
        Scenario.grey => l.samplePoor,
      };

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final scenario = ref.watch(draftProvider).scenario;
    final fg = dark ? Colors.white : Tokens.ink;
    return MenuAnchor(
      menuChildren: [
        for (final s in Scenario.values)
          MenuItemButton(
            style: MenuItemButton.styleFrom(
                minimumSize: const Size(0, Tokens.touchMin), textStyle: AppType.strong, foregroundColor: Tokens.ink),
            leadingIcon: Icon(s == scenario ? Icons.check : null),
            onPressed: () => ref.read(draftProvider.notifier).setScenario(s),
            child: Text(name(l, s)),
          ),
      ],
      builder: (context, menu, _) => OutlinedButton.icon(
        style: OutlinedButton.styleFrom(
          minimumSize: const Size(0, Tokens.touchMin),
          backgroundColor: Colors.transparent,
          foregroundColor: fg,
          textStyle: AppType.strong,
          side: BorderSide(color: dark ? Tokens.nightMuted : Tokens.control),
        ),
        onPressed: () => menu.isOpen ? menu.close() : menu.open(),
        icon: const Icon(Icons.science_outlined, size: 20),
        label: Row(mainAxisSize: MainAxisSize.min, children: [
          Flexible(child: Text(name(l, scenario))),
          const Icon(Icons.arrow_drop_down),
        ]),
      ),
    );
  }
}

/// Step 2: crop to the ECG grid. Uncropped photos are almost never readable (4 % of leads
/// against 79 % after cropping, photo test of 2026-12-24), so this step cannot be skipped.
class CropScreen extends ConsumerWidget {
  const CropScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final photo = ref.watch(photoProvider);
    final found = ref.watch(detectionProvider).value;
    final quad = ref.watch(draftProvider).quad ?? found?.quad;
    final image = photo.value;
    final usable = quad?.isUsable ?? false;
    final small = AppType.small.copyWith(color: Tokens.nightMuted);

    return Scaffold(
      backgroundColor: Tokens.night,
      body: Column(children: [
        FlowHeader(
          title: l.cropTitle,
          step: 2,
          dark: true,
        ),
        Expanded(
          child: photo.hasError
              ? Padding(
                  padding: const EdgeInsets.all(Tokens.s4),
                  child: Align(
                      alignment: Alignment.topCenter, child: NoticeBox.caution(text: l.photoUnreadable, strong: true)),
                )
              : image == null || quad == null
                  ? const SizedBox.shrink()
                  : ListView(padding: EdgeInsets.zero, children: [
                      Center(
                        child: ConstrainedBox(
                          constraints: BoxConstraints(maxHeight: MediaQuery.sizeOf(context).height * 0.6),
                          child: AspectRatio(
                            aspectRatio: image.width / image.height,
                            child: _CornerEditor(
                              image: image,
                              quad: quad,
                              onChanged: ref.read(draftProvider.notifier).setQuad,
                            ),
                          ),
                        ),
                      ),
                      Padding(
                        padding: EdgeInsets.fromLTRB(
                            Tokens.gutter(context), Tokens.s3, Tokens.gutter(context), Tokens.s4),
                        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                          Text(l.cropHelp, style: AppType.body.copyWith(color: Colors.white)),
                          if (found?.isStub ?? false) ...[
                            const SizedBox(height: Tokens.s2),
                            Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                              const Icon(Icons.science_outlined, size: 20, color: Tokens.nightMuted),
                              const SizedBox(width: Tokens.s2),
                              Expanded(child: Text(l.cropStub, style: small)),
                            ]),
                          ],
                          const SizedBox(height: Tokens.s2),
                          Row(children: [
                            Expanded(
                                child: Text(l.cropPreview, style: AppType.strong.copyWith(color: Colors.white))),
                            Expanded(
                              child: Align(
                                alignment: Alignment.centerRight,
                                child: TextButton.icon(
                                  style: TextButton.styleFrom(foregroundColor: Colors.white),
                                  onPressed: found == null
                                      ? null
                                      : () => ref.read(draftProvider.notifier).setQuad(found.quad),
                                  icon: const Icon(Icons.restart_alt),
                                  label: Text(l.cropReset),
                                ),
                              ),
                            ),
                          ]),
                          const SizedBox(height: Tokens.s1),
                          if (usable)
                            Center(
                              child: ConstrainedBox(
                                constraints: const BoxConstraints(maxHeight: 280),
                                child: FlatPage(image: image, quad: quad, semanticLabel: l.cropPreview),
                              ),
                            )
                          else
                            NoticeBox.caution(text: l.cropInvalid),
                          const SizedBox(height: Tokens.s3),
                          Text(l.foldAsk, style: AppType.body.copyWith(color: Colors.white)),
                        ]),
                      ),
                    ]),
        ),
      ]),
      bottomNavigationBar: BottomActions(
        dark: true,
        child: ActionPair(
          secondary: OutlinedButton.icon(
            style: OutlinedButton.styleFrom(
              backgroundColor: Tokens.night,
              foregroundColor: Colors.white,
              side: const BorderSide(color: Tokens.nightMuted, width: 1.5),
            ),
            onPressed: () => retakePhoto(context, ref),
            icon: const Icon(Icons.replay),
            label: Text(l.retake),
          ),
          primary: FilledButton(
            style: FilledButton.styleFrom(
              backgroundColor: Colors.white,
              foregroundColor: Tokens.ink,
              disabledBackgroundColor: Tokens.nightRaised,
              disabledForegroundColor: Tokens.nightMuted,
            ),
            onPressed: usable && image != null
                ? () {
                    ref.read(draftProvider.notifier).setQuad(quad!);
                    context.push('/new/check');
                  }
                : null,
            child: Text(l.usePhoto),
          ),
        ),
      ),
    );
  }
}

/// Drag gesture that wins over the scroll view as soon as a finger lands on a corner.
class _EagerPan extends PanGestureRecognizer {
  @override
  void addAllowedPointer(PointerDownEvent event) {
    super.addAllowedPointer(event);
    resolve(GestureDisposition.accepted);
  }
}

/// The photo with four movable corners. A corner can be dragged, or tapped and then placed
/// with a second tap (WCAG 2.5.7: dragging is never the only way).
class _CornerEditor extends StatefulWidget {
  const _CornerEditor({required this.image, required this.quad, required this.onChanged});
  final ui.Image image;
  final PageQuad quad;
  final ValueChanged<PageQuad> onChanged;

  @override
  State<_CornerEditor> createState() => _CornerEditorState();
}

class _CornerEditorState extends State<_CornerEditor> {
  static const _target = 56.0;

  /// Corner chosen for tap-to-place; cleared after it has been placed.
  int? _selected;
  int? _dragging;

  /// Finger position minus corner position, so the corner does not jump under the finger.
  Offset _grab = Offset.zero;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final names = [l.cornerTl, l.cornerTr, l.cornerBr, l.cornerBl];
    return LayoutBuilder(builder: (context, box) {
      final size = box.biggest;
      final corners = widget.quad.scaled(size);
      void place(int i, Offset at) =>
          widget.onChanged(widget.quad.withCorner(i, Offset(at.dx / size.width, at.dy / size.height)));

      return Stack(clipBehavior: Clip.none, children: [
        Positioned.fill(
          child: GestureDetector(
            onTapUp: _selected == null
                ? null
                : (d) {
                    place(_selected!, d.localPosition);
                    setState(() => _selected = null);
                  },
            child: RepaintBoundary(child: CustomPaint(painter: PhotoPainter(widget.image))),
          ),
        ),
        Positioned.fill(
          child: IgnorePointer(child: CustomPaint(painter: _QuadPainter(corners, widget.quad.isUsable, _selected ?? _dragging))),
        ),
        for (final (i, c) in corners.indexed)
          Positioned(
            // The target stays inside the photo, so an edge corner is as easy to hit.
            left: (c.dx - _target / 2).clamp(0.0, size.width - _target),
            top: (c.dy - _target / 2).clamp(0.0, size.height - _target),
            width: _target,
            height: _target,
            child: Semantics(
              button: true,
              selected: _selected == i,
              label: names[i],
              onTap: () => setState(() => _selected = _selected == i ? null : i),
              child: RawGestureDetector(
                behavior: HitTestBehavior.opaque,
                gestures: {
                  _EagerPan: GestureRecognizerFactoryWithHandlers<_EagerPan>(
                    _EagerPan.new,
                    (g) => g
                      ..dragStartBehavior = DragStartBehavior.down
                      ..onDown = ((d) {
                        final o = (context.findRenderObject()! as RenderBox).globalToLocal(d.globalPosition);
                        _grab = o - corners[i];
                        setState(() => _dragging = i);
                      })
                      ..onUpdate = ((d) {
                        final o = (context.findRenderObject()! as RenderBox).globalToLocal(d.globalPosition);
                        _moved = true;
                        place(i, o - _grab);
                      })
                      ..onEnd = ((_) => _release(i))
                      ..onCancel = (() => _release(i)),
                  ),
                },
              ),
            ),
          ),
        if (_dragging != null) _loupe(size, corners[_dragging!]),
      ]);
    });
  }

  bool _moved = false;

  void _release(int i) {
    if (!mounted) return;
    setState(() {
      // A press without movement selects the corner for tap-to-place.
      _selected = _moved ? null : (_selected == i ? null : i);
      _dragging = null;
      _moved = false;
    });
  }

  /// Enlarged view of the corner under the finger, on the far side of the photo.
  Widget _loupe(Size size, Offset c) {
    const d = 116.0, zoom = 3.0;
    return Positioned(
      left: c.dx < size.width / 2 ? size.width - d - Tokens.s2 : Tokens.s2,
      top: Tokens.s2,
      width: d,
      height: d,
      child: IgnorePointer(
        child: DecoratedBox(
          position: DecorationPosition.foreground,
          decoration: BoxDecoration(shape: BoxShape.circle, border: Border.all(color: Colors.white, width: 3)),
          child: ClipOval(child: CustomPaint(painter: _LoupePainter(widget.image, size, c, zoom))),
        ),
      ),
    );
  }
}

class _LoupePainter extends CustomPainter {
  const _LoupePainter(this.image, this.view, this.at, this.zoom);
  final ui.Image image;
  final Size view;
  final Offset at;
  final double zoom;

  @override
  void paint(Canvas canvas, Size size) {
    canvas.drawRect(Offset.zero & size, Paint()..color = Tokens.night);
    canvas.save();
    canvas.translate(size.width / 2, size.height / 2);
    canvas.scale(zoom);
    canvas.translate(-at.dx, -at.dy);
    PhotoPainter(image).paint(canvas, view);
    canvas.restore();
    final p = Paint()
      ..color = Tokens.reading
      ..strokeWidth = 2;
    final c = size.center(Offset.zero);
    canvas.drawLine(c - const Offset(18, 0), c + const Offset(18, 0), p);
    canvas.drawLine(c - const Offset(0, 18), c + const Offset(0, 18), p);
  }

  @override
  bool shouldRepaint(covariant _LoupePainter old) => old.at != at || old.image != image;
}

class _QuadPainter extends CustomPainter {
  const _QuadPainter(this.corners, this.usable, this.active);
  final List<Offset> corners;
  final bool usable;
  final int? active;

  @override
  void paint(Canvas canvas, Size size) {
    final area = Path()..addPolygon(corners, true);
    canvas.drawPath(
        Path()
          ..fillType = PathFillType.evenOdd
          ..addRect(Offset.zero & size)
          ..addPolygon(corners, true),
        Paint()..color = Colors.black.withValues(alpha: 0.5));
    // A white line with a cobalt core stays visible on paper and on a dark table.
    for (final (color, width) in [(Colors.white, 5.0), (Tokens.reading, 2.5)]) {
      canvas.drawPath(
          area,
          Paint()
            ..color = color
            ..style = PaintingStyle.stroke
            ..strokeWidth = usable ? width : width / 2);
    }
    for (final (i, c) in corners.indexed) {
      final on = i == active;
      canvas.drawCircle(c, on ? 17 : 14, Paint()..color = Colors.white);
      canvas.drawCircle(c, on ? 13 : 10.5, Paint()..color = Tokens.reading);
      canvas.drawCircle(c, on ? 5 : 2.5, Paint()..color = Colors.white);
    }
  }

  @override
  bool shouldRepaint(covariant _QuadPainter old) => true;
}

/// Step 3: can the page be read? The verdict first, then the flattened page to compare with
/// what the app read, then the detected values.
class QualityCheckScreen extends ConsumerStatefulWidget {
  const QualityCheckScreen({super.key});

  @override
  ConsumerState<QualityCheckScreen> createState() => _QualityCheckScreenState();
}

class _QualityCheckScreenState extends ConsumerState<QualityCheckScreen> {
  bool _reading = true;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final draft = ref.watch(draftProvider);
    final image = ref.watch(photoProvider).value;
    final found = ref.watch(detectionProvider).value;
    final quad = draft.quad ?? found?.quad;
    final own = draft.photo != null;
    final t = demoCase(draft.scenario).tech;
    final good = t.quality >= 0.6;
    final g = Tokens.gutter(context);

    final retake = (good ? OutlinedButton.icon : FilledButton.icon)(
      onPressed: () => retakePhoto(context, ref),
      icon: const Icon(Icons.replay),
      label: Text(l.retake),
    );
    final next = good
        ? FilledButton(onPressed: () => context.push('/new/patient'), child: Text(l.usePhoto))
        : OutlinedButton(onPressed: () => context.push('/new/patient'), child: Text(l.usePhoto));

    return Scaffold(
      body: Column(children: [
        FlowHeader(title: l.checkTitle, step: 3),
        Expanded(
          child: ListView(
            padding: const EdgeInsets.only(top: Tokens.s2, bottom: Tokens.s4),
            children: [
              Padding(
                padding: EdgeInsets.symmetric(horizontal: g),
                child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  if (own) ...[
                    NoticeBox.caution(text: l.photoDemoNote, icon: Icons.science_outlined),
                    const SizedBox(height: Tokens.s2),
                    const Align(alignment: Alignment.centerLeft, child: SamplePicker()),
                    const SizedBox(height: Tokens.s3),
                  ],
                  _QualityVerdict(
                    good: good,
                    text: good ? l.qualityGood : l.qualityPoor,
                    reason: !good && (found?.foldSuspected ?? false) ? l.qualityFold : null,
                  ),
                  const SizedBox(height: Tokens.s4),
                ]),
              ),
              if (image != null && quad != null)
                Center(
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(maxHeight: 420),
                    child: FlatPage(
                      image: image,
                      quad: quad,
                      readingOf: !own && _reading ? draft.scenario : null,
                      semanticLabel: _reading && !own ? l.overlayLegend : l.cropPreview,
                    ),
                  ),
                ),
              Padding(
                padding: EdgeInsets.symmetric(horizontal: g),
                child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  if (!own) ...[
                    const SizedBox(height: Tokens.s3),
                    OptionBar<bool>(
                      options: [(false, l.viewPaper), (true, l.viewReading)],
                      selected: _reading,
                      onSelected: (v) => setState(() => _reading = v),
                    ),
                    const SizedBox(height: Tokens.s2),
                    Row(children: [
                      const ColoredBox(color: Tokens.reading, child: SizedBox(width: 20, height: 4)),
                      const SizedBox(width: Tokens.s2),
                      Expanded(child: Text(l.overlayLegend, style: AppType.small)),
                    ]),
                  ],
                  SectionTitle(l.technical, top: Tokens.s5),
                  ValueRow(l.paperSpeed, t.speedMmS != null ? '${t.speedMmS} mm/s' : l.notFound, warn: t.speedMmS == null),
                  const Divider(),
                  ValueRow(l.gain, t.gainMmMv != null ? '${t.gainMmMv} mm/mV' : l.notFound, warn: t.gainMmMv == null),
                  const Divider(),
                  ValueRow(l.leadsFound, '${t.leadsFound} · ${t.layout}'),
                  Align(
                    alignment: Alignment.centerLeft,
                    child: TextButton(
                      // Correction is not built yet; say so instead of doing nothing.
                      onPressed: () => ScaffoldMessenger.of(context)
                          .showSnackBar(SnackBar(content: Text(l.correctDemo))),
                      child: Text(l.correctValues),
                    ),
                  ),
                ]),
              ),
            ],
          ),
        ),
      ]),
      // When the photo is poor, Retake is the main button.
      bottomNavigationBar: BottomActions(
        child: good ? ActionPair(secondary: retake, primary: next) : ActionPair(secondary: next, primary: retake),
      ),
    );
  }
}

/// The photo-quality decision. It never uses an urgency colour: a readable photo is not a
/// green result (hazards H-05, H-06).
class _QualityVerdict extends StatelessWidget {
  const _QualityVerdict({required this.good, required this.text, this.reason});
  final bool good;
  final String text;
  final String? reason;

  @override
  Widget build(BuildContext context) {
    final c = good ? Tokens.reading : Tokens.caution;
    return Container(
      padding: const EdgeInsets.all(Tokens.s4),
      decoration: BoxDecoration(
        color: good ? Tokens.readingSoft : Tokens.cautionSoft,
        borderRadius: BorderRadius.circular(Tokens.radius),
        border: good ? null : Border.all(color: c, width: 1.5),
      ),
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        ExcludeSemantics(child: Icon(good ? Icons.document_scanner_outlined : Icons.broken_image_outlined, color: c, size: 32)),
        const SizedBox(width: Tokens.s3),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(text, style: AppType.heading),
            if (reason != null) ...[
              const SizedBox(height: Tokens.s1),
              Text(reason!, style: AppType.body),
            ],
          ]),
        ),
      ]),
    );
  }
}
