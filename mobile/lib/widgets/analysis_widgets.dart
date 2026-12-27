import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../l10n/app_localizations.dart';
import '../models/ecg_case.dart';
import '../server/analysis_answer.dart';
import '../server/analysis_api.dart';
import '../server/test_access.dart';
import '../state/app_state.dart';
import '../theme/tokens.dart';
import 'common.dart';

/// What was wrong with the photo, as advice for the next one. The server sends codes only.
String reasonAdvice(AppLocalizations l, String code) => switch (code) {
      'no_page' => l.whyNoPage,
      'cut_off' => l.whyCutOff,
      'too_small' => l.whyTooSmall,
      'blurry' => l.whyBlurry,
      'too_dark' => l.whyTooDark,
      'glare' => l.whyGlare,
      'uneven_light' => l.whyUnevenLight,
      'folded' => l.qualityFold,
      'upside_down' => l.whyUpsideDown,
      'leads_missing' => l.whyLeadsMissing,
      'signal_implausible' => l.whySignalImplausible,
      'unsupported_layout' => l.whyUnsupportedLayout,
      _ => l.whyOther,
    };

/// Advice for each reason, without repeats; one general sentence when the server gave none.
List<String> photoAdvice(AppLocalizations l, AnalysisAnswer a) {
  if (a.verdict == PhotoVerdict.good) return const [];
  final reasons = a.photoReasons;
  if (reasons.isEmpty) return a.failedSteps.isEmpty ? [l.whyOther] : const [];
  return {for (final r in reasons) reasonAdvice(l, r)}.toList();
}

/// [testAccess]: the server is not on this computer, so the user cannot start it.
String failureText(AppLocalizations l, FailureKind k, {bool testAccess = false}) => switch (k) {
      FailureKind.unreachable => testAccess ? l.failUnreachableTest : l.failUnreachable,
      FailureKind.timeout => l.failTimeout,
      FailureKind.busy => l.failBusy,
      FailureKind.loading => l.failLoading,
      FailureKind.modelFailed => testAccess ? l.failModelTest : l.failModel,
      FailureKind.broken => l.failBroken,
      FailureKind.badPhoto => l.failPhoto,
      FailureKind.tooLarge => l.failTooLarge,
      FailureKind.badCorners => l.failCorners,
      FailureKind.server => l.failServer,
      FailureKind.login => l.failLogin,
      FailureKind.tooOften => l.failTooOften,
    };

/// False when sending the same thing again cannot work: another photo or other corners are needed.
bool canRetry(FailureKind k) =>
    !const {FailureKind.badPhoto, FailureKind.tooLarge, FailureKind.badCorners}.contains(k);

/// "12 of 12", with the names of the leads that were not read.
String leadsText(AppLocalizations l, AnalysisAnswer a) => [
      l.leadsRead(a.leads.length),
      if (a.missingLeads.isNotEmpty) l.leadsNotRead(a.missingLeads.join(', ')),
    ].join('\n');

String versionsText(AppLocalizations l, EcgCase c) {
  final v = c.answer?.versions;
  final model = v == null
      ? l.demoTag
      : [v['digitiser']!, v['rules']!, v['classifier']!].where((s) => s.isNotEmpty).join(', ');
  return l.versions(appVersion, model, protocolTextsDate);
}

String noticeText(AppLocalizations l, Notice n) => switch (n) {
      Notice.rhythmOnly => l.noticeRhythmOnly,
      Notice.afConfirm => l.noticeAf,
      Notice.acsNotExcluded => l.noticeAcs,
    };

/// Strip on every screen of a demo, so that an invented case is never taken for the patient.
class DemoBanner extends StatelessWidget {
  const DemoBanner({super.key, this.inColumn = false});

  /// Already inside the content column, so without the side gutters of the window.
  final bool inColumn;

  @override
  Widget build(BuildContext context) => Container(
        width: double.infinity,
        color: Tokens.cautionSoft,
        padding: EdgeInsets.symmetric(horizontal: inColumn ? Tokens.s4 : Tokens.gutter(context), vertical: Tokens.s1),
        child: Row(children: [
          const ExcludeSemantics(child: Icon(Icons.science_outlined, size: 20, color: Tokens.caution)),
          const SizedBox(width: Tokens.s2),
          Expanded(
            child: Text(AppLocalizations.of(context).demoBanner,
                style: AppType.print.copyWith(fontSize: 14, color: Tokens.caution)),
          ),
        ]),
      );
}

/// Test build only: printed test pages, no patient. On every screen from which a photo can be taken or chosen.
class TestPagesBanner extends ConsumerWidget {
  const TestPagesBanner({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    if (ref.watch(testAccessProvider) == null) return const SizedBox.shrink();
    return Container(
      width: double.infinity,
      color: Tokens.cautionSoft,
      padding: EdgeInsets.symmetric(horizontal: Tokens.gutter(context), vertical: Tokens.s2),
      child: Row(children: [
        const ExcludeSemantics(child: Icon(Icons.warning_amber_rounded, size: 24, color: Tokens.caution)),
        const SizedBox(width: Tokens.s2),
        Expanded(
          child: Text(AppLocalizations.of(context).testPagesOnly, style: AppType.strong.copyWith(color: Tokens.caution)),
        ),
      ]),
    );
  }
}

/// No answer: what happened, and that nothing was lost. Never an urgency colour.
class FailureNotice extends ConsumerWidget {
  const FailureNotice(this.kind, {super.key});
  final FailureKind kind;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    return Semantics(
      liveRegion: true,
      child: NoticeBox.caution(
        text: [
          failureText(l, kind, testAccess: ref.watch(testAccessProvider) != null),
          if (kind != FailureKind.login) l.failKept, // to log in, the page is loaded again and the photo is lost
        ].join('\n'),
        icon: Icons.cloud_off_outlined,
        strong: true,
      ),
    );
  }
}

/// The server is working. No percentage: the server does not tell one.
class WaitingNotice extends StatelessWidget {
  const WaitingNotice({super.key, this.dark = false});
  final bool dark;

  @override
  Widget build(BuildContext context) => Semantics(
        liveRegion: true,
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          LinearProgressIndicator(
            color: dark ? Colors.white : Tokens.reading,
            backgroundColor: dark ? Tokens.nightRaised : Tokens.outline,
          ),
          const SizedBox(height: Tokens.s2),
          Text(AppLocalizations.of(context).readingPhoto,
              style: AppType.body.copyWith(color: dark ? Colors.white : Tokens.ink)),
        ]),
      );
}

/// One line per reason why the photo is hard to read.
class PhotoAdvice extends StatelessWidget {
  const PhotoAdvice(this.lines, {super.key});
  final List<String> lines;

  @override
  Widget build(BuildContext context) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        for (final s in lines)
          Padding(
            padding: const EdgeInsets.only(top: Tokens.s2),
            child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              const ExcludeSemantics(child: Icon(Icons.photo_camera_outlined, size: 20, color: Tokens.caution)),
              const SizedBox(width: Tokens.s2),
              Expanded(child: Text(s, style: AppType.body)),
            ]),
          ),
      ]);
}

/// Values to compare with the paper (D8). The server does not measure speed and gain: it takes the
/// usual ones, and a machine set differently gives a wrong rate (hazard H-03), so this is said.
class AnalysisValues extends StatelessWidget {
  const AnalysisValues(this.a, {super.key});
  final AnalysisAnswer a;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final good = a.verdict == PhotoVerdict.good;
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      ValueRow(l.paperSpeed, '25 mm/s\n${l.assumed}', warn: true),
      const Divider(),
      ValueRow(l.gain, '10 mm/mV\n${l.assumed}', warn: true),
      const Divider(),
      ValueRow(l.leadsFound, leadsText(l, a), warn: a.missingLeads.isNotEmpty),
      const Divider(),
      ValueRow(l.imageQuality, good ? l.photoGood : l.photoPoor, warn: !good),
      const Divider(),
    ]);
  }
}

/// State of the analysis server; a tap asks again.
class ServerChip extends ConsumerWidget {
  const ServerChip({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final s = ref.watch(serverStateProvider);
    final (icon, text) = switch (s.isLoading ? null : s.value) {
      null => (Icons.sync, l.serverTitle),
      ServerState.ready => (Icons.cloud_done_outlined, l.serverReady),
      ServerState.testMode => (Icons.science_outlined, l.serverTest),
      ServerState.loading => (Icons.hourglass_empty, l.serverLoading),
      ServerState.failed => (Icons.error_outline, l.serverFailed),
      ServerState.unreachable => (Icons.cloud_off_outlined, l.serverDown),
      ServerState.login => (Icons.lock_outline, l.serverLogin),
    };
    return TextButton.icon(
      style: TextButton.styleFrom(
        foregroundColor: Tokens.inkMuted,
        textStyle: AppType.print.copyWith(fontSize: 15),
      ),
      onPressed: () => ref.invalidate(serverStateProvider),
      icon: Icon(icon, size: 20),
      label: Text(text),
    );
  }
}
