# ECG-AI KG — app prototype (Flutter)

**Status:** proof of concept, v0.2.0-poc. A photo of the user is analysed by the
[local server](../backend/README.md) and gives a real result. The demo sheets are still there,
always marked as a demo. **Not a medical device.** Clinical texts are short paraphrases of the KR MoH protocols in
[`docs/research/10-kr-protocols.md`](../docs/research/10-kr-protocols.md). They are tagged
"pending cardiologist review" and carry no drug doses (hazard H-07).

Screenshots: [`docs/design/`](../docs/design/README.md).

## Run

Needs Flutter ≥ 3.47 (stable).

```sh
cd mobile
flutter pub get
flutter run -d chrome            # or an Android device / emulator
flutter test                     # screens, safety rules, server failures
flutter build web --release      # static build in build/web
```

For a real result, start the server first, in another terminal, from the repository root:

```sh
uv run --project backend ecg-server
```

The app looks for it at `http://127.0.0.1:8000` (`http://10.0.2.2:8000` on the Android emulator; a
phone on USB needs `adb reverse tcp:8000 tcp:8000`). Change it in Settings or with
`--dart-define=ECG_SERVER=http://127.0.0.1:8011`. Only these three addresses are accepted, so that a
photo cannot go to another machine by mistake. Without a GPU, use the server's
[test mode](../backend/README.md#test-mode-without-the-gpu); the app then says "Test mode".

The web build loads CanvasKit and fallback fonts from Google's servers (no photo is sent there). To
work without internet, add `--no-web-resources-cdn`.

Demo links on the web build:
- `?lang=en|ru|ky` preselects the UI language.
- `#/home`, `#/new/guide`, `#/new/camera`, `#/case/C-10388` (red), `C-10419` (amber), `C-10427` (green),
  `C-10371` (grey) open a screen directly. The steps after the camera need a photo or a demo sheet
  and go back to the camera without one.

### Build for a phone test

`--dart-define=ECG_TEST_ACCESS=...` makes a separate build for the server's
[test-access mode](../backend/README.md#test-access-mode). Without it, nothing changes.

| Value | For | Address |
|---|---|---|
| `same-origin` | web | the page's own address: `https`, or `http` on `127.0.0.1` / `localhost` to try it first |
| `https://one.exact.host` | native app | that address. **Not usable yet:** the app has no screen for the login code |

```sh
flutter build web --release --no-web-resources-cdn --dart-define=ECG_TEST_ACCESS=same-origin
```

The address cannot be typed, changed or restored from an earlier build, and any other value stops the app at the start. Every
screen that leads to the camera or the gallery says "printed test pages only, no real patient ECG", in the three languages.
The browser tab says it too, and the server uses that title to refuse any other build. If the login ends, the app asks to
reload the page.

### As a website

The same screens on a wide window: a column of 640 dp, the menu at the top, single buttons of 360 dp at most, the whole ECG strip. On a
computer (Windows, macOS, Linux) the camera step asks for a photo file instead. Corners can also be moved with Tab and the arrow keys.
The rules are `isWide` and `isComputer` in `lib/theme/tokens.dart`. A phone, also held sideways, keeps its layout.

## Flow

Welcome (language, research disclaimer D1) → Home → **New ECG**. The photo guide opens by itself
before the first photo of a session, later from "How to take a photo" or the help button.
1. **Photo.** The shutter opens the phone camera; the gallery also works. "Open a demo sheet" uses
   the drawn sample chosen in the demo menu (ST, AF, sinus or a folded sheet).
2. **Crop.** Four corners on the ECG grid, moved by dragging or by tap and tap, with a loupe and a
   live preview of the flattened page. The server suggests the corners.
3. **Check.** Quality verdict with advice for each reason, the flattened page, the trace that was
   read, and the leads. When the photo is poor, Retake is the main button, unless the photo
   also shows something that may be urgent: then the result comes first.
4. **Patient** (optional). Symptoms, sex, age band. No name or ID.

→ **Result** (a demo first plays a short processing animation; a real photo is usually analysed
by then, otherwise the screen waits or says what failed):
- the level colour across the top with sign, word, headline and heart rate, and the first action
  step inside it (symptom warning above the step when it applies),
- the other steps, each with its source,
- the findings, marked "suspected" where it applies, and the ECG trace, which opens at the first
  marked place,
- the mandatory notices (D5, D6, D7), the values to check (D8) and the versions (D9),
- a fixed footer with the disclaimer (D2) and the main action: send to an expert (red, amber),
  retake (grey) or done (green). A real case cannot be sent yet: the button says so and offers the
  PDF. On short screens the action moves to the end of the page and
  the disclaimer stays fixed.

Also: History (sync state per case), Settings (language, account, data), About (D1, D11,
limitations). The chip on Home shows the state of the server; a tap asks again.

### How a photo is analysed

One request gives the corners, the quality and the result together. The order of the screens did not
change, only the moment of the request:

- The photo is sent, as the file was, as soon as it is chosen. The crop screen waits for the corners.
- If no corner is moved, the same answer is used to the end. If one is moved, "Continue" sends the photo
  again with the user's corners. "Reset" goes back to the first answer.
- Corners count in pixels of the **upright** photo. `capture/photo_info.dart` reads the size and the EXIF
  orientation from the file header, because the picture on the screen is decoded smaller.
- Age, sex and symptoms never leave the app.

`server/analysis_answer.dart` checks the answer before anything is shown. A green that the contract does not
allow, a contradiction or a missing field counts as a damaged answer. **Every failure** (no
server, busy, loading, timeout, damaged answer, wrong file) is said in words with "Try again", without
any urgency colour, and keeps the photo and the patient answers. The code has no path from a
failure to a demo: `addDemo` refuses a draft with a photo.

Working features beyond the mock-up:
- **Photo input** from the camera or the gallery with `image_picker`.
- **PDF export.** The PDF icon on a result builds a one-page A4 report with `pdf` and
  `printing`, then opens the share sheet on Android or downloads it on the web. The report has
  the same content and disclaimers as the screen, a vector ECG trace, and no patient name or ID.
  It embeds Noto Sans so Cyrillic renders.
- **Cases kept between launches.** `state/case_store.dart` uses `shared_preferences` to keep the
  last 50 cases: the patient answers, the server's answer and lead II, never photos.

## Design rules (from [research 11](../docs/research/11-ux-market.md) and [`docs/safety/`](../docs/safety/))

- Urgency is never shown by colour alone. Each level has its own colour, icon and word, and
  grey ("no result") is outlined, not filled.
- Urgency colours are used for results only. A good photo is shown in cobalt, not in green.
- Low quality or low confidence is never green. Symptoms such as chest pain, breathlessness or
  fainting add a red notice on non-red results.
- The UI never uses the word "normal". Green means "no urgent pattern".
- One primary action per screen. Buttons are at least 56 dp tall. Body text is 16–18 sp.
- Noto Sans is bundled (OFL, see `assets/fonts/OFL.txt`) and covers Kyrgyz letters ң ө ү. No
  runtime font downloads.

Urgency tokens in `lib/theme/tokens.dart`:

| Level | Fill | Text |
|---|---|---|
| Red | `#B3261E` | white |
| Amber | `#FFC107` | `#1F1F1F` |
| Green | `#1B6E3C` | white |
| Grey | dashed outline `#5F6368`, fill `#ECEEF1` | `#3C4043` |

All colour pairs are WCAG AA or better. The tokens are proposals, pending cardiologist review.
Spacing, shape and neutral colour tokens, with their contrast ratios, are listed in
[`docs/design/README.md`](../docs/design/README.md#tokens-mobilelibthemetokensdart). The app icon is
drawn by `tool/gen_icons.py` (Pillow, dev only).

## Languages

Strings are generated from one table, `tool/gen_arb.py`, into `lib/l10n/app_{en,ru,ky}.arb`,
so all three files always have the same keys. After editing the table, run
`python tool/gen_arb.py lib/l10n`.

- **Russian and English** are complete.
- **Kyrgyz** is a machine-drafted **draft** for native review, marked in the ARB
  (`@@x-status`) and in the app (a notice on the welcome and settings screens). It must not be
  used in the field until a native Kyrgyz speaker with a medical background has reviewed it.
  Glossary, uncertain strings and the review procedure:
  [`docs/translation/KY_REVIEW.md`](../docs/translation/KY_REVIEW.md).

## Structure

```
lib/
  app.dart              router (go_router) + MaterialApp, locales
  state/app_state.dart  Riverpod notifiers: settings, draft case, case list
  state/analysis_state.dart  sends the photo; running, answer or failure
  server/               analysis_api.dart (interface, HTTP client, address),
                        test_access.dart (build for a phone test),
                        analysis_answer.dart (the checked answer)
  models/ecg_case.dart  EcgCase, Urgency, Finding, ActionStep, notices
  data/demo_cases.dart  the 4 demo scenarios (clinical text lives here, as data)
  data/real_case.dart   answer of the server -> what the result screen shows
  theme/                tokens + ThemeData
  widgets/              EcgPaper and TraceViewer, UrgencyMark, shared controls
  capture/              photo_info.dart (size, EXIF), page_quad.dart (corners, perspective),
                        photo_view.dart, demo_photo.dart and demo_page.dart (drawn demo sheets)
  screens/              welcome, home, capture flow, result, history, settings/about
```

## Known gaps / next steps

- **No offline analysis.** The photo is read by the server; a model on the phone is planned for later
  ([ADR 0006](../docs/adr/0006-inference-location.md)).
- Paper speed and gain are not measured: the server takes 25 mm/s and 10 mm/mV, and the app says so.
- Sending a case to an expert.
- The Android build has not been run (no Android SDK here): the network permission and
  `res/xml/network_security_config.xml` are untested.
- Findings without a sourced action text (very fast or very slow rhythm, infarction pattern, ST/T
  changes, conduction, hypertrophy) show only the general steps. See `data/real_case.dart`.
- A guided live camera with edge detection (`camera` or a document scanner). Today the app
  uses the system camera through `image_picker`.
- Drift (SQLite) storage with retention rules and sync, replacing the `shared_preferences`
  prototype store, per [ADR 0006](../docs/adr/0006-inference-location.md) and
  [ADR 0007](../docs/adr/0007-app-and-backend-stack.md).
- No dark theme. Tokens are static constants, not a `ThemeExtension`; change that together with a
  dark theme.
- A native medical review of the Kyrgyz draft, and a review of all clinical text by a
  cardiologist.
- Usability test with 3–5 feldshers (IEC 62366-lite, hazard H-06).
