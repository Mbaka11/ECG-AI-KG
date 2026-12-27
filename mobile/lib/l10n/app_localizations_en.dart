// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for English (`en`).
class AppLocalizationsEn extends AppLocalizations {
  AppLocalizationsEn([String locale = 'en']) : super(locale);

  @override
  String get navHome => 'Home';

  @override
  String get history => 'History';

  @override
  String get settings => 'Settings';

  @override
  String get welcomeTitle => 'ECG reading help';

  @override
  String get welcomeBody =>
      'Take a photo of a paper ECG. The app shows how urgent it may be and what to do next. An analysis server on this computer reads the photo; without it only the demo cases work.';

  @override
  String get researchTitle => 'Research prototype';

  @override
  String get disclaimerFirstLaunch =>
      'Research prototype. Decision support for a trained health worker. Not a diagnosis. Does not replace clinical judgement or a cardiologist.';

  @override
  String get iUnderstand => 'I understand';

  @override
  String get start => 'Start';

  @override
  String get newEcg => 'New ECG';

  @override
  String get newEcgSub => 'Photograph the paper ECG';

  @override
  String get fromGallery => 'From gallery';

  @override
  String get howToPhoto => 'How to take a photo';

  @override
  String get recentCases => 'Recent';

  @override
  String get seeAll => 'See all';

  @override
  String get noCases => 'No cases yet. Your ECGs will appear here.';

  @override
  String get historyHint => 'Cases are kept on this phone (last 50).';

  @override
  String get syncSynced => 'Sent';

  @override
  String get syncPending => 'Waiting for internet';

  @override
  String get syncLocal => 'Only on this phone';

  @override
  String get sexF => 'Woman';

  @override
  String get sexM => 'Man';

  @override
  String get guideTitle => 'Before the photo';

  @override
  String get tipFlat => 'Flatten the sheet';

  @override
  String get tipFlatSub =>
      'A fold hides the trace. This is the main reason a photo cannot be read.';

  @override
  String get tipDark => 'Plain dark background';

  @override
  String get tipDarkSub => 'Put the sheet on a dark table or cloth.';

  @override
  String get tipCorners => 'All four corners visible';

  @override
  String get tipCornersSub =>
      'Turn the sheet sideways. Hold the phone straight above it.';

  @override
  String get tipLight => 'Good light, no shadow';

  @override
  String get tipLightSub =>
      'Daylight, no flash. Keep the colour: no black-and-white filter.';

  @override
  String get newEcgSubFile => 'Choose a photo of the paper ECG';

  @override
  String get chooseFile => 'Choose a photo file';

  @override
  String get chooseFileHint =>
      'Take the photo with a phone, copy it to this computer, then choose the file (JPEG or PNG).';

  @override
  String get openCamera => 'Open camera';

  @override
  String get cameraHint => 'All four corners inside the frame';

  @override
  String get takePhoto => 'Take photo';

  @override
  String get hintFlat => 'Flat';

  @override
  String get hintDark => 'Dark background';

  @override
  String get hintSideways => 'Sideways';

  @override
  String get gallery => 'Gallery';

  @override
  String get photoUnreadable =>
      'This photo could not be opened. Choose another one.';

  @override
  String get sampleSt => 'Demo: ST';

  @override
  String get sampleAf => 'Demo: AF';

  @override
  String get sampleSinus => 'Demo: sinus';

  @override
  String get samplePoor => 'Demo: folded sheet';

  @override
  String get cropTitle => 'Check the corners';

  @override
  String get cropHelp =>
      'The four points must sit on the corners of the ECG grid. Drag a point, or tap it and then tap the right place.';

  @override
  String get cropStub =>
      'Demo: this sheet is drawn, and its corners are already known.';

  @override
  String get cropReset => 'Reset';

  @override
  String get cropPreview => 'Flattened page';

  @override
  String get cropInvalid =>
      'The points are in the wrong order. Move them back to the corners.';

  @override
  String get cornerTl => 'Top left corner';

  @override
  String get cornerTr => 'Top right corner';

  @override
  String get cornerBr => 'Bottom right corner';

  @override
  String get cornerBl => 'Bottom left corner';

  @override
  String get foldAsk =>
      'Folded or curled paper? Flatten it and take the photo again.';

  @override
  String get qualityFold =>
      'A fold hides part of the trace. Flatten the sheet, then retake the photo.';

  @override
  String get viewPaper => 'Paper';

  @override
  String get viewReading => 'App reading';

  @override
  String get correctDemo =>
      'Correcting the values is not part of this demo yet.';

  @override
  String get demoTrace => 'Demo: synthetic ECG';

  @override
  String get enlarge => 'Enlarge';

  @override
  String get close => 'Close';

  @override
  String get today => 'Today';

  @override
  String get yesterday => 'Yesterday';

  @override
  String get caseNotFound => 'This case is not on this phone.';

  @override
  String get checkTitle => 'Check the photo';

  @override
  String get overlayLegend => 'Blue line: what the app read from the paper';

  @override
  String get qualityGood => 'Photo quality is good.';

  @override
  String get qualityPoor => 'The photo is hard to read. Please retake it.';

  @override
  String get paperSpeed => 'Paper speed';

  @override
  String get gain => 'Gain';

  @override
  String get leadsFound => 'Leads found';

  @override
  String get layout => 'Layout';

  @override
  String get notFound => 'not found';

  @override
  String get correctValues => 'Values wrong? Correct them';

  @override
  String get retake => 'Retake';

  @override
  String get usePhoto => 'Continue';

  @override
  String get patientTitle => 'About the patient';

  @override
  String get patientSub => 'Optional, but it makes the advice safer.';

  @override
  String get symptomsQ => 'Symptoms now';

  @override
  String get symChestPain => 'Chest pain';

  @override
  String get symBreathless => 'Short of breath';

  @override
  String get symFainting => 'Fainting';

  @override
  String get symPalpitations => 'Palpitations';

  @override
  String get symWeakness => 'Weakness, dizziness';

  @override
  String get sex => 'Sex';

  @override
  String get age => 'Age';

  @override
  String get ageUnder40 => 'Under 40';

  @override
  String get age40to64 => '40–64';

  @override
  String get age65plus => '65+';

  @override
  String get noNameNote =>
      'No name or ID is needed. Do not photograph the patient\'s name.';

  @override
  String get analysing => 'Analysing…';

  @override
  String get onDevice => 'Demo: nothing is analysed';

  @override
  String get procPhoto => 'Straightening the photo';

  @override
  String get procTrace => 'Reading the trace';

  @override
  String get procRhythm => 'Checking rhythm and patterns';

  @override
  String get procReport => 'Preparing advice';

  @override
  String get result => 'Result';

  @override
  String get done => 'Done';

  @override
  String get savePdf => 'Save PDF';

  @override
  String get pdfReady => 'PDF ready to share or save.';

  @override
  String get pdfFailed => 'Could not create the PDF. Try again.';

  @override
  String get urgencyRed => 'Urgent — act now';

  @override
  String get urgencyAmber => 'Needs a doctor\'s review';

  @override
  String get urgencyGreen => 'No urgent pattern';

  @override
  String get urgencyGrey => 'No result';

  @override
  String get whatToDo => 'What to do';

  @override
  String get findings => 'What the app found';

  @override
  String get suspected => 'suspected';

  @override
  String get ecgTrace => 'ECG (lead II)';

  @override
  String get highlightLegend => 'Highlighted: where the pattern was found';

  @override
  String get technical => 'Check these values';

  @override
  String get imageQuality => 'Image quality';

  @override
  String get caseId => 'Case';

  @override
  String get sendToExpert => 'Send to an expert';

  @override
  String get send => 'Send';

  @override
  String get cancel => 'Cancel';

  @override
  String get forwardConsent =>
      'The ECG photo, the result, age and sex will be sent to the expert centre. No name is sent. The patient has agreed.';

  @override
  String get forwardSent => 'Sent to the expert centre.';

  @override
  String get forwardQueued =>
      'No internet. It will be sent automatically when online.';

  @override
  String get disclaimerResult =>
      'Not a diagnosis. A green result does not exclude disease. If the patient is unwell, act per protocol and call for help.';

  @override
  String get noticeRhythmOnly =>
      'Only rhythm was assessed. Heart attack signs and bundle branch blocks cannot be assessed from this strip.';

  @override
  String get noticeAf =>
      'Suspected atrial fibrillation. Confirmation needs an ECG of more than 30 s and a clinician.';

  @override
  String get noticeAcs =>
      'An ECG alone cannot exclude acute coronary syndrome; troponin and clinical assessment are needed.';

  @override
  String get pendingReview => 'pending cardiologist review';

  @override
  String get language => 'Language';

  @override
  String get kyDraftNote =>
      'Kyrgyz translation is a draft. A medical reviewer has not checked it yet. If in doubt, check the Russian text.';

  @override
  String get account => 'Account';

  @override
  String get dataAndPrivacy => 'Data and privacy';

  @override
  String get about => 'About the app';

  @override
  String get showIntro => 'Show the introduction again';

  @override
  String get whatWeStore => 'What is stored';

  @override
  String get dataText =>
      'On this phone: the result, lead II, age group, sex and symptoms for the last 50 cases. The photo is not kept. No names or ID numbers. For the analysis the photo goes to the analysis server on this computer, which does not keep it. Age, sex and symptoms are not sent.';

  @override
  String get limitations => 'Limitations';

  @override
  String get limitationsText =>
      'Not yet tested on Kyrgyz ECG paper. May miss emergencies. Photo quality affects the result. Short strips allow only rhythm assessment.';

  @override
  String get demoBanner => 'DEMO: invented case, no real analysis';

  @override
  String get demoTag => 'Demo';

  @override
  String get useDemo => 'Open a demo sheet';

  @override
  String get demoOnline => 'Demo: pretend that the phone is online';

  @override
  String get testModeNote =>
      'Test mode: the server returns readings saved earlier.';

  @override
  String get serverTitle => 'Analysis server';

  @override
  String get serverAddress => 'Address';

  @override
  String get serverHint =>
      'Only a server on this computer: 127.0.0.1 or localhost, and 10.0.2.2 in the Android emulator.';

  @override
  String get serverNotAllowed =>
      'This address is not allowed. The old one stays.';

  @override
  String get serverCheck => 'Save and check';

  @override
  String get serverReady => 'Server ready';

  @override
  String get serverTest => 'Server: test mode';

  @override
  String get serverLoading => 'Server starting';

  @override
  String get serverFailed => 'Server: model error';

  @override
  String get serverDown => 'No server';

  @override
  String get readingPhoto =>
      'The server is reading the photo. This can take a minute.';

  @override
  String get cornersFound =>
      'The server found these corners. Move them only if they are wrong.';

  @override
  String get cornersNotFound =>
      'The server did not find the ECG grid. Put the points on its corners yourself, or retake the photo.';

  @override
  String get tryAgain => 'Try again';

  @override
  String get failKept =>
      'There is no result yet. The photo and your answers are kept.';

  @override
  String get failUnreachable =>
      'The analysis server does not answer. Start it on the computer, then try again.';

  @override
  String get failTimeout => 'The server took too long to answer.';

  @override
  String get failBusy =>
      'The server is busy with other photos. Wait a few seconds.';

  @override
  String get failLoading => 'The server is still starting. Wait a minute.';

  @override
  String get failModel =>
      'The server could not load its model. Look at the server window on the computer.';

  @override
  String get failBroken =>
      'The answer of the server is damaged or incomplete, so it is not shown.';

  @override
  String get failPhoto =>
      'This file cannot be read. Choose a JPEG or PNG photo.';

  @override
  String get failTooLarge =>
      'This photo is too large: 20 MB or 60 megapixels at most.';

  @override
  String get failCorners =>
      'The server cannot use these corners. Go back and correct them.';

  @override
  String get failServer => 'The server reported an error.';

  @override
  String get failStep =>
      'Part of the analysis failed on the server. The photo may be fine.';

  @override
  String get testPagesOnly =>
      'Test version: printed test pages only. No real patient ECG.';

  @override
  String get welcomeBodyTest =>
      'Take a photo of a printed test page. The app shows how urgent the ECG may be and what to do next. The photo goes over the internet to the test server of the project, which reads it and does not keep it.';

  @override
  String get dataTextTest =>
      'On this phone: the result, lead II, age group, sex and symptoms for the last 50 cases. The photo is not kept. No names or ID numbers. For the analysis the photo goes over the internet to the test server of the project, which does not keep it. The internet service in between may technically be able to see it: use printed test pages only. Age, sex and symptoms are not sent.';

  @override
  String get serverFixed =>
      'Test server of the project. This version uses no other address.';

  @override
  String get serverLogin => 'Log in again';

  @override
  String get failLogin =>
      'The login has ended. Reload the page and log in, then take the photo again.';

  @override
  String get failTooOften => 'Too many photos in a short time. Wait a minute.';

  @override
  String get failUnreachableTest =>
      'The test server does not answer. It works only during the agreed session. Try again, or reload the page.';

  @override
  String get failModelTest =>
      'The server could not load its model. Tell the person who runs the test.';

  @override
  String get whyNoPage =>
      'No ECG sheet was found. Put the whole sheet in the frame, on a dark background.';

  @override
  String get whyCutOff =>
      'Part of the sheet is outside the photo. Keep all four corners in the frame.';

  @override
  String get whyTooSmall => 'The sheet is too small in the photo. Move closer.';

  @override
  String get whyBlurry =>
      'The photo is blurred. Hold the phone still until it is in focus.';

  @override
  String get whyTooDark => 'The photo is too dark. Add light.';

  @override
  String get whyGlare =>
      'The paper reflects light. Turn off the flash or change the angle.';

  @override
  String get whyUnevenLight =>
      'A shadow covers part of the sheet. Use even light.';

  @override
  String get whyUpsideDown =>
      'The sheet is upside down. Turn it, then retake the photo.';

  @override
  String get whyLeadsMissing =>
      'Some leads could not be read. Flatten the sheet and take the photo from closer.';

  @override
  String get whySignalImplausible =>
      'What was read does not look like an ECG trace. Check the corners, or retake the photo.';

  @override
  String get whyUnsupportedLayout =>
      'The rows of the ECG are not where the app expects them. Flatten the sheet and check the corners. The app reads sheets with 3 rows of 4 leads and lead II below.';

  @override
  String get whyOther => 'The photo did not pass the check. Retake it.';

  @override
  String get alarmInPoorPhoto =>
      'The app found something in this photo that may be urgent. Look at the result first, then retake the photo.';

  @override
  String get retakeToo =>
      'The photo is hard to read. Act on this result, and also take a new photo.';

  @override
  String get patternsUnavailable =>
      'Heart attack signs and other patterns were NOT checked: this part of the server did not work. Only the rhythm was checked.';

  @override
  String get assumed => 'assumed, not measured';

  @override
  String get photoGood => 'readable';

  @override
  String get photoPoor => 'hard to read';

  @override
  String get realTrace => 'Read from the photo. Compare it with the paper.';

  @override
  String get noTrace => 'Lead II was not read, so there is no trace to show.';

  @override
  String get showResult => 'Show the result';

  @override
  String get sendNotBuilt =>
      'The app cannot send cases yet, and nothing was sent. Save the PDF and send it in your usual way. It holds no name.';

  @override
  String leadsRead(int n) {
    return '$n of 12';
  }

  @override
  String leadsNotRead(String list) {
    return 'Not read: $list';
  }

  @override
  String bpm(int n) {
    return '$n/min';
  }

  @override
  String ageYears(int n) {
    return '$n y';
  }

  @override
  String pendingSync(int n) {
    String _temp0 = intl.Intl.pluralLogic(
      n,
      locale: localeName,
      other: '$n cases are waiting for internet',
      one: '1 case is waiting for internet',
    );
    return '$_temp0';
  }

  @override
  String stepOf(int a, int b) {
    return 'Step $a of $b';
  }

  @override
  String symptomsOverride(String list) {
    return 'Symptoms reported: $list. The patient may need urgent care whatever the ECG shows — act per protocol.';
  }

  @override
  String versions(String app, String model, String date) {
    return 'App $app · Model $model · Protocol texts $date';
  }
}
