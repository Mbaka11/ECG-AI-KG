import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:printing/printing.dart';

import '../l10n/app_localizations.dart';
import '../models/ecg_case.dart';
import '../server/analysis_answer.dart';
import '../services/pdf_report.dart';
import '../state/analysis_state.dart';
import '../state/app_state.dart';
import '../theme/tokens.dart';
import '../widgets/analysis_widgets.dart';
import '../widgets/common.dart';
import '../widgets/ecg_trace.dart';
import '../widgets/urgency.dart';
import 'capture_screens.dart' show retakePhoto;
import 'patient_screen.dart' show symptomLabel;

/// The result. Order: how urgent, what to do first, the other steps, then the evidence.
class ResultScreen extends ConsumerWidget {
  const ResultScreen({super.key, required this.caseId, this.fresh = false});
  final String caseId;

  /// Opened straight from the analysis (not from History).
  final bool fresh;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = langOf(ref);
    final c = ref.watch(casesProvider).where((e) => e.id == caseId).firstOrNull;
    // Never fall back to another case: that would show another patient's result.
    if (c == null) {
      return Scaffold(
        body: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          FlowHeader(title: l.result),
          Padding(padding: const EdgeInsets.symmetric(horizontal: Tokens.s4), child: EmptyState(text: l.caseNotFound)),
        ]),
        bottomNavigationBar:
            BottomActions(child: FilledButton(onPressed: () => context.go('/home'), child: Text(l.done))),
      );
    }

    final g = Tokens.gutter(context);
    final side = EdgeInsets.symmetric(horizontal: g);
    final actions = _Actions(c: c, fresh: fresh);
    final short = isShort(context);
    final a = c.answer;
    final strip = c.strip;

    return Scaffold(
      body: SingleChildScrollView(
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          _Hero(
            c: c,
            fresh: fresh,
            lang: lang,
            onPdf: () => _exportPdf(context, c, l, lang),
            // Symptoms override reassurance: an unwell patient is never "fine" because of the ECG.
            symptomNotice: c.overridingSymptoms.isEmpty
                ? null
                : l.symptomsOverride(c.overridingSymptoms.map((x) => symptomLabel(l, x)).join(', ')),
          ),
          Padding(
            padding: side,
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              if (a != null) ..._aboutReading(l, a),
              for (final (i, step) in c.steps.indexed.skip(1)) ...[
                if (i > 1) const Divider(),
                _Step(n: i + 1, step: step, lang: lang),
              ],
              if (c.findings.isNotEmpty) SectionTitle(l.findings),
              for (final f in c.findings) _FindingRow(finding: f, lang: lang),
              const SizedBox(height: Tokens.s3),
              Row(children: [
                Expanded(
                  child: Text.rich(TextSpan(style: AppType.small, children: [
                    TextSpan(text: l.ecgTrace, style: const TextStyle(color: Tokens.ink, fontWeight: FontWeight.w700)),
                    TextSpan(text: '\n${strip == null ? l.noTrace : traceSource(l, strip)}'),
                  ])),
                ),
                if (strip != null) TextButton.icon(
                  icon: const Icon(Icons.zoom_in),
                  label: Text(l.enlarge),
                  onPressed: () => Navigator.of(context, rootNavigator: true).push(MaterialPageRoute<void>(
                    fullscreenDialog: true,
                    builder: (_) => TraceFullScreen(strip: strip, highlights: c.highlights),
                  )),
                ),
              ]),
              const SizedBox(height: Tokens.s1),
            ]),
          ),
          // The paper runs edge to edge, like the strip on the table.
          if (strip != null) TraceViewer(key: ValueKey(c.id), strip: strip, highlights: c.highlights),
          Padding(
            padding: side,
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              if (c.highlights.isNotEmpty)
                Padding(
                  padding: const EdgeInsets.only(top: Tokens.s2),
                  child: Row(children: [
                    Container(
                      width: 18,
                      height: 18,
                      decoration: BoxDecoration(
                        color: Tokens.reading.withValues(alpha: 0.13),
                        border: const Border.symmetric(horizontal: BorderSide(color: Tokens.reading, width: 3)),
                      ),
                    ),
                    const SizedBox(width: Tokens.s2),
                    Expanded(child: Text(l.highlightLegend, style: AppType.small)),
                  ]),
                ),
              for (final n in c.extraNotices) ...[
                const SizedBox(height: Tokens.s3),
                NoticeBox(text: noticeText(l, n), icon: Icons.report_outlined, tone: Tokens.ink, strong: true),
              ],
              SectionTitle(l.technical),
              if (a != null) AnalysisValues(a) else ..._demoValues(l, c.tech!),
              const SizedBox(height: Tokens.s3),
              Text('${versionsText(l, c)}\n${l.caseId}: ${c.id}',
                  style: AppType.small),
              const SizedBox(height: Tokens.s5),
              if (short) ...[actions, const SizedBox(height: Tokens.s5)],
            ]),
          ),
        ]),
      ),
      bottomNavigationBar: DisclaimerBar(actions: short ? null : actions),
    );
  }

  /// What limits this result, before anything else on the page: a test server, a crash, patterns
  /// that were not checked, a poor photo.
  List<Widget> _aboutReading(AppLocalizations l, AnalysisAnswer a) {
    final advice = photoAdvice(l, a);
    return [
      for (final (icon, text) in [
        if (a.isReplay) (Icons.science_outlined, l.testModeNote),
        if (a.failedSteps.isNotEmpty) (Icons.cloud_off_outlined, l.failStep),
        if (a.patternsStatus == PatternsStatus.unavailable && a.urgency != Urgency.grey)
          (Icons.report_outlined, l.patternsUnavailable),
        if (advice.isNotEmpty && a.isAlarm) (Icons.broken_image_outlined, l.retakeToo),
      ]) ...[
        const SizedBox(height: Tokens.s3),
        NoticeBox.caution(text: text, icon: icon, strong: true),
      ],
      if (advice.isNotEmpty) ...[
        const SizedBox(height: Tokens.s2),
        PhotoAdvice(advice),
        const SizedBox(height: Tokens.s2),
      ],
    ];
  }

  List<Widget> _demoValues(AppLocalizations l, TechDetails t) => [
        ValueRow(l.paperSpeed, '${t.speedMmS ?? '—'} mm/s', warn: t.speedMmS == null),
        const Divider(),
        ValueRow(l.gain, '${t.gainMmMv ?? '—'} mm/mV', warn: t.gainMmMv == null),
        const Divider(),
        ValueRow(l.leadsFound, '${t.leadsFound} · ${t.layout}'),
        const Divider(),
        ValueRow(l.imageQuality, '${(t.quality * 100).round()} / 100', warn: t.quality < 0.6),
        const Divider(),
      ];

}

Future<void> _exportPdf(BuildContext context, EcgCase c, AppLocalizations l, String lang) async {
    try {
      final bytes = await buildCasePdf(c, l, lang);
      await Printing.sharePdf(bytes: bytes, filename: 'ecg-ai-kg-${c.id}.pdf');
      if (context.mounted) _snack(context, l.pdfReady);
    } catch (_) {
      if (context.mounted) _snack(context, l.pdfFailed);
    }
}

void _snack(BuildContext context, String msg) =>
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(msg)));

/// The level colour floods the top of the screen, status bar included: sign, word, headline,
/// heart rate and the first action. Grey is a dashed frame on a pale ground instead.
class _Hero extends StatelessWidget {
  const _Hero({
    required this.c,
    required this.fresh,
    required this.lang,
    required this.onPdf,
    this.symptomNotice,
  });
  final EcgCase c;
  final bool fresh;
  final String lang;
  final VoidCallback onPdf;
  final String? symptomNotice;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final s = Tokens.urgency(c.urgency);
    final grey = c.urgency == Urgency.grey;
    final g = Tokens.gutter(context);
    final word = urgencyLabel(l, c.urgency);
    final headline = c.headline.of(lang);

    final rate =
        c.heartRate == null ? null : _HeartRate(text: l.bpm(c.heartRate!), n: c.heartRate!, color: s.fg);
    final wordText =
        FitWords(word, style: AppType.display.copyWith(color: s.fg), sizes: const [34, 30, 26, 22, 18]);

    final message = Semantics(
      container: true,
      header: true,
      label: '$word. $headline${c.heartRate != null ? '. ${l.bpm(c.heartRate!)}' : ''}',
      child: ExcludeSemantics(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          // On small screens and with large text the word gets the full width, and the heart
          // rate moves up next to the sign, so the first step still starts on the first screen.
          if (rate != null && isTight(context)) ...[
            Row(children: [
              UrgencyMark(c.urgency, size: 52, onLevel: true),
              const SizedBox(width: Tokens.s4),
              Expanded(child: rate),
            ]),
            const SizedBox(height: Tokens.s2),
            wordText,
          ] else
            Row(children: [
              UrgencyMark(c.urgency, size: 60, onLevel: true),
              const SizedBox(width: Tokens.s4),
              Expanded(child: wordText),
            ]),
          const SizedBox(height: Tokens.s2),
          Text(headline, style: AppType.lead.copyWith(color: s.fg)),
          if (rate != null && !isTight(context)) ...[const SizedBox(height: Tokens.s2), rate],
        ]),
      ),
    );

    final hero = ColoredBox(
      color: s.bg,
      child: SafeArea(
        bottom: false,
        child: Padding(
          padding: EdgeInsets.fromLTRB(g, 0, g, Tokens.s4),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Transform.translate(
              offset: const Offset(-Tokens.s3, 0),
              child: Row(children: [
                IconButton(
                  constraints: const BoxConstraints(minWidth: Tokens.touchMin, minHeight: Tokens.touch),
                  icon: Icon(fresh ? Icons.close : Icons.arrow_back, color: s.fg),
                  tooltip: fresh ? l.done : MaterialLocalizations.of(context).backButtonTooltip,
                  onPressed: () => !fresh && context.canPop() ? context.pop() : context.go('/home'),
                ),
                Expanded(child: Text(l.result, style: AppType.strong.copyWith(color: s.fg))),
                Tooltip(
                  message: l.savePdf,
                  child: TextButton.icon(
                    style: TextButton.styleFrom(
                        foregroundColor: s.fg, textStyle: AppType.strong, padding: EdgeInsets.zero),
                    onPressed: onPdf,
                    icon: const Icon(Icons.picture_as_pdf_outlined),
                    label: const Text('PDF'),
                  ),
                ),
              ]),
            ),
            if (c.isDemo) const Padding(padding: EdgeInsets.only(bottom: Tokens.s2), child: DemoBanner(inColumn: true)),
            if (grey)
              CustomPaint(
                foregroundPainter: DashedBorderPainter(color: s.border!, radius: Tokens.radius, width: 3),
                child: Padding(padding: const EdgeInsets.all(Tokens.s4), child: message),
              )
            else
              message,
            if (symptomNotice != null) ...[
              const SizedBox(height: Tokens.s4),
              NoticeBox(
                text: symptomNotice!,
                icon: Icons.priority_high,
                tone: Tokens.urgency(Urgency.red).bg,
                fill: Tokens.page,
                strong: true,
              ),
            ],
            const SizedBox(height: Tokens.s4),
            Material(
              color: Tokens.page,
              borderRadius: BorderRadius.circular(Tokens.radius),
              child: Padding(
                padding: const EdgeInsets.fromLTRB(Tokens.s4, Tokens.s3, Tokens.s4, 0),
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Semantics(header: true, child: Text(l.whatToDo, style: AppType.heading)),
                  _Step(n: 1, step: c.steps.first, lang: lang, first: true),
                ]),
              ),
            ),
          ]),
        ),
      ),
    );

    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: s.fg == Colors.white ? SystemUiOverlayStyle.light : SystemUiOverlayStyle.dark,
      // A new result arrives as a short wash of colour from the top. It is only decoration:
      // the content is there from the first frame, and reduced motion removes it.
      child: fresh
          ? TweenAnimationBuilder<double>(
              tween: Tween(begin: 0.85, end: 1),
              duration: Tokens.motion(context, Tokens.base),
              curve: Tokens.curve,
              builder: (_, v, child) => Opacity(opacity: v, child: child),
              child: hero,
            )
          : hero,
    );
  }
}

/// Heart rate with a large number and a smaller unit, whatever the word order of the language.
class _HeartRate extends StatelessWidget {
  const _HeartRate({required this.text, required this.n, required this.color});
  final String text;
  final int n;
  final Color color;

  @override
  Widget build(BuildContext context) {
    final i = text.indexOf('$n');
    final unit = AppType.lead.copyWith(color: color);
    return Row(children: [
      Icon(Icons.favorite, size: 24, color: color),
      const SizedBox(width: Tokens.s2),
      Flexible(
        child: Text.rich(TextSpan(children: [
          if (i > 0) TextSpan(text: text.substring(0, i), style: unit),
          TextSpan(text: '$n', style: AppType.number.copyWith(color: color)),
          TextSpan(text: text.substring(i + '$n'.length), style: unit),
        ])),
      ),
    ]);
  }
}

/// One action step: large number, text, source (D10).
class _Step extends StatelessWidget {
  const _Step({required this.n, required this.step, required this.lang, this.first = false});
  final int n;
  final ActionStep step;
  final String lang;
  final bool first;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    return Padding(
      padding: EdgeInsets.fromLTRB(0, first ? Tokens.s2 : Tokens.s4, 0, Tokens.s4),
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        SizedBox(
          // Steps on the page line up with the step inside the white panel.
          width: first ? Tokens.s6 : Tokens.s7,
          child: Text('$n',
              textAlign: first ? TextAlign.start : TextAlign.center,
              style: AppType.number.copyWith(fontSize: first ? 40 : 28)),
        ),
        const SizedBox(width: Tokens.s1),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(step.text.of(lang),
                style: first ? AppType.lead.copyWith(fontSize: 19, fontWeight: FontWeight.w700) : AppType.body.copyWith(fontSize: 17)),
            const SizedBox(height: Tokens.s1),
            Text('${step.source}${step.reviewed ? '' : ' · ${l.pendingReview}'}',
                style: AppType.small.copyWith(fontSize: 13)),
          ]),
        ),
      ]),
    );
  }
}

/// A finding. "Suspected" is a label in front of the name, not a button.
class _FindingRow extends StatelessWidget {
  const _FindingRow({required this.finding, required this.lang});
  final Finding finding;
  final String lang;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final f = finding;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: Tokens.s2),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        if (f.suspected)
          Container(
            margin: const EdgeInsets.only(bottom: Tokens.s1),
            padding: const EdgeInsets.symmetric(horizontal: Tokens.s2, vertical: 2),
            decoration: BoxDecoration(
              color: Tokens.cautionSoft,
              borderRadius: BorderRadius.circular(Tokens.radiusSmall),
            ),
            child: Text(l.suspected, style: AppType.print.copyWith(fontSize: 14, color: Tokens.caution)),
          ),
        Text(f.title.of(lang), style: AppType.lead),
        if (f.detail != null) Text(f.detail!.of(lang), style: AppType.body.copyWith(color: Tokens.inkMuted)),
      ]),
    );
  }
}

/// Red and amber: send to an expert. Grey: retake the photo. Green: done.
/// Sending is offered on every level (hazard H-07).
class _Actions extends ConsumerWidget {
  const _Actions({required this.c, required this.fresh});
  final EcgCase c;
  final bool fresh;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    void done() => context.go('/home');

    // Already sent or queued: say so instead of offering to send again.
    if (c.sync != SyncState.localOnly) {
      final sent = c.sync == SyncState.synced;
      return Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Row(children: [
          Icon(sent ? Icons.cloud_done_outlined : Icons.schedule_send_outlined, color: Tokens.ink),
          const SizedBox(width: Tokens.s2),
          Expanded(child: Text(sent ? l.syncSynced : l.syncPending, style: AppType.strong)),
        ]),
        const SizedBox(height: Tokens.s2),
        SingleAction(FilledButton(onPressed: done, child: Text(l.done))),
      ]);
    }

    final send = (icon: const Icon(Icons.send_outlined), label: Text(l.sendToExpert), onPressed: () => _forward(context, ref, l));
    final crashed = c.answer?.failedSteps.isNotEmpty ?? false;
    final poor = c.answer != null && c.answer!.verdict != PhotoVerdict.good;
    // Straight after the analysis it is the same patient and the photo is still there; from
    // History neither is certain.
    void retake() {
      if (!fresh) ref.read(draftProvider.notifier).reset();
      retakePhoto(context, ref);
    }

    final canRepeat = fresh && crashed && ref.read(draftProvider).photo != null;
    void repeat() {
      ref.read(analysisProvider.notifier).retry();
      context.go('/home');
      context.push('/new/check');
    }

    final outlined = OutlinedButton.icon(icon: send.icon, label: send.label, onPressed: send.onPressed);
    return switch (c.urgency) {
      Urgency.red || Urgency.amber => poor
          ? ActionPair(
              secondary: canRepeat
                  ? OutlinedButton.icon(icon: const Icon(Icons.refresh), label: Text(l.tryAgain), onPressed: repeat)
                  : OutlinedButton.icon(
                      icon: const Icon(Icons.photo_camera_outlined), label: Text(l.retake), onPressed: retake),
              primary: FilledButton.icon(icon: send.icon, label: send.label, onPressed: send.onPressed),
            )
          : SingleAction(FilledButton.icon(icon: send.icon, label: send.label, onPressed: send.onPressed)),
      Urgency.green => ActionPair(secondary: outlined, primary: FilledButton(onPressed: done, child: Text(l.done))),
      Urgency.grey => ActionPair(
          secondary: outlined,
          primary: canRepeat
              ? FilledButton.icon(icon: const Icon(Icons.refresh), label: Text(l.tryAgain), onPressed: repeat)
              : FilledButton.icon(
                  icon: const Icon(Icons.photo_camera_outlined), label: Text(l.retake), onPressed: retake),
        ),
    };
  }

  void _forward(BuildContext context, WidgetRef ref, AppLocalizations l) {
    showModalBottomSheet<void>(
      context: context,
      showDragHandle: true,
      isScrollControlled: true,
      builder: (ctx) => SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.fromLTRB(Tokens.s4, 0, Tokens.s4, Tokens.s4),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Text(l.sendToExpert, style: AppType.title),
            const SizedBox(height: Tokens.s2),
            // Sending exists only as a demo. For a real result the app must not claim it.
            Text(c.isDemo ? l.forwardConsent : l.sendNotBuilt, style: AppType.body),
            const SizedBox(height: Tokens.s5),
            if (!c.isDemo)
              SingleAction(FilledButton.icon(
                icon: const Icon(Icons.picture_as_pdf_outlined),
                onPressed: () {
                  Navigator.pop(ctx);
                  _exportPdf(context, c, l, langOf(ref));
                },
                label: Text(l.savePdf),
              ))
            else SingleAction(FilledButton.icon(
              icon: const Icon(Icons.send_outlined),
              onPressed: () {
                final online = ref.read(settingsProvider).online;
                ref.read(casesProvider.notifier).forward(c.id, online: online);
                Navigator.pop(ctx);
                _snack(context, online ? l.forwardSent : l.forwardQueued);
              },
              label: Text(l.send),
            )),
            const SizedBox(height: Tokens.s2),
            SingleAction(OutlinedButton(onPressed: () => Navigator.pop(ctx), child: Text(l.cancel))),
          ]),
        ),
      ),
    );
  }
}
