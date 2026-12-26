import 'dart:typed_data';

import 'package:flutter/services.dart' show rootBundle;
import 'package:intl/intl.dart';
import 'package:pdf/pdf.dart';
import 'package:pdf/widgets.dart' as pw;

import '../l10n/app_localizations.dart';
import '../models/ecg_case.dart';
import '../server/analysis_answer.dart';
import '../widgets/analysis_widgets.dart';
import '../widgets/ecg_trace.dart';

/// Builds a one-page A4 PDF of a result, to send for consultation (FR-4).
/// Same content and disclaimers as the result screen; no patient name or ID.
Future<Uint8List> buildCasePdf(EcgCase c, AppLocalizations l, String lang) async {
  final font = pw.Font.ttf(await rootBundle.load('assets/fonts/NotoSans.ttf'));
  final theme = pw.ThemeData.withFont(base: font, bold: font);
  final u = _urgencyColors(c.urgency);
  final when = DateFormat('d MMM yyyy, HH:mm', lang).format(c.createdAt);
  final who = [
    if (c.sex != null) c.sex == 'f' ? l.sexF : l.sexM,
    if (c.age != null) l.ageYears(c.age!),
  ].join(', ');

  final a = c.answer;
  final advice = a == null ? const <String>[] : photoAdvice(l, a);
  // What limits the result, as on the screen.
  final limits = [
    if (c.isDemo) l.demoBanner,
    if (a != null) ...[
      if (a.isReplay) l.testModeNote,
      if (a.failedSteps.isNotEmpty) l.failStep,
      if (a.patternsStatus == PatternsStatus.unavailable && a.urgency != Urgency.grey) l.patternsUnavailable,
      if (advice.isNotEmpty) [if (a.isAlarm) l.retakeToo else l.qualityPoor, ...advice].join(' '),
    ],
  ];

  final doc = pw.Document(title: 'ECG-AI KG ${c.id}', author: 'ECG-AI KG prototype');
  doc.addPage(
    pw.Page(
      pageFormat: PdfPageFormat.a4,
      theme: theme,
      margin: const pw.EdgeInsets.all(32),
      build: (ctx) => pw.Column(
        crossAxisAlignment: pw.CrossAxisAlignment.start,
        children: [
          pw.Row(mainAxisAlignment: pw.MainAxisAlignment.spaceBetween, children: [
            pw.Text('ECG-AI KG', style: const pw.TextStyle(fontSize: 16)),
            pw.Text('${l.caseId} ${c.id} · $when${who.isEmpty ? '' : ' · $who'}',
                style: const pw.TextStyle(fontSize: 9, color: PdfColors.grey700)),
          ]),
          pw.SizedBox(height: 12),
          for (final s in limits)
            pw.Container(
              width: double.infinity,
              margin: const pw.EdgeInsets.only(bottom: 6),
              padding: const pw.EdgeInsets.all(6),
              decoration: pw.BoxDecoration(border: pw.Border.all(color: PdfColor.fromHex('#8A5A00'), width: 1.5)),
              child: pw.Text(s, style: const pw.TextStyle(fontSize: 10)),
            ),
          pw.Container(
            width: double.infinity,
            padding: const pw.EdgeInsets.all(12),
            decoration: pw.BoxDecoration(
              color: u.$1,
              borderRadius: pw.BorderRadius.circular(8),
              // Grey is outlined with dashes, like on the screen.
              border: c.urgency == Urgency.grey
                  ? pw.Border.all(color: PdfColors.grey700, width: 2, style: pw.BorderStyle.dashed)
                  : null,
            ),
            child: pw.Row(crossAxisAlignment: pw.CrossAxisAlignment.start, children: [
              _mark(c.urgency, u.$2, u.$1),
              pw.SizedBox(width: 12),
              pw.Expanded(
                child: pw.Column(crossAxisAlignment: pw.CrossAxisAlignment.start, children: [
                  pw.Text(_urgencyWord(l, c.urgency), style: pw.TextStyle(fontSize: 20, color: u.$2)),
                  pw.SizedBox(height: 2),
                  pw.Text(
                    '${c.headline.of(lang)}${c.heartRate != null ? '   ·   ${l.bpm(c.heartRate!)}' : ''}',
                    style: pw.TextStyle(fontSize: 13, color: u.$2),
                  ),
                ]),
              ),
            ]),
          ),
          if (c.symptoms.isNotEmpty) ...[
            pw.SizedBox(height: 8),
            pw.Text('${l.symptomsQ}: ${c.symptoms.map((s) => _symptom(l, s)).join(', ')}',
                style: const pw.TextStyle(fontSize: 10)),
          ],
          if (c.overridingSymptoms.isNotEmpty)
            pw.Container(
              width: double.infinity,
              margin: const pw.EdgeInsets.only(top: 8),
              padding: const pw.EdgeInsets.all(8),
              decoration: pw.BoxDecoration(border: pw.Border.all(color: PdfColor.fromHex('#B3261E'), width: 1.5)),
              child: pw.Text(l.symptomsOverride(c.overridingSymptoms.map((s) => _symptom(l, s)).join(', ')),
                  style: const pw.TextStyle(fontSize: 11)),
            ),
          _h(l.whatToDo),
          for (var i = 0; i < c.steps.length; i++)
            pw.Padding(
              padding: const pw.EdgeInsets.only(bottom: 6),
              child: pw.Row(crossAxisAlignment: pw.CrossAxisAlignment.start, children: [
                pw.SizedBox(width: 18, child: pw.Text('${i + 1}.', style: const pw.TextStyle(fontSize: 11))),
                pw.Expanded(
                  child: pw.Column(crossAxisAlignment: pw.CrossAxisAlignment.start, children: [
                    pw.Text(c.steps[i].text.of(lang), style: const pw.TextStyle(fontSize: 11)),
                    pw.Text(
                      '${c.steps[i].source}${c.steps[i].reviewed ? '' : ' · ${l.pendingReview}'}',
                      style: const pw.TextStyle(fontSize: 8, color: PdfColors.grey700),
                    ),
                  ]),
                ),
              ]),
            ),
          if (c.findings.isNotEmpty) _h(l.findings),
          for (final f in c.findings)
            pw.Bullet(
              text: '${f.title.of(lang)}${f.detail != null ? ' — ${f.detail!.of(lang)}' : ''}'
                  '${f.suspected ? ' (${l.suspected})' : ''}',
              style: const pw.TextStyle(fontSize: 11),
            ),
          for (final n in c.extraNotices)
            pw.Padding(
              padding: const pw.EdgeInsets.only(top: 4),
              child: pw.Text('• ${noticeText(l, n)}', style: const pw.TextStyle(fontSize: 9.5)),
            ),
          _h(l.ecgTrace),
          if (c.strip != null) _trace(c.strip!, c.highlights),
          pw.SizedBox(height: 4),
          pw.Text(c.strip == null ? l.noTrace : traceSource(l, c.strip!), style: const pw.TextStyle(fontSize: 8, color: PdfColors.grey700)),
          pw.SizedBox(height: 4),
          pw.Text(
            a == null ? _demoValues(l, c.tech!) : _values(l, a),
            style: const pw.TextStyle(fontSize: 9),
          ),
          pw.Spacer(),
          pw.Divider(color: PdfColors.grey400),
          pw.Text(l.disclaimerResult, style: const pw.TextStyle(fontSize: 9)),
          pw.SizedBox(height: 2),
          pw.Text(l.disclaimerFirstLaunch, style: const pw.TextStyle(fontSize: 8, color: PdfColors.grey700)),
          pw.Text(versionsText(l, c),
              style: const pw.TextStyle(fontSize: 8, color: PdfColors.grey700)),
        ],
      ),
    ),
  );
  return doc.save();
}

String _demoValues(AppLocalizations l, TechDetails t) =>
    '${l.paperSpeed}: ${t.speedMmS ?? '—'} mm/s · ${l.gain}: ${t.gainMmMv ?? '—'} mm/mV · '
    '${l.leadsFound}: ${t.leadsFound} · ${l.layout}: ${t.layout} · '
    '${l.imageQuality}: ${(t.quality * 100).round()}/100';

String _values(AppLocalizations l, AnalysisAnswer a) =>
    '${l.paperSpeed}: 25 mm/s (${l.assumed}) · ${l.gain}: 10 mm/mV (${l.assumed}) · '
    '${l.leadsFound}: ${leadsText(l, a).replaceAll('\n', '. ')} · '
    '${l.imageQuality}: ${a.verdict == PhotoVerdict.good ? l.photoGood : l.photoPoor}';

pw.Widget _h(String t) => pw.Padding(
      padding: const pw.EdgeInsets.only(top: 14, bottom: 6),
      child: pw.Text(t, style: const pw.TextStyle(fontSize: 13)),
    );

/// The urgency sign of the screens (octagon, triangle, circle, dashed square) as vectors, so a
/// black-and-white print still shows the level.
pw.Widget _mark(Urgency u, PdfColor shape, PdfColor glyph) {
  const n = 36.0;
  return pw.SizedBox(
    width: n,
    height: n,
    child: pw.CustomPaint(
      size: const PdfPoint(n, n),
      painter: (canvas, _) {
        // The PDF y axis points up.
        void poly(List<(double, double)> pts) {
          for (final (i, (x, y)) in pts.indexed) {
            i == 0 ? canvas.moveTo(x * n, y * n) : canvas.lineTo(x * n, y * n);
          }
        }

        void bang(double top, double bottom, double dot) {
          canvas
            ..drawLine(n / 2, top * n, n / 2, bottom * n)
            ..strokePath()
            ..drawEllipse(n / 2, dot * n, n * 0.065, n * 0.065)
            ..fillPath();
        }

        canvas
          ..setLineCap(PdfLineCap.round)
          ..setFillColor(shape)
          ..setStrokeColor(glyph)
          ..setLineWidth(n * 0.11);
        switch (u) {
          case Urgency.red:
            poly(const [(0.3, 0), (0.7, 0), (1, 0.3), (1, 0.7), (0.7, 1), (0.3, 1), (0, 0.7), (0, 0.3)]);
            canvas
              ..fillPath()
              ..setFillColor(glyph);
            bang(0.76, 0.46, 0.25);
          case Urgency.amber:
            poly(const [(0.5, 1), (1, 0.08), (0, 0.08)]);
            canvas
              ..fillPath()
              ..setFillColor(glyph);
            bang(0.66, 0.42, 0.22);
          case Urgency.green:
            canvas
              ..drawEllipse(n / 2, n / 2, n / 2, n / 2)
              ..fillPath();
            poly(const [(0.28, 0.48), (0.43, 0.33), (0.72, 0.65)]);
            canvas.strokePath();
          case Urgency.grey:
            canvas
              ..setStrokeColor(shape)
              ..setLineCap(PdfLineCap.butt)
              ..setLineWidth(2)
              ..setLineDashPattern([5, 3])
              ..drawRect(1, 1, n - 2, n - 2)
              ..strokePath()
              ..setLineDashPattern()
              ..setLineCap(PdfLineCap.round)
              ..setLineWidth(n * 0.09)
              // A question mark: hook, stem, dot.
              ..moveTo(0.36 * n, 0.66 * n)
              ..curveTo(0.36 * n, 0.88 * n, 0.66 * n, 0.88 * n, 0.66 * n, 0.66 * n)
              ..curveTo(0.66 * n, 0.52 * n, 0.5 * n, 0.54 * n, 0.5 * n, 0.38 * n)
              ..strokePath()
              ..drawEllipse(n / 2, 0.22 * n, n * 0.06, n * 0.06)
              ..fillPath();
        }
      },
    ),
  );
}

/// Lead II, 10 s at most, on a 25 mm/s, 10 mm/mV grid, drawn as vectors.
pw.Widget _trace(EcgStrip strip, List<(double, double)> highlights) {
  const seconds = 10.0, mmW = 250.0, mmH = 30.0;
  final samples = strip.samples.take((seconds * strip.fs).round()).toList();
  return pw.LayoutBuilder(builder: (ctx, box) {
    final w = box!.maxWidth;
    final k = w / mmW; // points per mm
    final h = mmH * k;
    return pw.SizedBox(
      width: w,
      height: h,
      child: pw.CustomPaint(
        size: PdfPoint(w, h),
        painter: (canvas, size) {
          canvas.setFillColor(PdfColor.fromHex('#FFF6F5'));
          canvas.drawRect(0, 0, w, h);
          canvas.fillPath();
          for (final (a, b) in highlights) {
            canvas.setFillColor(PdfColor.fromHex('#E1E8FB'));
            canvas.drawRect(a * 25 * k, 0, (b - a) * 25 * k, h);
            canvas.fillPath();
          }
          for (var mm = 0; mm <= mmW; mm++) {
            canvas
              ..setStrokeColor(PdfColor.fromHex(mm % 5 == 0 ? '#E59894' : '#F5C6C4'))
              ..setLineWidth(mm % 5 == 0 ? 0.5 : 0.2)
              ..drawLine(mm * k, 0, mm * k, h)
              ..strokePath();
          }
          for (var mm = 0; mm <= mmH; mm++) {
            canvas
              ..setStrokeColor(PdfColor.fromHex(mm % 5 == 0 ? '#E59894' : '#F5C6C4'))
              ..setLineWidth(mm % 5 == 0 ? 0.5 : 0.2)
              ..drawLine(0, mm * k, w, mm * k)
              ..strokePath();
          }
          // PDF y axis points up: baseline at 40 % of the height.
          final base = h * 0.4;
          canvas
            ..setStrokeColor(PdfColors.black)
            ..setLineWidth(0.6);
          for (var i = 0; i < samples.length; i++) {
            final x = i / strip.fs * 25 * k;
            final y = (base + samples[i] * 10 * k).clamp(0.5, h - 0.5);
            i == 0 ? canvas.moveTo(x, y) : canvas.lineTo(x, y);
          }
          canvas.strokePath();
        },
      ),
    );
  });
}

(PdfColor, PdfColor) _urgencyColors(Urgency u) => switch (u) {
      Urgency.red => (PdfColor.fromHex('#B3261E'), PdfColors.white),
      Urgency.amber => (PdfColor.fromHex('#FFC107'), PdfColor.fromHex('#1F1F1F')),
      Urgency.green => (PdfColor.fromHex('#1B6E3C'), PdfColors.white),
      Urgency.grey => (PdfColor.fromHex('#ECEEF1'), PdfColor.fromHex('#3C4043')),
    };

String _urgencyWord(AppLocalizations l, Urgency u) => switch (u) {
      Urgency.red => l.urgencyRed,
      Urgency.amber => l.urgencyAmber,
      Urgency.green => l.urgencyGreen,
      Urgency.grey => l.urgencyGrey,
    };

String _symptom(AppLocalizations l, Symptom s) => switch (s) {
      Symptom.chestPain => l.symChestPain,
      Symptom.breathless => l.symBreathless,
      Symptom.fainting => l.symFainting,
      Symptom.palpitations => l.symPalpitations,
      Symptom.weakness => l.symWeakness,
    };
