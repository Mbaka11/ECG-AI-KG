import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../l10n/app_localizations.dart';
import '../server/test_access.dart';
import '../state/app_state.dart';
import '../theme/tokens.dart';
import '../widgets/analysis_widgets.dart';
import '../widgets/common.dart';
import '../widgets/ecg_trace.dart';
import 'settings_screen.dart' show LanguagePicker;

/// First launch: language first (so the rest can be read), then what the app does, then the
/// research disclaimer (D1) with acknowledgement.
class WelcomeScreen extends ConsumerStatefulWidget {
  const WelcomeScreen({super.key});

  @override
  ConsumerState<WelcomeScreen> createState() => _WelcomeScreenState();
}

class _WelcomeScreenState extends ConsumerState<WelcomeScreen> {
  bool _agree = false;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final g = Tokens.gutter(context);
    final side = EdgeInsets.symmetric(horizontal: g);
    final start = FilledButton(
      onPressed: _agree
          ? () {
              ref.read(settingsProvider.notifier).acknowledge();
              context.go('/home');
            }
          : null,
      child: Text(l.start),
    );
    return Scaffold(
      body: SafeArea(
        child: SingleChildScrollView(
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            const TestPagesBanner(),
            const SizedBox(height: Tokens.s4),
            Padding(
              padding: side,
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                const Wordmark(),
                const SizedBox(height: Tokens.s4),
                const LanguagePicker(),
              ]),
            ),
            const SizedBox(height: Tokens.s5),
            ExcludeSemantics(
              child: Container(
                height: 104,
                margin: Tokens.isWide(context) ? side : null,
                child: SingleChildScrollView(
                  scrollDirection: Axis.horizontal,
                  physics: const NeverScrollableScrollPhysics(),
                  child: Stack(children: [
                    EcgPaper(strip: EcgStrip.demo(DemoRhythm.sinus), pxPerMm: 4, heightMm: 26),
                    Positioned(left: 8, bottom: 6, child: Text(l.demoTrace, style: AppType.print)),
                  ]),
                ),
              ),
            ),
            const SizedBox(height: Tokens.s5),
            Padding(
              padding: side,
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                Semantics(header: true, child: Text(l.welcomeTitle, style: AppType.title)),
                const SizedBox(height: Tokens.s2),
                Text(ref.watch(testAccessProvider) == null ? l.welcomeBody : l.welcomeBodyTest, style: AppType.body),
                const SizedBox(height: Tokens.s5),
                Container(
                  padding: const EdgeInsets.all(Tokens.s4),
                  decoration: BoxDecoration(
                      color: Tokens.cautionSoft, borderRadius: BorderRadius.circular(Tokens.radius)),
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(l.researchTitle, style: AppType.heading.copyWith(color: Tokens.caution)),
                    const SizedBox(height: Tokens.s1),
                    Text(l.disclaimerFirstLaunch, style: AppType.body),
                  ]),
                ),
                const SizedBox(height: Tokens.s3),
                CheckTile(label: l.iUnderstand, value: _agree, onChanged: (v) => setState(() => _agree = v)),
                const SizedBox(height: Tokens.s4),
              ]),
            ),
          ]),
        ),
      ),
      bottomNavigationBar: BottomActions(child: start),
    );
  }
}
