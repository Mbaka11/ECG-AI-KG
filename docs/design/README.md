# App design v3: "strip and triage tag"

Screens of the Flutter prototype in [`mobile/`](../../mobile/README.md), from the web build at
412×915 dp unless marked otherwise, captured 2026-12-24. All ECG traces are synthetic and marked
as demo; there is no patient data. Clinical texts are pending cardiologist review. The Kyrgyz
texts are a machine draft.

## Direction

A result works like a triage tag: the level colour floods the top of the screen, with one large
sign, the word, and the first thing to do inside it. The rest is quiet, like a printed form:
white page, ink text, thin lines, condensed headings and numbers, no decorative cards or icons.
The ECG paper is the only texture. It runs edge to edge, and everything the app read from it is
cobalt.

**Every colour has one job.** Ink is for structure and the button to press, cobalt for what the
app read, pink grid for ECG paper, and red, amber, green and grey for a result only.

## Screens

| | | |
|---|---|---|
| ![](screens/en-01-welcome.jpg) Welcome: language first | ![](screens/en-02-home.jpg) Home | ![](screens/en-03-guide.jpg) Before the photo |
| ![](screens/en-04-camera.jpg) 1 Photo (simulated camera) | ![](screens/en-05-crop.jpg) 2 Crop to the grid | ![](screens/en-05-crop-drag.jpg) Moving a corner, with loupe |
| ![](screens/en-06-check.jpg) 3 Check: readable | ![](screens/en-06-check-fold.jpg) 3 Check: folded sheet | ![](screens/en-07-patient.jpg) 4 Patient (optional) |
| ![](screens/en-08-processing.jpg) Processing | ![](screens/en-09-result-red.jpg) Result: red | ![](screens/en-10-result-amber.jpg) Result: amber |
| ![](screens/en-11-result-green.jpg) Result: green | ![](screens/en-12-result-grey.jpg) Result: no result (dashed) | ![](screens/en-13-history.jpg) History |
| ![](screens/ru-02-home.jpg) Home (RU) | ![](screens/ru-05-crop.jpg) Crop (RU) | ![](screens/ru-10-result-amber.jpg) Amber (RU) |
| ![](screens/ru-04-camera-small.jpg) RU, 360×640 dp, font 1.3 | ![](screens/ru-09-result-red-small.jpg) RU, 360×640 dp, font 1.3 | ![](screens/ky-10-result-amber-small.jpg) KY draft, 360×640 dp, font 1.3 |
| ![](screens/en-04-camera-landscape.jpg) Camera, phone held sideways | ![](screens/ru-12-result-grey-small.jpg) RU, 360×640 dp, font 1.3 | |
| ![](screens/en-09-result-red-long.jpg) Red, further down | ![](screens/en-10-result-amber-long.jpg) Amber, further down | ![](screens/en-12-result-grey-long.jpg) Grey, further down |

### Real analysis (v0.2.0-poc, 2026-12-25)

Same design, with answers of the local server in test mode. The photos are synthetic, made by
`backend/tools/make_demo_photos.py`. The demo screens above are from before v0.2: they now also
carry a "DEMO" strip, and the camera screen has a "Open a demo sheet" button.

| | | |
|---|---|---|
| ![](screens/en-20-real-waiting.jpg) The server reads the photo | ![](screens/en-21-real-corners.jpg) Suggested corners | ![](screens/en-22-real-no-server.jpg) No server: no colour, no demo, try again |
| ![](screens/en-23-real-check-poor.jpg) A lead is missing, and there is a finding | ![](screens/en-24-real-amber-poor.jpg) Result: both are said | ![](screens/en-25-real-red.jpg) Red: very slow rhythm |
| ![](screens/en-26-real-green.jpg) Green | ![](screens/ru-24-real-amber-poor.jpg) RU | ![](screens/ky-24-real-amber-poor.jpg) KY draft |
| ![](screens/en-27-demo-red.jpg) A demo result, marked as one | | |

## What was weak in v2, and what v3 does

| Weakness in v2 | v3 |
|---|---|
| **Result:** the urgency word was 17 sp, smaller than the headline and the heart rate. The level was one rounded card among many | The colour fills the top of the screen. The word is 34 sp with a 60 dp sign |
| The first action looked the same as the fourth and was often cut by the footer | Step 1 sits inside the level colour in larger bold type. A test checks that it is fully visible at 412×915 dp in all three languages |
| The signs were thin outline icons in the same circle, so shape added little | Four silhouettes: octagon "!", triangle "!", circle with tick, dashed square "?". The same signs are in History and in the PDF |
| "Send to an expert" was in the middle or at the end of a long page, and a grey result had no retake button | The main action is fixed at the bottom: send (red, amber), retake (grey), done (green). Sending is offered on every level that was not sent yet |
| **A good photo was shown in a green box with a tick**, which looks like a green result | Photo quality never uses an urgency colour (tested) |
| The trace opened at its start, so the marked place could be off screen, and it was not labelled as a demo | It opens at the first mark. An overview under it shows the whole 10 s and which part is visible. "Enlarge" opens a zoom view. Demo label next to the trace and inside the demo sheet |
| **Capture had no crop step**, showed a short strip on a black screen, and did not mention folds, background or corners | New crop step, new guide and new camera, see below |
| "Do not photograph the patient's name" appeared only after the photo | Also in the guide, before the photo |
| Stock look: white rounded cards, pale blue circles behind icons, wide letter spacing, an icon next to every heading | One type family in two widths, thin lines instead of cards, icons only where they carry meaning |
| Step number and title used two rows; "Step 2 of 4" was the title | One header with the name of the task. Its height follows the font size |
| Kyrgyz or English speakers had to scroll past Russian text to find the language | Language is the first control on the first screen |
| The sent state in lists was an icon with a tooltip | Written in words. History is grouped by day |

Defects found on the way and fixed:

- An unknown case ID opened the newest case, that is, another patient's result. It now says that
  the case is not on this phone.
- Sending while offline marked the case as sent. It is now queued, and is sent when the phone
  goes online.
- New cases were marked "waiting for internet" although nobody had sent them.
- "Values wrong? Correct them" did nothing. It now says that this is not part of the demo.
- The PDF had no urgency sign, set the word in capitals, and left out the symptom warning.

## Capture, after the real photo test of 2026-12-24 (149 photos)

| Finding | In the app |
|---|---|
| 4 % of leads are read from uncropped photos, 79 % after cropping | Crop is a step of its own and cannot be skipped. Four corners go on the ECG **grid**, with a preview of the flattened page |
| A plain dark background, all four corners and a sheet turned sideways work best | One picture of a good photo with four numbered rules, short reminders in the camera, and a camera layout for a phone held sideways |
| A black-and-white filter hurts | Said in the guide. The app applies no filter |
| Folded paper is the main failure | First rule in the guide, question on the crop screen, and a verdict with the reason and Retake as the main button |

A corner can be dragged, with a loupe because the finger hides it, or tapped and then placed with
a second tap (WCAG 2.5.7). Crossed corners cannot be used. For a real photo the
server suggests the corners: see [`mobile/README.md`](../../mobile/README.md#how-a-photo-is-analysed).

## Safety rules kept

Colour, sign and word always together; grey with a dashed frame; a poor photo is never green; the
word "normal" is never used; D1 on Welcome and About; D2 fixed on every result; D5 to D10 on the
result. Clinical texts, urgency logic and thresholds are unchanged.

## Tokens (`mobile/lib/theme/tokens.dart`)

Contrast uses the WCAG 2.x formula. `test/screens_test.dart` checks these pairs.

| Token | Value | Use | Contrast |
|---|---|---|---|
| `ink` | `#12202E` | text, main button | 16.5:1 on white, 14.7:1 on `band` |
| `inkMuted` | `#4B5967` | secondary text, sources | 7.2:1 on white, 6.4:1 on `band` |
| `band` | `#EEF2F6` | footer, neutral notices | |
| `control` | `#76838F` | borders of controls | 3.9:1 on white, 3.4:1 on `band` |
| `outline` | `#D3DBE3` | thin lines (decorative) | |
| `reading` | `#1F4FD8` | what the app read: trace, marks, crop frame | 6.6:1 on white, 6.2:1 on `paper`, 3.4:1 on the major grid lines |
| `readingSoft` | `#E8EEFE` | "photo is readable" panel | `ink` 14.2:1, `reading` 5.7:1 |
| `night` | `#0B141C` | camera and crop background | white 18.6:1, `nightMuted` `#B4C0CB` 10.0:1 |
| `caution` | `#8A5A00` | photo quality, "suspected", research notice | 5.9:1 on white, 5.5:1 on `cautionSoft` `#FFF6E0` |
| `paper`, `gridMinor`, `gridMajor` | `#FFF6F5`, `#F7D3D0`, `#EBA9A5` | ECG paper | `ink` 15.5:1 on `paper` |

Urgency colours are the same as in v1 and v2 and are still pending cardiologist review:

| Level | Fill / text | Contrast | Word in lists, on white |
|---|---|---|---|
| Red | `#B3261E` / white | 6.5:1 | `#8C1D18`, 9.1:1 |
| Amber | `#FFC107` / `#1F1F1F` | 10.1:1 | `#6B4700`, 8.3:1 |
| Green | `#1B6E3C` / white | 6.3:1 | `#14532D`, 9.1:1 |
| Grey | `#ECEEF1` / `#3C4043`, dashed `#5F6368` | 9.0:1, dashes 5.2:1 | `#3C4043`, 10.5:1 |

On white, the amber triangle has a dark outline, because yellow on white is only 1.6:1.

**Type.** Noto Sans (already bundled, OFL) in two voices from its width axis: condensed 78 % for
headings, numbers and the urgency word, regular for reading. Sizes: 34 urgency word, 40 heart
rate, 28 title, 20 heading, 16 to 19 text, 13 to 14 sources. The condensed cut lets long Russian
and Kyrgyz words stay large. `FitWords` picks a smaller step when a word would break in the middle.

**Space and shape.** 4, 8, 12, 16, 24, 32, 48 dp. Corner radius 10 (controls, panels) and 6
(tags). Main buttons at least 56 dp, all other targets at least 48 dp. Content at most 640 dp wide.

**Motion.** Two places: the trace draws itself while the app works, and a new result fades in over
280 ms with its content readable from the first frame. With reduced motion both are off.

## Not done

- Dark theme.
- A usability test with feldshers. The two-second goal for the result screen is a design intent,
  not a measured result.
- Runs on a real phone. All checks so far are widget tests and the web build.
