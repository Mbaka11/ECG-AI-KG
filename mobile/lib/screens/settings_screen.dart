import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../l10n/app_localizations.dart';
import '../server/analysis_api.dart';
import '../server/test_access.dart';
import '../state/app_state.dart';
import '../theme/tokens.dart';
import '../widgets/analysis_widgets.dart';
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
            SectionTitle(l.serverTitle),
            ref.watch(testAccessProvider) == null ? const _ServerSettings() : const _FixedServer(),
            SectionTitle(l.account),
            Text(s.userName, style: AppType.strong),
            Text(s.facility, style: AppType.body.copyWith(color: Tokens.inkMuted)),
            const SizedBox(height: Tokens.s3),
            CheckTile(
              label: l.demoOnline,
              value: s.online,
              onChanged: (_) => ref.read(settingsProvider.notifier).toggleOnline(),
            ),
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

/// Address of the analysis server, and whether it answers.
class _ServerSettings extends ConsumerStatefulWidget {
  const _ServerSettings();

  @override
  ConsumerState<_ServerSettings> createState() => _ServerSettingsState();
}

class _ServerSettingsState extends ConsumerState<_ServerSettings> {
  final _text = TextEditingController();
  bool _refused = false;

  @override
  void dispose() {
    _text.dispose();
    super.dispose();
  }

  void _save() {
    final ok = ref.read(serverAddressProvider.notifier).set(_text.text);
    setState(() => _refused = !ok);
    if (ok) ref.invalidate(serverStateProvider);
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    // Also shows the saved address once it is loaded, unless the user is typing.
    final address = '${ref.watch(serverAddressProvider)}';
    ref.listen(serverAddressProvider, (_, next) => _text.text = '$next');
    if (_text.text.isEmpty) _text.text = address;
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      TextField(
        controller: _text,
        keyboardType: TextInputType.url,
        autocorrect: false,
        style: AppType.strong,
        decoration: InputDecoration(
          labelText: l.serverAddress,
          helperText: l.serverHint,
          helperMaxLines: 6,
          errorText: _refused ? l.serverNotAllowed : null,
          errorMaxLines: 4,
          border: const OutlineInputBorder(),
        ),
        onSubmitted: (_) => _save(),
      ),
      const SizedBox(height: Tokens.s2),
      const Align(alignment: Alignment.centerLeft, child: ServerChip()),
      const SizedBox(height: Tokens.s1),
      SingleAction(OutlinedButton(onPressed: _save, child: Text(l.serverCheck))),
    ]);
  }
}

/// Test build: the address is shown and cannot be changed.
class _FixedServer extends ConsumerWidget {
  const _FixedServer();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Text('${ref.watch(serverAddressProvider)}', style: AppType.strong),
      Text(l.serverFixed, style: AppType.body.copyWith(color: Tokens.inkMuted)),
      const SizedBox(height: Tokens.s2),
      const ServerChip(),
    ]);
  }
}

/// About + data (D1, D9, D11).
class AboutScreen extends ConsumerWidget {
  const AboutScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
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
              Text(l.versions(appVersion, l.serverTitle, protocolTextsDate), style: AppType.small),
              const SizedBox(height: Tokens.s4),
              NoticeBox.caution(text: l.disclaimerFirstLaunch, icon: Icons.science_outlined, strong: true),
              SectionTitle(l.whatWeStore),
              Text(ref.watch(testAccessProvider) == null ? l.dataText : l.dataTextTest, style: AppType.body),
              SectionTitle(l.limitations),
              Text(l.limitationsText, style: AppType.body),
            ],
          ),
        ),
      ]),
    );
  }
}
