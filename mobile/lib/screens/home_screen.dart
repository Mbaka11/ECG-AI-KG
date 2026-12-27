import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:image_picker/image_picker.dart';

import '../capture/demo_photo.dart';
import '../l10n/app_localizations.dart';
import '../models/ecg_case.dart';
import '../state/app_state.dart';
import '../theme/tokens.dart';
import '../widgets/analysis_widgets.dart';
import '../widgets/common.dart';
import 'capture_screens.dart' show pickPhoto;
import 'history_screen.dart' show CaseRow;

class HomeScreen extends ConsumerWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l = AppLocalizations.of(context);
    final settings = ref.watch(settingsProvider);
    final cases = ref.watch(casesProvider);
    final queued = cases.where((c) => c.sync == SyncState.pending).length;
    final g = Tokens.gutter(context);
    final files = Tokens.isComputer(context);

    return Scaffold(
      body: SafeArea(
        child: Column(children: [
          const TestPagesBanner(),
          Expanded(
            child: ListView(
              padding: EdgeInsets.fromLTRB(g, Tokens.s2, g, Tokens.s5),
              children: [
                Row(children: [
                  const AppMark(size: 36),
                  const SizedBox(width: Tokens.s3),
                  Expanded(child: Text(settings.facility, style: AppType.strong)),
                  const Flexible(child: ServerChip()),
                ]),
                const SizedBox(height: Tokens.s3),
                _NewEcg(onTap: () {
                  ref.read(draftProvider.notifier).reset();
                  context.push(settings.guideSeen ? '/new/camera' : '/new/guide');
                }),
                const SizedBox(height: Tokens.s2),
                NavRow(
                  icon: files ? Icons.upload_file : Icons.photo_library_outlined,
                  label: files ? l.chooseFile : l.fromGallery,
                  onTap: () {
                    ref.read(draftProvider.notifier).reset();
                    pickPhoto(context, ref, ImageSource.gallery);
                  },
                ),
                const Divider(),
                NavRow(
                  icon: Icons.help_outline,
                  label: l.howToPhoto,
                  onTap: () => context.push('/new/guide'),
                ),
                if (queued > 0 && !settings.online) ...[
                  const SizedBox(height: Tokens.s2),
                  NoticeBox(text: l.pendingSync(queued), icon: Icons.schedule_send_outlined),
                ],
                SectionTitle(
                  l.recentCases,
                  top: Tokens.s5,
                  trailing: cases.isEmpty
                      ? null
                      : TextButton(onPressed: () => context.go('/history'), child: Text(l.seeAll)),
                ),
                if (cases.isEmpty) EmptyState(text: l.noCases),
                for (final c in cases.take(3)) ...[const Divider(), CaseRow(c: c, showDay: true)],
              ],
            ),
          ),
        ]),
      ),
    );
  }
}

/// The one primary action: a photographed sheet, and the words under it.
class _NewEcg extends StatelessWidget {
  const _NewEcg({required this.onTap});
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final files = Tokens.isComputer(context);
    return Semantics(
      button: true,
      child: Material(
        color: Tokens.ink,
        borderRadius: BorderRadius.circular(Tokens.radius),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: onTap,
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            if (!isShort(context))
              ExcludeSemantics(
                child: SizedBox(
                  height: 184,
                  // The sheet slides in under the label: its top corners stay visible.
                  child: RawImage(
                    image: DemoPhoto.image(Scenario.green),
                    fit: BoxFit.cover,
                    alignment: Alignment.topCenter,
                  ),
                ),
              ),
            Padding(
              padding: const EdgeInsets.all(Tokens.s4),
              child: Row(children: [
                Icon(files ? Icons.upload_file : Icons.photo_camera, color: Colors.white, size: 40),
                const SizedBox(width: Tokens.s4),
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(l.newEcg, style: AppType.title.copyWith(fontSize: 32, color: Colors.white)),
                    Text(files ? l.newEcgSubFile : l.newEcgSub, style: AppType.body.copyWith(color: Tokens.nightMuted)),
                  ]),
                ),
              ]),
            ),
          ]),
        ),
      ),
    );
  }
}
