import '../models/ecg_case.dart';
import 'demo_photo.dart';
import 'page_quad.dart';

/// The known corners of a drawn demo sheet. For a photo of the user the server finds them
/// (state/analysis_state.dart).
class DemoPage {
  const DemoPage._(this.quad, this.folded);

  factory DemoPage.of(Scenario s) => DemoPage._(DemoPhoto.gridQuad, s == Scenario.grey);

  final PageQuad quad;
  final bool folded;
}
