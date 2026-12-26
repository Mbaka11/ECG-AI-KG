import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:intl/intl.dart';

import '../l10n/app_localizations.dart';
import '../models/ecg_case.dart';
import '../state/app_state.dart';
import '../theme/tokens.dart';
import '../widgets/common.dart';
import '../widgets/urgency.dart';

/// "Today", "Yesterday" or the date.
String dayLabel(AppLocalizations l, String lang, DateTime t) {
  final now = DateTime.now();
  final days = DateTime.utc(now.year, now.month, now.day).difference(DateTime.utc(t.year, t.month, t.day)).inDays;
  return switch (days) {
    0 => l.today,
    1 => l.yesterday,
    _ => DateFormat('d MMMM', lang).format(t),
  };
}

class HistoryScreen extends ConsumerWidget {
  const HistoryScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = langOf(ref);
    final cases = ref.watch(casesProvider);
    final g = Tokens.gutter(context);
    String? day;
    return Scaffold(
      body: SafeArea(
        child: ListView(
          padding: EdgeInsets.fromLTRB(g, Tokens.s4, g, Tokens.s5),
          children: [
            Semantics(header: true, child: Text(l.history, style: AppType.title)),
            const SizedBox(height: Tokens.s1),
            Text(l.historyHint, style: AppType.small),
            if (cases.isEmpty) EmptyState(text: l.noCases),
            for (final c in cases) ...[
              if (day != (day = dayLabel(l, lang, c.createdAt))) SectionTitle(day, top: Tokens.s5),
              const Divider(),
              CaseRow(c: c),
            ],
          ],
        ),
      ),
    );
  }
}

/// One case in a list: sign + word in the level colour, headline, time, patient, and whether
/// it was sent, in words.
class CaseRow extends ConsumerWidget {
  const CaseRow({super.key, required this.c, this.showDay = false});
  final EcgCase c;
  final bool showDay;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final lang = langOf(ref);
    final (syncIcon, syncText) = switch (c.sync) {
      SyncState.synced => (Icons.cloud_done_outlined, l.syncSynced),
      SyncState.pending => (Icons.schedule_send_outlined, l.syncPending),
      SyncState.localOnly => (Icons.phone_android, l.syncLocal),
    };
    final meta = [
      if (c.isDemo) l.demoTag.toUpperCase(),
      if (showDay) dayLabel(l, lang, c.createdAt),
      DateFormat.Hm(lang).format(c.createdAt),
      if (c.sex != null) c.sex == 'f' ? l.sexF : l.sexM,
      if (c.age != null) l.ageYears(c.age!),
    ].join(' · ');
    return Semantics(
      button: true,
      child: InkWell(
        onTap: () => context.push('/case/${c.id}'),
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: Tokens.s3),
          child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Padding(padding: const EdgeInsets.only(top: 2), child: UrgencyMark(c.urgency, size: 40)),
            const SizedBox(width: Tokens.s4),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(urgencyLabel(l, c.urgency),
                    style: AppType.heading.copyWith(fontSize: 18, color: Tokens.urgency(c.urgency).onSoft)),
                Text(c.headline.of(lang), style: AppType.body),
                const SizedBox(height: Tokens.s1),
                Text(meta, style: AppType.small),
                Row(children: [
                  Icon(syncIcon, size: 16, color: Tokens.inkMuted),
                  const SizedBox(width: Tokens.s1),
                  Expanded(child: Text(syncText, style: AppType.small)),
                ]),
              ]),
            ),
            const Padding(
              padding: EdgeInsets.only(top: Tokens.s2),
              child: Icon(Icons.chevron_right, color: Tokens.inkMuted),
            ),
          ]),
        ),
      ),
    );
  }
}
