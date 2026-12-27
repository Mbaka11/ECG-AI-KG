import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:intl/intl.dart' as intl;

import 'app_localizations_en.dart';
import 'app_localizations_ky.dart';
import 'app_localizations_ru.dart';

// ignore_for_file: type=lint

/// Callers can lookup localized strings with an instance of AppLocalizations
/// returned by `AppLocalizations.of(context)`.
///
/// Applications need to include `AppLocalizations.delegate()` in their app's
/// `localizationDelegates` list, and the locales they support in the app's
/// `supportedLocales` list. For example:
///
/// ```dart
/// import 'l10n/app_localizations.dart';
///
/// return MaterialApp(
///   localizationsDelegates: AppLocalizations.localizationsDelegates,
///   supportedLocales: AppLocalizations.supportedLocales,
///   home: MyApplicationHome(),
/// );
/// ```
///
/// ## Update pubspec.yaml
///
/// Please make sure to update your pubspec.yaml to include the following
/// packages:
///
/// ```yaml
/// dependencies:
///   # Internationalization support.
///   flutter_localizations:
///     sdk: flutter
///   intl: any # Use the pinned version from flutter_localizations
///
///   # Rest of dependencies
/// ```
///
/// ## iOS Applications
///
/// iOS applications define key application metadata, including supported
/// locales, in an Info.plist file that is built into the application bundle.
/// To configure the locales supported by your app, you’ll need to edit this
/// file.
///
/// First, open your project’s ios/Runner.xcworkspace Xcode workspace file.
/// Then, in the Project Navigator, open the Info.plist file under the Runner
/// project’s Runner folder.
///
/// Next, select the Information Property List item, select Add Item from the
/// Editor menu, then select Localizations from the pop-up menu.
///
/// Select and expand the newly-created Localizations item then, for each
/// locale your application supports, add a new item and select the locale
/// you wish to add from the pop-up menu in the Value field. This list should
/// be consistent with the languages listed in the AppLocalizations.supportedLocales
/// property.
abstract class AppLocalizations {
  AppLocalizations(String locale)
    : localeName = intl.Intl.canonicalizedLocale(locale.toString());

  final String localeName;

  static AppLocalizations of(BuildContext context) {
    return Localizations.of<AppLocalizations>(context, AppLocalizations)!;
  }

  static const LocalizationsDelegate<AppLocalizations> delegate =
      _AppLocalizationsDelegate();

  /// A list of this localizations delegate along with the default localizations
  /// delegates.
  ///
  /// Returns a list of localizations delegates containing this delegate along with
  /// GlobalMaterialLocalizations.delegate, GlobalCupertinoLocalizations.delegate,
  /// and GlobalWidgetsLocalizations.delegate.
  ///
  /// Additional delegates can be added by appending to this list in
  /// MaterialApp. This list does not have to be used at all if a custom list
  /// of delegates is preferred or required.
  static const List<LocalizationsDelegate<dynamic>> localizationsDelegates =
      <LocalizationsDelegate<dynamic>>[
        delegate,
        GlobalMaterialLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
      ];

  /// A list of this localizations delegate's supported locales.
  static const List<Locale> supportedLocales = <Locale>[
    Locale('en'),
    Locale('ky'),
    Locale('ru'),
  ];

  /// No description provided for @navHome.
  ///
  /// In en, this message translates to:
  /// **'Home'**
  String get navHome;

  /// No description provided for @history.
  ///
  /// In en, this message translates to:
  /// **'History'**
  String get history;

  /// No description provided for @settings.
  ///
  /// In en, this message translates to:
  /// **'Settings'**
  String get settings;

  /// No description provided for @welcomeTitle.
  ///
  /// In en, this message translates to:
  /// **'ECG reading help'**
  String get welcomeTitle;

  /// No description provided for @welcomeBody.
  ///
  /// In en, this message translates to:
  /// **'Take a photo of a paper ECG. The app shows how urgent it may be and what to do next. An analysis server on this computer reads the photo; without it only the demo cases work.'**
  String get welcomeBody;

  /// No description provided for @researchTitle.
  ///
  /// In en, this message translates to:
  /// **'Research prototype'**
  String get researchTitle;

  /// No description provided for @disclaimerFirstLaunch.
  ///
  /// In en, this message translates to:
  /// **'Research prototype. Decision support for a trained health worker. Not a diagnosis. Does not replace clinical judgement or a cardiologist.'**
  String get disclaimerFirstLaunch;

  /// No description provided for @iUnderstand.
  ///
  /// In en, this message translates to:
  /// **'I understand'**
  String get iUnderstand;

  /// No description provided for @start.
  ///
  /// In en, this message translates to:
  /// **'Start'**
  String get start;

  /// No description provided for @newEcg.
  ///
  /// In en, this message translates to:
  /// **'New ECG'**
  String get newEcg;

  /// No description provided for @newEcgSub.
  ///
  /// In en, this message translates to:
  /// **'Photograph the paper ECG'**
  String get newEcgSub;

  /// No description provided for @fromGallery.
  ///
  /// In en, this message translates to:
  /// **'From gallery'**
  String get fromGallery;

  /// No description provided for @howToPhoto.
  ///
  /// In en, this message translates to:
  /// **'How to take a photo'**
  String get howToPhoto;

  /// No description provided for @recentCases.
  ///
  /// In en, this message translates to:
  /// **'Recent'**
  String get recentCases;

  /// No description provided for @seeAll.
  ///
  /// In en, this message translates to:
  /// **'See all'**
  String get seeAll;

  /// No description provided for @noCases.
  ///
  /// In en, this message translates to:
  /// **'No cases yet. Your ECGs will appear here.'**
  String get noCases;

  /// No description provided for @historyHint.
  ///
  /// In en, this message translates to:
  /// **'Cases are kept on this phone (last 50).'**
  String get historyHint;

  /// No description provided for @syncSynced.
  ///
  /// In en, this message translates to:
  /// **'Sent'**
  String get syncSynced;

  /// No description provided for @syncPending.
  ///
  /// In en, this message translates to:
  /// **'Waiting for internet'**
  String get syncPending;

  /// No description provided for @syncLocal.
  ///
  /// In en, this message translates to:
  /// **'Only on this phone'**
  String get syncLocal;

  /// No description provided for @sexF.
  ///
  /// In en, this message translates to:
  /// **'Woman'**
  String get sexF;

  /// No description provided for @sexM.
  ///
  /// In en, this message translates to:
  /// **'Man'**
  String get sexM;

  /// No description provided for @guideTitle.
  ///
  /// In en, this message translates to:
  /// **'Before the photo'**
  String get guideTitle;

  /// No description provided for @tipFlat.
  ///
  /// In en, this message translates to:
  /// **'Flatten the sheet'**
  String get tipFlat;

  /// No description provided for @tipFlatSub.
  ///
  /// In en, this message translates to:
  /// **'A fold hides the trace. This is the main reason a photo cannot be read.'**
  String get tipFlatSub;

  /// No description provided for @tipDark.
  ///
  /// In en, this message translates to:
  /// **'Plain dark background'**
  String get tipDark;

  /// No description provided for @tipDarkSub.
  ///
  /// In en, this message translates to:
  /// **'Put the sheet on a dark table or cloth.'**
  String get tipDarkSub;

  /// No description provided for @tipCorners.
  ///
  /// In en, this message translates to:
  /// **'All four corners visible'**
  String get tipCorners;

  /// No description provided for @tipCornersSub.
  ///
  /// In en, this message translates to:
  /// **'Turn the sheet sideways. Hold the phone straight above it.'**
  String get tipCornersSub;

  /// No description provided for @tipLight.
  ///
  /// In en, this message translates to:
  /// **'Good light, no shadow'**
  String get tipLight;

  /// No description provided for @tipLightSub.
  ///
  /// In en, this message translates to:
  /// **'Daylight, no flash. Keep the colour: no black-and-white filter.'**
  String get tipLightSub;

  /// No description provided for @newEcgSubFile.
  ///
  /// In en, this message translates to:
  /// **'Choose a photo of the paper ECG'**
  String get newEcgSubFile;

  /// No description provided for @chooseFile.
  ///
  /// In en, this message translates to:
  /// **'Choose a photo file'**
  String get chooseFile;

  /// No description provided for @chooseFileHint.
  ///
  /// In en, this message translates to:
  /// **'Take the photo with a phone, copy it to this computer, then choose the file (JPEG or PNG).'**
  String get chooseFileHint;

  /// No description provided for @openCamera.
  ///
  /// In en, this message translates to:
  /// **'Open camera'**
  String get openCamera;

  /// No description provided for @cameraHint.
  ///
  /// In en, this message translates to:
  /// **'All four corners inside the frame'**
  String get cameraHint;

  /// No description provided for @takePhoto.
  ///
  /// In en, this message translates to:
  /// **'Take photo'**
  String get takePhoto;

  /// No description provided for @hintFlat.
  ///
  /// In en, this message translates to:
  /// **'Flat'**
  String get hintFlat;

  /// No description provided for @hintDark.
  ///
  /// In en, this message translates to:
  /// **'Dark background'**
  String get hintDark;

  /// No description provided for @hintSideways.
  ///
  /// In en, this message translates to:
  /// **'Sideways'**
  String get hintSideways;

  /// No description provided for @gallery.
  ///
  /// In en, this message translates to:
  /// **'Gallery'**
  String get gallery;

  /// No description provided for @photoUnreadable.
  ///
  /// In en, this message translates to:
  /// **'This photo could not be opened. Choose another one.'**
  String get photoUnreadable;

  /// No description provided for @sampleSt.
  ///
  /// In en, this message translates to:
  /// **'Demo: ST'**
  String get sampleSt;

  /// No description provided for @sampleAf.
  ///
  /// In en, this message translates to:
  /// **'Demo: AF'**
  String get sampleAf;

  /// No description provided for @sampleSinus.
  ///
  /// In en, this message translates to:
  /// **'Demo: sinus'**
  String get sampleSinus;

  /// No description provided for @samplePoor.
  ///
  /// In en, this message translates to:
  /// **'Demo: folded sheet'**
  String get samplePoor;

  /// No description provided for @cropTitle.
  ///
  /// In en, this message translates to:
  /// **'Check the corners'**
  String get cropTitle;

  /// No description provided for @cropHelp.
  ///
  /// In en, this message translates to:
  /// **'The four points must sit on the corners of the ECG grid. Drag a point, or tap it and then tap the right place.'**
  String get cropHelp;

  /// No description provided for @cropStub.
  ///
  /// In en, this message translates to:
  /// **'Demo: this sheet is drawn, and its corners are already known.'**
  String get cropStub;

  /// No description provided for @cropReset.
  ///
  /// In en, this message translates to:
  /// **'Reset'**
  String get cropReset;

  /// No description provided for @cropPreview.
  ///
  /// In en, this message translates to:
  /// **'Flattened page'**
  String get cropPreview;

  /// No description provided for @cropInvalid.
  ///
  /// In en, this message translates to:
  /// **'The points are in the wrong order. Move them back to the corners.'**
  String get cropInvalid;

  /// No description provided for @cornerTl.
  ///
  /// In en, this message translates to:
  /// **'Top left corner'**
  String get cornerTl;

  /// No description provided for @cornerTr.
  ///
  /// In en, this message translates to:
  /// **'Top right corner'**
  String get cornerTr;

  /// No description provided for @cornerBr.
  ///
  /// In en, this message translates to:
  /// **'Bottom right corner'**
  String get cornerBr;

  /// No description provided for @cornerBl.
  ///
  /// In en, this message translates to:
  /// **'Bottom left corner'**
  String get cornerBl;

  /// No description provided for @foldAsk.
  ///
  /// In en, this message translates to:
  /// **'Folded or curled paper? Flatten it and take the photo again.'**
  String get foldAsk;

  /// No description provided for @qualityFold.
  ///
  /// In en, this message translates to:
  /// **'A fold hides part of the trace. Flatten the sheet, then retake the photo.'**
  String get qualityFold;

  /// No description provided for @viewPaper.
  ///
  /// In en, this message translates to:
  /// **'Paper'**
  String get viewPaper;

  /// No description provided for @viewReading.
  ///
  /// In en, this message translates to:
  /// **'App reading'**
  String get viewReading;

  /// No description provided for @correctDemo.
  ///
  /// In en, this message translates to:
  /// **'Correcting the values is not part of this demo yet.'**
  String get correctDemo;

  /// No description provided for @demoTrace.
  ///
  /// In en, this message translates to:
  /// **'Demo: synthetic ECG'**
  String get demoTrace;

  /// No description provided for @enlarge.
  ///
  /// In en, this message translates to:
  /// **'Enlarge'**
  String get enlarge;

  /// No description provided for @close.
  ///
  /// In en, this message translates to:
  /// **'Close'**
  String get close;

  /// No description provided for @today.
  ///
  /// In en, this message translates to:
  /// **'Today'**
  String get today;

  /// No description provided for @yesterday.
  ///
  /// In en, this message translates to:
  /// **'Yesterday'**
  String get yesterday;

  /// No description provided for @caseNotFound.
  ///
  /// In en, this message translates to:
  /// **'This case is not on this phone.'**
  String get caseNotFound;

  /// No description provided for @checkTitle.
  ///
  /// In en, this message translates to:
  /// **'Check the photo'**
  String get checkTitle;

  /// No description provided for @overlayLegend.
  ///
  /// In en, this message translates to:
  /// **'Blue line: what the app read from the paper'**
  String get overlayLegend;

  /// No description provided for @qualityGood.
  ///
  /// In en, this message translates to:
  /// **'Photo quality is good.'**
  String get qualityGood;

  /// No description provided for @qualityPoor.
  ///
  /// In en, this message translates to:
  /// **'The photo is hard to read. Please retake it.'**
  String get qualityPoor;

  /// No description provided for @paperSpeed.
  ///
  /// In en, this message translates to:
  /// **'Paper speed'**
  String get paperSpeed;

  /// No description provided for @gain.
  ///
  /// In en, this message translates to:
  /// **'Gain'**
  String get gain;

  /// No description provided for @leadsFound.
  ///
  /// In en, this message translates to:
  /// **'Leads found'**
  String get leadsFound;

  /// No description provided for @layout.
  ///
  /// In en, this message translates to:
  /// **'Layout'**
  String get layout;

  /// No description provided for @notFound.
  ///
  /// In en, this message translates to:
  /// **'not found'**
  String get notFound;

  /// No description provided for @correctValues.
  ///
  /// In en, this message translates to:
  /// **'Values wrong? Correct them'**
  String get correctValues;

  /// No description provided for @retake.
  ///
  /// In en, this message translates to:
  /// **'Retake'**
  String get retake;

  /// No description provided for @usePhoto.
  ///
  /// In en, this message translates to:
  /// **'Continue'**
  String get usePhoto;

  /// No description provided for @patientTitle.
  ///
  /// In en, this message translates to:
  /// **'About the patient'**
  String get patientTitle;

  /// No description provided for @patientSub.
  ///
  /// In en, this message translates to:
  /// **'Optional, but it makes the advice safer.'**
  String get patientSub;

  /// No description provided for @symptomsQ.
  ///
  /// In en, this message translates to:
  /// **'Symptoms now'**
  String get symptomsQ;

  /// No description provided for @symChestPain.
  ///
  /// In en, this message translates to:
  /// **'Chest pain'**
  String get symChestPain;

  /// No description provided for @symBreathless.
  ///
  /// In en, this message translates to:
  /// **'Short of breath'**
  String get symBreathless;

  /// No description provided for @symFainting.
  ///
  /// In en, this message translates to:
  /// **'Fainting'**
  String get symFainting;

  /// No description provided for @symPalpitations.
  ///
  /// In en, this message translates to:
  /// **'Palpitations'**
  String get symPalpitations;

  /// No description provided for @symWeakness.
  ///
  /// In en, this message translates to:
  /// **'Weakness, dizziness'**
  String get symWeakness;

  /// No description provided for @sex.
  ///
  /// In en, this message translates to:
  /// **'Sex'**
  String get sex;

  /// No description provided for @age.
  ///
  /// In en, this message translates to:
  /// **'Age'**
  String get age;

  /// No description provided for @ageUnder40.
  ///
  /// In en, this message translates to:
  /// **'Under 40'**
  String get ageUnder40;

  /// No description provided for @age40to64.
  ///
  /// In en, this message translates to:
  /// **'40–64'**
  String get age40to64;

  /// No description provided for @age65plus.
  ///
  /// In en, this message translates to:
  /// **'65+'**
  String get age65plus;

  /// No description provided for @noNameNote.
  ///
  /// In en, this message translates to:
  /// **'No name or ID is needed. Do not photograph the patient\'s name.'**
  String get noNameNote;

  /// No description provided for @analysing.
  ///
  /// In en, this message translates to:
  /// **'Analysing…'**
  String get analysing;

  /// No description provided for @onDevice.
  ///
  /// In en, this message translates to:
  /// **'Demo: nothing is analysed'**
  String get onDevice;

  /// No description provided for @procPhoto.
  ///
  /// In en, this message translates to:
  /// **'Straightening the photo'**
  String get procPhoto;

  /// No description provided for @procTrace.
  ///
  /// In en, this message translates to:
  /// **'Reading the trace'**
  String get procTrace;

  /// No description provided for @procRhythm.
  ///
  /// In en, this message translates to:
  /// **'Checking rhythm and patterns'**
  String get procRhythm;

  /// No description provided for @procReport.
  ///
  /// In en, this message translates to:
  /// **'Preparing advice'**
  String get procReport;

  /// No description provided for @result.
  ///
  /// In en, this message translates to:
  /// **'Result'**
  String get result;

  /// No description provided for @done.
  ///
  /// In en, this message translates to:
  /// **'Done'**
  String get done;

  /// No description provided for @savePdf.
  ///
  /// In en, this message translates to:
  /// **'Save PDF'**
  String get savePdf;

  /// No description provided for @pdfReady.
  ///
  /// In en, this message translates to:
  /// **'PDF ready to share or save.'**
  String get pdfReady;

  /// No description provided for @pdfFailed.
  ///
  /// In en, this message translates to:
  /// **'Could not create the PDF. Try again.'**
  String get pdfFailed;

  /// No description provided for @urgencyRed.
  ///
  /// In en, this message translates to:
  /// **'Urgent — act now'**
  String get urgencyRed;

  /// No description provided for @urgencyAmber.
  ///
  /// In en, this message translates to:
  /// **'Needs a doctor\'s review'**
  String get urgencyAmber;

  /// No description provided for @urgencyGreen.
  ///
  /// In en, this message translates to:
  /// **'No urgent pattern'**
  String get urgencyGreen;

  /// No description provided for @urgencyGrey.
  ///
  /// In en, this message translates to:
  /// **'No result'**
  String get urgencyGrey;

  /// No description provided for @whatToDo.
  ///
  /// In en, this message translates to:
  /// **'What to do'**
  String get whatToDo;

  /// No description provided for @findings.
  ///
  /// In en, this message translates to:
  /// **'What the app found'**
  String get findings;

  /// No description provided for @suspected.
  ///
  /// In en, this message translates to:
  /// **'suspected'**
  String get suspected;

  /// No description provided for @ecgTrace.
  ///
  /// In en, this message translates to:
  /// **'ECG (lead II)'**
  String get ecgTrace;

  /// No description provided for @highlightLegend.
  ///
  /// In en, this message translates to:
  /// **'Highlighted: where the pattern was found'**
  String get highlightLegend;

  /// No description provided for @technical.
  ///
  /// In en, this message translates to:
  /// **'Check these values'**
  String get technical;

  /// No description provided for @imageQuality.
  ///
  /// In en, this message translates to:
  /// **'Image quality'**
  String get imageQuality;

  /// No description provided for @caseId.
  ///
  /// In en, this message translates to:
  /// **'Case'**
  String get caseId;

  /// No description provided for @sendToExpert.
  ///
  /// In en, this message translates to:
  /// **'Send to an expert'**
  String get sendToExpert;

  /// No description provided for @send.
  ///
  /// In en, this message translates to:
  /// **'Send'**
  String get send;

  /// No description provided for @cancel.
  ///
  /// In en, this message translates to:
  /// **'Cancel'**
  String get cancel;

  /// No description provided for @forwardConsent.
  ///
  /// In en, this message translates to:
  /// **'The ECG photo, the result, age and sex will be sent to the expert centre. No name is sent. The patient has agreed.'**
  String get forwardConsent;

  /// No description provided for @forwardSent.
  ///
  /// In en, this message translates to:
  /// **'Sent to the expert centre.'**
  String get forwardSent;

  /// No description provided for @forwardQueued.
  ///
  /// In en, this message translates to:
  /// **'No internet. It will be sent automatically when online.'**
  String get forwardQueued;

  /// No description provided for @disclaimerResult.
  ///
  /// In en, this message translates to:
  /// **'Not a diagnosis. A green result does not exclude disease. If the patient is unwell, act per protocol and call for help.'**
  String get disclaimerResult;

  /// No description provided for @noticeRhythmOnly.
  ///
  /// In en, this message translates to:
  /// **'Only rhythm was assessed. Heart attack signs and bundle branch blocks cannot be assessed from this strip.'**
  String get noticeRhythmOnly;

  /// No description provided for @noticeAf.
  ///
  /// In en, this message translates to:
  /// **'Suspected atrial fibrillation. Confirmation needs an ECG of more than 30 s and a clinician.'**
  String get noticeAf;

  /// No description provided for @noticeAcs.
  ///
  /// In en, this message translates to:
  /// **'An ECG alone cannot exclude acute coronary syndrome; troponin and clinical assessment are needed.'**
  String get noticeAcs;

  /// No description provided for @pendingReview.
  ///
  /// In en, this message translates to:
  /// **'pending cardiologist review'**
  String get pendingReview;

  /// No description provided for @language.
  ///
  /// In en, this message translates to:
  /// **'Language'**
  String get language;

  /// No description provided for @kyDraftNote.
  ///
  /// In en, this message translates to:
  /// **'Kyrgyz translation is a draft. A medical reviewer has not checked it yet. If in doubt, check the Russian text.'**
  String get kyDraftNote;

  /// No description provided for @account.
  ///
  /// In en, this message translates to:
  /// **'Account'**
  String get account;

  /// No description provided for @dataAndPrivacy.
  ///
  /// In en, this message translates to:
  /// **'Data and privacy'**
  String get dataAndPrivacy;

  /// No description provided for @about.
  ///
  /// In en, this message translates to:
  /// **'About the app'**
  String get about;

  /// No description provided for @showIntro.
  ///
  /// In en, this message translates to:
  /// **'Show the introduction again'**
  String get showIntro;

  /// No description provided for @whatWeStore.
  ///
  /// In en, this message translates to:
  /// **'What is stored'**
  String get whatWeStore;

  /// No description provided for @dataText.
  ///
  /// In en, this message translates to:
  /// **'On this phone: the result, lead II, age group, sex and symptoms for the last 50 cases. The photo is not kept. No names or ID numbers. For the analysis the photo goes to the analysis server on this computer, which does not keep it. Age, sex and symptoms are not sent.'**
  String get dataText;

  /// No description provided for @limitations.
  ///
  /// In en, this message translates to:
  /// **'Limitations'**
  String get limitations;

  /// No description provided for @limitationsText.
  ///
  /// In en, this message translates to:
  /// **'Not yet tested on Kyrgyz ECG paper. May miss emergencies. Photo quality affects the result. Short strips allow only rhythm assessment.'**
  String get limitationsText;

  /// No description provided for @demoBanner.
  ///
  /// In en, this message translates to:
  /// **'DEMO: invented case, no real analysis'**
  String get demoBanner;

  /// No description provided for @demoTag.
  ///
  /// In en, this message translates to:
  /// **'Demo'**
  String get demoTag;

  /// No description provided for @useDemo.
  ///
  /// In en, this message translates to:
  /// **'Open a demo sheet'**
  String get useDemo;

  /// No description provided for @demoOnline.
  ///
  /// In en, this message translates to:
  /// **'Demo: pretend that the phone is online'**
  String get demoOnline;

  /// No description provided for @testModeNote.
  ///
  /// In en, this message translates to:
  /// **'Test mode: the server returns readings saved earlier.'**
  String get testModeNote;

  /// No description provided for @serverTitle.
  ///
  /// In en, this message translates to:
  /// **'Analysis server'**
  String get serverTitle;

  /// No description provided for @serverAddress.
  ///
  /// In en, this message translates to:
  /// **'Address'**
  String get serverAddress;

  /// No description provided for @serverHint.
  ///
  /// In en, this message translates to:
  /// **'Only a server on this computer: 127.0.0.1 or localhost, and 10.0.2.2 in the Android emulator.'**
  String get serverHint;

  /// No description provided for @serverNotAllowed.
  ///
  /// In en, this message translates to:
  /// **'This address is not allowed. The old one stays.'**
  String get serverNotAllowed;

  /// No description provided for @serverCheck.
  ///
  /// In en, this message translates to:
  /// **'Save and check'**
  String get serverCheck;

  /// No description provided for @serverReady.
  ///
  /// In en, this message translates to:
  /// **'Server ready'**
  String get serverReady;

  /// No description provided for @serverTest.
  ///
  /// In en, this message translates to:
  /// **'Server: test mode'**
  String get serverTest;

  /// No description provided for @serverLoading.
  ///
  /// In en, this message translates to:
  /// **'Server starting'**
  String get serverLoading;

  /// No description provided for @serverFailed.
  ///
  /// In en, this message translates to:
  /// **'Server: model error'**
  String get serverFailed;

  /// No description provided for @serverDown.
  ///
  /// In en, this message translates to:
  /// **'No server'**
  String get serverDown;

  /// No description provided for @readingPhoto.
  ///
  /// In en, this message translates to:
  /// **'The server is reading the photo. This can take a minute.'**
  String get readingPhoto;

  /// No description provided for @cornersFound.
  ///
  /// In en, this message translates to:
  /// **'The server found these corners. Move them only if they are wrong.'**
  String get cornersFound;

  /// No description provided for @cornersNotFound.
  ///
  /// In en, this message translates to:
  /// **'The server did not find the ECG grid. Put the points on its corners yourself, or retake the photo.'**
  String get cornersNotFound;

  /// No description provided for @tryAgain.
  ///
  /// In en, this message translates to:
  /// **'Try again'**
  String get tryAgain;

  /// No description provided for @failKept.
  ///
  /// In en, this message translates to:
  /// **'There is no result yet. The photo and your answers are kept.'**
  String get failKept;

  /// No description provided for @failUnreachable.
  ///
  /// In en, this message translates to:
  /// **'The analysis server does not answer. Start it on the computer, then try again.'**
  String get failUnreachable;

  /// No description provided for @failTimeout.
  ///
  /// In en, this message translates to:
  /// **'The server took too long to answer.'**
  String get failTimeout;

  /// No description provided for @failBusy.
  ///
  /// In en, this message translates to:
  /// **'The server is busy with other photos. Wait a few seconds.'**
  String get failBusy;

  /// No description provided for @failLoading.
  ///
  /// In en, this message translates to:
  /// **'The server is still starting. Wait a minute.'**
  String get failLoading;

  /// No description provided for @failModel.
  ///
  /// In en, this message translates to:
  /// **'The server could not load its model. Look at the server window on the computer.'**
  String get failModel;

  /// No description provided for @failBroken.
  ///
  /// In en, this message translates to:
  /// **'The answer of the server is damaged or incomplete, so it is not shown.'**
  String get failBroken;

  /// No description provided for @failPhoto.
  ///
  /// In en, this message translates to:
  /// **'This file cannot be read. Choose a JPEG or PNG photo.'**
  String get failPhoto;

  /// No description provided for @failTooLarge.
  ///
  /// In en, this message translates to:
  /// **'This photo is too large: 20 MB or 60 megapixels at most.'**
  String get failTooLarge;

  /// No description provided for @failCorners.
  ///
  /// In en, this message translates to:
  /// **'The server cannot use these corners. Go back and correct them.'**
  String get failCorners;

  /// No description provided for @failServer.
  ///
  /// In en, this message translates to:
  /// **'The server reported an error.'**
  String get failServer;

  /// No description provided for @failStep.
  ///
  /// In en, this message translates to:
  /// **'Part of the analysis failed on the server. The photo may be fine.'**
  String get failStep;

  /// No description provided for @testPagesOnly.
  ///
  /// In en, this message translates to:
  /// **'Test version: printed test pages only. No real patient ECG.'**
  String get testPagesOnly;

  /// No description provided for @welcomeBodyTest.
  ///
  /// In en, this message translates to:
  /// **'Take a photo of a printed test page. The app shows how urgent the ECG may be and what to do next. The photo goes over the internet to the test server of the project, which reads it and does not keep it.'**
  String get welcomeBodyTest;

  /// No description provided for @dataTextTest.
  ///
  /// In en, this message translates to:
  /// **'On this phone: the result, lead II, age group, sex and symptoms for the last 50 cases. The photo is not kept. No names or ID numbers. For the analysis the photo goes over the internet to the test server of the project, which does not keep it. The internet service in between may technically be able to see it: use printed test pages only. Age, sex and symptoms are not sent.'**
  String get dataTextTest;

  /// No description provided for @serverFixed.
  ///
  /// In en, this message translates to:
  /// **'Test server of the project. This version uses no other address.'**
  String get serverFixed;

  /// No description provided for @serverLogin.
  ///
  /// In en, this message translates to:
  /// **'Log in again'**
  String get serverLogin;

  /// No description provided for @failLogin.
  ///
  /// In en, this message translates to:
  /// **'The login has ended. Reload the page and log in, then take the photo again.'**
  String get failLogin;

  /// No description provided for @failTooOften.
  ///
  /// In en, this message translates to:
  /// **'Too many photos in a short time. Wait a minute.'**
  String get failTooOften;

  /// No description provided for @failUnreachableTest.
  ///
  /// In en, this message translates to:
  /// **'The test server does not answer. It works only during the agreed session. Try again, or reload the page.'**
  String get failUnreachableTest;

  /// No description provided for @failModelTest.
  ///
  /// In en, this message translates to:
  /// **'The server could not load its model. Tell the person who runs the test.'**
  String get failModelTest;

  /// No description provided for @whyNoPage.
  ///
  /// In en, this message translates to:
  /// **'No ECG sheet was found. Put the whole sheet in the frame, on a dark background.'**
  String get whyNoPage;

  /// No description provided for @whyCutOff.
  ///
  /// In en, this message translates to:
  /// **'Part of the sheet is outside the photo. Keep all four corners in the frame.'**
  String get whyCutOff;

  /// No description provided for @whyTooSmall.
  ///
  /// In en, this message translates to:
  /// **'The sheet is too small in the photo. Move closer.'**
  String get whyTooSmall;

  /// No description provided for @whyBlurry.
  ///
  /// In en, this message translates to:
  /// **'The photo is blurred. Hold the phone still until it is in focus.'**
  String get whyBlurry;

  /// No description provided for @whyTooDark.
  ///
  /// In en, this message translates to:
  /// **'The photo is too dark. Add light.'**
  String get whyTooDark;

  /// No description provided for @whyGlare.
  ///
  /// In en, this message translates to:
  /// **'The paper reflects light. Turn off the flash or change the angle.'**
  String get whyGlare;

  /// No description provided for @whyUnevenLight.
  ///
  /// In en, this message translates to:
  /// **'A shadow covers part of the sheet. Use even light.'**
  String get whyUnevenLight;

  /// No description provided for @whyUpsideDown.
  ///
  /// In en, this message translates to:
  /// **'The sheet is upside down. Turn it, then retake the photo.'**
  String get whyUpsideDown;

  /// No description provided for @whyLeadsMissing.
  ///
  /// In en, this message translates to:
  /// **'Some leads could not be read. Flatten the sheet and take the photo from closer.'**
  String get whyLeadsMissing;

  /// No description provided for @whySignalImplausible.
  ///
  /// In en, this message translates to:
  /// **'What was read does not look like an ECG trace. Check the corners, or retake the photo.'**
  String get whySignalImplausible;

  /// No description provided for @whyUnsupportedLayout.
  ///
  /// In en, this message translates to:
  /// **'The rows of the ECG are not where the app expects them. Flatten the sheet and check the corners. The app reads sheets with 3 rows of 4 leads and lead II below.'**
  String get whyUnsupportedLayout;

  /// No description provided for @whyOther.
  ///
  /// In en, this message translates to:
  /// **'The photo did not pass the check. Retake it.'**
  String get whyOther;

  /// No description provided for @alarmInPoorPhoto.
  ///
  /// In en, this message translates to:
  /// **'The app found something in this photo that may be urgent. Look at the result first, then retake the photo.'**
  String get alarmInPoorPhoto;

  /// No description provided for @retakeToo.
  ///
  /// In en, this message translates to:
  /// **'The photo is hard to read. Act on this result, and also take a new photo.'**
  String get retakeToo;

  /// No description provided for @patternsUnavailable.
  ///
  /// In en, this message translates to:
  /// **'Heart attack signs and other patterns were NOT checked: this part of the server did not work. Only the rhythm was checked.'**
  String get patternsUnavailable;

  /// No description provided for @assumed.
  ///
  /// In en, this message translates to:
  /// **'assumed, not measured'**
  String get assumed;

  /// No description provided for @photoGood.
  ///
  /// In en, this message translates to:
  /// **'readable'**
  String get photoGood;

  /// No description provided for @photoPoor.
  ///
  /// In en, this message translates to:
  /// **'hard to read'**
  String get photoPoor;

  /// No description provided for @realTrace.
  ///
  /// In en, this message translates to:
  /// **'Read from the photo. Compare it with the paper.'**
  String get realTrace;

  /// No description provided for @noTrace.
  ///
  /// In en, this message translates to:
  /// **'Lead II was not read, so there is no trace to show.'**
  String get noTrace;

  /// No description provided for @showResult.
  ///
  /// In en, this message translates to:
  /// **'Show the result'**
  String get showResult;

  /// No description provided for @sendNotBuilt.
  ///
  /// In en, this message translates to:
  /// **'The app cannot send cases yet, and nothing was sent. Save the PDF and send it in your usual way. It holds no name.'**
  String get sendNotBuilt;

  /// No description provided for @leadsRead.
  ///
  /// In en, this message translates to:
  /// **'{n} of 12'**
  String leadsRead(int n);

  /// No description provided for @leadsNotRead.
  ///
  /// In en, this message translates to:
  /// **'Not read: {list}'**
  String leadsNotRead(String list);

  /// No description provided for @bpm.
  ///
  /// In en, this message translates to:
  /// **'{n}/min'**
  String bpm(int n);

  /// No description provided for @ageYears.
  ///
  /// In en, this message translates to:
  /// **'{n} y'**
  String ageYears(int n);

  /// No description provided for @pendingSync.
  ///
  /// In en, this message translates to:
  /// **'{n, plural, =1{1 case is waiting for internet} other{{n} cases are waiting for internet}}'**
  String pendingSync(int n);

  /// No description provided for @stepOf.
  ///
  /// In en, this message translates to:
  /// **'Step {a} of {b}'**
  String stepOf(int a, int b);

  /// No description provided for @symptomsOverride.
  ///
  /// In en, this message translates to:
  /// **'Symptoms reported: {list}. The patient may need urgent care whatever the ECG shows — act per protocol.'**
  String symptomsOverride(String list);

  /// No description provided for @versions.
  ///
  /// In en, this message translates to:
  /// **'App {app} · Model {model} · Protocol texts {date}'**
  String versions(String app, String model, String date);
}

class _AppLocalizationsDelegate
    extends LocalizationsDelegate<AppLocalizations> {
  const _AppLocalizationsDelegate();

  @override
  Future<AppLocalizations> load(Locale locale) {
    return SynchronousFuture<AppLocalizations>(lookupAppLocalizations(locale));
  }

  @override
  bool isSupported(Locale locale) =>
      <String>['en', 'ky', 'ru'].contains(locale.languageCode);

  @override
  bool shouldReload(_AppLocalizationsDelegate old) => false;
}

AppLocalizations lookupAppLocalizations(Locale locale) {
  // Lookup logic when only language code is specified.
  switch (locale.languageCode) {
    case 'en':
      return AppLocalizationsEn();
    case 'ky':
      return AppLocalizationsKy();
    case 'ru':
      return AppLocalizationsRu();
  }

  throw FlutterError(
    'AppLocalizations.delegate failed to load unsupported locale "$locale". This is likely '
    'an issue with the localizations generation tool. Please file an issue '
    'on GitHub with a reproducible sample app and the gen-l10n configuration '
    'that was used.',
  );
}
