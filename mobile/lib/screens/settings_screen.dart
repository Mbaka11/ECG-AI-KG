import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../l10n/app_localizations.dart';
import '../state/app_state.dart';
import '../theme/tokens.dart';
import '../widgets/common.dart';

/// Language choice; under it the draft notice while Kyrgyz is selected.
class LanguagePicker extends ConsumerWidget {
  const LanguagePicker({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final lang = ref.watch(settingsProvider).lang;
    return Column(children: [
      OptionBar<String>(
        options: const [('ru', 'Русский'), ('ky', 'Кыргызча'), ('en', 'English')],
        selected: lang,
        onSelected: ref.read(settingsProvider.notifier).setLang,
      ),
      if (lang == 'ky') ...[
        const SizedBox(height: Tokens.s3),
        NoticeBox.caution(text: AppLocalizations.of(context).kyDraftNote, icon: Icons.translate),
      ],
    ]);
  }
}

class SettingsScreen extends ConsumerWidget {
  const SettingsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final s = ref.watch(settingsProvider);
    final g = Tokens.gutter(context);
    return Scaffold(
      body: SafeArea(
        child: ListView(
          padding: EdgeInsets.fromLTRB(g, Tokens.s4, g, Tokens.s5),
          children: [
            Semantics(header: true, child: Text(l.settings, style: AppType.title)),
            SectionTitle(l.language, top: Tokens.s5),
            const LanguagePicker(),
            SectionTitle(l.account),
            Text(s.userName, style: AppType.strong),
            Text(s.facility, style: AppType.body.copyWith(color: Tokens.inkMuted)),
            SectionTitle(l.dataAndPrivacy),
            const Divider(),
            NavRow(icon: Icons.info_outline, label: l.about, onTap: () => context.push('/about')),
            const Divider(),
            NavRow(icon: Icons.restart_alt, label: l.showIntro, onTap: () => context.go('/welcome')),
            const Divider(),
          ],
        ),
      ),
    );
  }
}

/// About + data (D1, D9, D11).
class AboutScreen extends StatelessWidget {
  const AboutScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final g = Tokens.gutter(context);
    return Scaffold(
      body: Column(children: [
        FlowHeader(title: l.about),
        Expanded(
          child: ListView(
            padding: EdgeInsets.fromLTRB(g, Tokens.s3, g, Tokens.s5),
            children: [
              const Wordmark(),
              const SizedBox(height: Tokens.s2),
              Text(l.versions('0.1.0-demo', 'none (demo)', '2026-11-04'), style: AppType.small),
              const SizedBox(height: Tokens.s4),
              NoticeBox.caution(text: l.disclaimerFirstLaunch, icon: Icons.science_outlined, strong: true),
              SectionTitle(l.whatWeStore),
              Text(l.dataText, style: AppType.body),
              SectionTitle(l.limitations),
              Text(l.limitationsText, style: AppType.body),
            ],
          ),
        ),
      ]),
    );
  }
}
