import 'dart:async';
import 'dart:typed_data';
import 'dart:ui';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../capture/page_quad.dart';
import '../capture/photo_info.dart';
import '../server/analysis_answer.dart';
import '../server/analysis_api.dart';
import 'app_state.dart';

/// The analysis of the photo in the draft. Exactly one of [running], [answer] and [failure] is
/// set while there is a photo of the user; none of them for a demo.
class Analysis {
  const Analysis({this.running = false, this.answer, this.failure, this.moved, this.found, this.searched = false});
  final bool running;
  final AnalysisAnswer? answer;
  final FailureKind? failure;

  /// Corners of the user that this analysis is for; null when the server looks for them.
  final PageQuad? moved;

  /// Corners that the server found by itself. Kept while the user tries others.
  final PageQuad? found;

  /// The server has looked for the corners (and [found] may still be null).
  final bool searched;

  /// Outline of the page to show.
  PageQuad? get quad => moved ?? found;
}

/// Sends the photo as soon as it is chosen, and again only when the user has moved a corner.
/// A new photo starts from zero, and an answer to an earlier question is thrown away.
class AnalysisNotifier extends Notifier<Analysis> {
  Uint8List? _photo;
  Size? _size;
  AnalysisAnswer? _auto;
  PageQuad? _found;
  int _run = 0;
  Completer<void>? _cancel;

  @override
  Analysis build() {
    _photo = ref.watch(draftProvider.select((d) => d.photo));
    _stop();
    ref.onDispose(_stop);
    _auto = _found = null;
    _size = _photo == null ? null : uprightPhotoSize(_photo!);
    if (_photo == null) return const Analysis();
    if (_size == null) return const Analysis(failure: FailureKind.badPhoto);
    final run = _run;
    Future.microtask(() => run == _run ? _start(null) : null);
    return const Analysis(running: true);
  }

  void _stop() {
    _run++;
    if (!(_cancel?.isCompleted ?? true)) _cancel!.complete();
    _cancel = null;
  }

  /// The user goes on with these corners (null: the ones the server found).
  void confirm(PageQuad? moved) {
    if (moved == state.moved && (state.running || state.answer != null)) return;
    if (moved == null && _auto != null) {
      _stop();
      state = Analysis(answer: _auto, found: _found, searched: true);
    } else {
      _start(moved);
    }
  }

  /// Same photo, same corners. Also after an answer whose steps crashed on the server.
  void retry() {
    if (!state.running) _start(state.moved);
  }

  Future<void> _start(PageQuad? moved) async {
    final photo = _photo, size = _size;
    if (photo == null || size == null) return; // nothing to send; a wrong file keeps its failure
    _stop();
    final run = _run;
    final cancel = _cancel = Completer<void>();
    state = Analysis(running: true, moved: moved, found: _found, searched: _auto != null);
    AnalysisAnswer? answer;
    FailureKind? failure;
    try {
      answer = await ref
          .read(analysisApiProvider)
          .analyse(photo, corners: moved == null ? null : quadToPixels(moved, size), cancel: cancel.future);
    } on AnalysisFailure catch (e) {
      failure = e.kind;
    } catch (_) {
      failure = FailureKind.broken;
    }
    if (run != _run || !ref.mounted) return;
    if (answer != null && moved == null) {
      _auto = answer;
      final q = answer.corners == null ? null : quadFromPixels(answer.corners!, size);
      _found = q != null && q.isUsable ? q : null;
    }
    state = Analysis(answer: answer, failure: failure, moved: moved, found: _found, searched: _auto != null);
  }
}

final analysisProvider = NotifierProvider<AnalysisNotifier, Analysis>(AnalysisNotifier.new);
