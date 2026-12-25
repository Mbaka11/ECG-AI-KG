import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../capture/demo_photo.dart';
import '../l10n/app_localizations.dart';
import '../models/ecg_case.dart';
import '../state/app_state.dart';
import '../theme/tokens.dart';
import '../widgets/common.dart';
import '../widgets/ecg_trace.dart';

String symptomLabel(AppLocalizations l, Symptom s) => switch (s) {
      Symptom.chestPain => l.symChestPain,
      Symptom.breathless => l.symBreathless,
      Symptom.fainting => l.symFainting,
      Symptom.palpitations => l.symPalpitations,
      Symptom.weakness => l.symWeakness,
    };

/// Step 4: optional patient info. No name or ID is collected (privacy, D11).
class PatientScreen extends ConsumerWidget {
  const PatientScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final d = ref.watch(draftProvider);
    final n = ref.read(draftProvider.notifier);
    final g = Tokens.gutter(context);
    return Scaffold(
      body: Column(children: [
        FlowHeader(title: l.patientTitle, step: 4),
        Expanded(
          child: ListView(
            padding: EdgeInsets.fromLTRB(g, Tokens.s2, g, Tokens.s4),
            children: [
              Text(l.patientSub, style: AppType.body.copyWith(color: Tokens.inkMuted)),
              SectionTitle(l.symptomsQ, top: Tokens.s4),
              for (final s in Symptom.values) ...[
                CheckTile(
                  label: symptomLabel(l, s),
                  value: d.symptoms.contains(s),
                  onChanged: (_) => n.toggleSymptom(s),
                ),
                const SizedBox(height: Tokens.s2),
              ],
              SectionTitle(l.sex, top: Tokens.s4),
              OptionBar<String>(
                options: [('f', l.sexF), ('m', l.sexM)],
                selected: d.sex,
                onSelected: n.setSex,
                onClear: () => n.setSex(null),
              ),
              SectionTitle(l.age, top: Tokens.s5),
              OptionBar<int>(
                options: [(35, l.ageUnder40), (55, l.age40to64), (72, l.age65plus)],
                selected: d.age,
                onSelected: n.setAge,
                onClear: () => n.setAge(null),
              ),
              const SizedBox(height: Tokens.s5),
              NoticeBox(text: l.noNameNote, icon: Icons.lock_outline),
            ],
          ),
        ),
      ]),
      bottomNavigationBar: BottomActions(
        child: FilledButton(onPressed: () => context.push('/new/processing'), child: Text(l.analyse)),
      ),
    );
  }
}

/// Processing on the phone: the trace is drawn over the paper as the steps complete, so the
/// wait has a visible end.
class ProcessingScreen extends ConsumerStatefulWidget {
  const ProcessingScreen({super.key});

  @override
  ConsumerState<ProcessingScreen> createState() => _ProcessingScreenState();
}

class _ProcessingScreenState extends ConsumerState<ProcessingScreen> {
  static const _steps = 4;
  static const _stepTime = Duration(milliseconds: 700);
  int _step = 0;
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    _timer = Timer.periodic(_stepTime, (t) {
      if (_step < _steps - 1) {
        setState(() => _step++);
      } else {
        t.cancel();
        final c = ref.read(casesProvider.notifier).addFromDraft(ref.read(draftProvider));
        HapticFeedback.mediumImpact();
        context.go('/case/${c.id}?fresh=1');
      }
    });
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final steps = [l.procPhoto, l.procTrace, l.procRhythm, l.procReport];
    final g = Tokens.gutter(context);
    final rhythm = rhythmFor(ref.watch(draftProvider).scenario);
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Padding(
                padding: EdgeInsets.fromLTRB(g, Tokens.s5, g, Tokens.s5),
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(l.analysing, style: AppType.title.copyWith(fontSize: 32)),
                  Text(l.onDevice, style: AppType.body.copyWith(color: Tokens.inkMuted)),
                ]),
              ),
              ExcludeSemantics(
                child: LayoutBuilder(
                  builder: (context, box) => TweenAnimationBuilder<double>(
                    tween: Tween(begin: 0, end: (_step + 1) / _steps),
                    duration: Tokens.motion(context, _stepTime),
                    builder: (_, v, _) => EcgPaper(
                      rhythm: rhythm,
                      seconds: 5,
                      pxPerMm: box.maxWidth / 125,
                      heightMm: 36,
                      traceColor: Tokens.reading,
                      progress: v,
                    ),
                  ),
                ),
              ),
              Padding(
                padding: EdgeInsets.fromLTRB(g, Tokens.s4, g, Tokens.s4),
                child: Semantics(
                  liveRegion: true,
                  label: steps[_step],
                  child: ExcludeSemantics(
                    child: Column(children: [
                      for (final (i, text) in steps.indexed)
                        Padding(
                          padding: const EdgeInsets.symmetric(vertical: Tokens.s2),
                          child: Row(children: [
                            Icon(
                              i < _step
                                  ? Icons.check
                                  : (i == _step ? Icons.arrow_forward : Icons.remove),
                              color: i <= _step ? Tokens.ink : Tokens.control,
                            ),
                            const SizedBox(width: Tokens.s3),
                            Expanded(
                              child: Text(text,
                                  style: i == _step
                                      ? AppType.lead
                                      : AppType.body.copyWith(color: i < _step ? Tokens.ink : Tokens.inkMuted)),
                            ),
                          ]),
                        ),
                    ]),
                  ),
                ),
              ),
            ]),
          ),
        ),
      ),
      bottomNavigationBar: BottomActions(
        child: OutlinedButton(
          onPressed: () => context.canPop() ? context.pop() : context.go('/home'),
          child: Text(l.cancel),
        ),
      ),
    );
  }
}
