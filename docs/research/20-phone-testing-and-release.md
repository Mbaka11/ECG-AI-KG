# 20 - Testing on real phones, web demo and release

Date of research: 2026-12-25. All links were opened on that day unless marked otherwise.
Labels: **Verified** (official page or our own code read), **Partly verified** (search extract, third-party page, or a page
that says it only indirectly), **Unverified** (not checked), **Inference** (our reasoning).
Nothing was installed on a phone, published, paid for or opened to the network for this note.
Decision proposed in [ADR 0010](../adr/0010-phone-distribution.md).

## Summary

- **Known situation.** The maintainer has a Mac and an iPhone 16. The responsible person has an iPhone and probably a Mac.
  The analysis runs on the maintainer's Windows PC and listens on `127.0.0.1` only, so no phone can use it today.
- **Do the web demo first.** The Flutter web build opens in Safari with no signing, no Apple account and no install. It
  needs one small change in the app and the server. The native app needs that same change *plus* an iOS project,
  signing and Xcode.
- **Serve the page and the analysis from one HTTPS address**, both from the PC. A page hosted elsewhere adds CORS and
  cookie problems and brings little.
- **Maintainer, this week:** web demo through a private network (Tailscale Serve), 0 USD. In parallel, an Xcode install with a
  free Apple Account shows the native app with its demo sheets; it expires after 7 days.
- **Responsible person:** a link to the same web demo through a Cloudflare tunnel with an e-mail code. Nothing to install.
  Later the native app by TestFlight (99 USD a year).
- **Rule for every option: only our printed test pages. No real patient ECG** until ethics and data rules are settled.
- **Limit of this set-up:** the PC must be on and awake. Offline analysis on the phone, studied separately, removes that limit.

## 1. Comparison

"Real result" means that a photo taken on the phone is analysed.

| Option | Cost | Delay | Mac needed | Who can install or open it | Real result |
|---|---|---|---|---|---|
| **Web demo, private network** (Tailscale Serve) | 0 USD | after one small PR | no | people with the Tailscale app who were let in | yes, PC on |
| **Web demo, quick Cloudflare tunnel with e-mail code** | 0 USD | after the same PR | no | the e-mail addresses listed at start | yes, PC on |
| **Web demo, named Cloudflare tunnel with Access** | a domain name; the rest is free for up to 50 users | same, plus domain set-up | no | e-mail addresses on the list | yes, PC on |
| Web demo, demo sheets only, on a static host | 0 USD | short | no | anyone with the link | no |
| **iPhone from Xcode, free account** | 0 USD | short, once the iOS project exists | **yes** | the owner's phones, 3 at most, by cable first | with the server change |
| iPhone, TestFlight internal | 99 USD/year | membership, then upload | yes, or a cloud Mac | up to 100 App Store Connect users | with the server change |
| iPhone, TestFlight external | 99 USD/year | plus a review of the first build | same | up to 10,000 people by e-mail or link | same; server on during review |
| iPhone, ad hoc | 99 USD/year | device IDs collected first | same | 100 iPhones a year | same |
| Android, signed APK | 0 USD | after a build in CI | no | anyone with the file | same |
| Android, Firebase App Distribution | 0 USD | same | no | up to 500 testers | same |
| Android, Google Play internal test | 25 USD once | account checks | no | up to 100 testers | same |

### Which is quicker?

| | Web demo | Xcode install, then reaching the PC |
|---|---|---|
| Maintainer, this week | **Quicker for a real result.** One PR, then a private address | Quicker only to *look at* the native app with demo sheets. For a real result it needs the same PR and the same private network |
| Responsible person, far away | **Much quicker.** A link and a code by e-mail | Slow. Xcode installs to a phone paired with that Mac, so it means TestFlight, or building the project on their own Mac |

## 2. Web demo: how it can work

### 2.1 What the browser allows

| Point | Finding | Status |
|---|---|---|
| HTTPS page calling `http://` on another machine | Blocked as mixed content. `fetch` is never upgraded silently ([MDN](https://developer.mozilla.org/en-US/docs/Web/Security/Mixed_content)) | Verified |
| HTTPS page calling a private address | Chrome asks for permission since version 142, and a public name that resolves to a private address is not exempt from the mixed-content rule ([Chrome](https://developer.chrome.com/blog/local-network-access), updated 2025-09-29) | Verified for Chrome, not covered for Safari |
| `127.0.0.1` in the page | It means the phone itself, not the PC. This is why today's build cannot work on a phone | Verified (our code) |
| Page and API on different sites, with a login at the tunnel | The login cookie becomes a third-party cookie and may be blocked; preflight requests get a 403 ([Cloudflare](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/authorization-cookie/cors/)) | Verified |
| Page and API on **the same address** | No CORS, no mixed content, no third-party cookie | Inference from the lines above |
| Safari version | Flutter web supports Safari 15.6 and newer ([Flutter](https://docs.flutter.dev/reference/supported-platforms), 2026-11-11, for Flutter 3.50) | Verified; our version is 3.47.9 |
| Camera | `image_picker` on the web uses a file input with a camera hint; each browser decides what to do with it (package README) | Verified; **to test on the iPhone** |
| Photo format | The server reads JPEG and PNG only. Whether Safari turns a HEIC photo from the gallery into JPEG was not checked | Unverified; **to test** |
| Storage | Safari deletes a site's stored data after 7 days of use without a visit; a page added to the Home Screen has its own counter ([WebKit](https://webkit.org/blog/10218/full-third-party-cookie-blocking-and-more/)) | Verified. History in the web demo is not durable |
| PDF export | Works as a download on desktop; not tested in iPhone Safari | Unverified |
| Weight | Release build made for this note: 44 MB on disk, but the phone loads mainly `main.dart.js` (4.4 MB) and one CanvasKit file (7.3 MB or less), before compression, plus fonts | Verified (own build) |

"Add to Home Screen" gives an icon and a full-screen page. It does not give offline analysis.

### 2.2 Where to host the page

| Layout | For | Against | Verdict |
|---|---|---|---|
| **A. The PC serves page and API** | One address, simplest rules, least code | PC off: nothing opens | **Chosen** |
| B. Page on a static host, API on a sub-domain of the same domain | The page opens when the PC is off and can say so | Needs a domain, exact CORS, credentials sent by the app, more tests | Later, if the demo is used often |
| C. Page on `github.io` or similar, API elsewhere | Free | Third-party cookies; the page is open to everyone | Demo sheets only |

For C or B: GitHub Pages allows 1 GB and about 100 GB a month, and must not be used for sensitive transactions
([GitHub](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)). Cloudflare Pages allows 25 MiB per file
([Cloudflare](https://developers.cloudflare.com/pages/platform/limits/)). Our build fits both.

### 2.3 How to reach the PC without opening a router port

| | Tailscale Serve | Tailscale Funnel | Cloudflare quick tunnel | Cloudflare named tunnel + Access |
|---|---|---|---|---|
| Who can reach it | only devices in the private network ([docs](https://tailscale.com/kb/1312/serve)) | the whole internet ([docs](https://tailscale.com/kb/1223/funnel)) | anyone with the URL, unless `--allowed-mail` is set: then a one-time PIN by e-mail ([docs](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/trycloudflare/)) | nobody by default; people allowed by a policy ([docs](https://developers.cloudflare.com/cloudflare-one/applications/configure-apps/self-hosted-public-app/)) |
| On the phone | app, VPN profile, account; iOS 16 or later ([docs](https://tailscale.com/kb/1020/install-ios)) | nothing | nothing | nothing |
| Address | stable, `*.ts.net`, with a certificate | stable | **changes at every start** | stable, on our domain |
| Who can read the photo in transit | nobody: relays see only encrypted packets ([docs](https://tailscale.com/docs/concepts/tailscale-encryption)) | relay cannot decrypt | Cloudflare can (Inference: it checks the login on each request) | Cloudflare can (same) |
| Cost | 0 USD, up to 6 users, non-commercial ([pricing](https://tailscale.com/pricing)) | 0 USD | 0 USD, "testing and development" only, no uptime promise | 0 USD up to 50 users ([plans](https://www.cloudflare.com/plans/zero-trust-services/)) plus a domain |
| Verdict | **Maintainer** | No: no login of its own | **First sessions with the responsible person** | **If the demo becomes regular** |

Notes:
- **Router and home address.** Tailscale and Cloudflare tunnels need no open router port; `cloudflared` only makes outgoing connections
  ([docs](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/)). A Cloudflare visitor sees Cloudflare's address, not the home one
  (Inference). Two Tailscale devices can learn each other's address (Inference); acceptable between known people.
  Port forwarding on the router is rejected: it exposes the home address and the server to everyone.
- **Name in public logs.** A Tailscale certificate publishes the machine name in a public ledger
  ([docs](https://tailscale.com/kb/1153/enabling-https)). Give the PC a neutral name first.
- **Bigger circle on Tailscale.** One machine can be shared with a person outside the network
  ([docs](https://tailscale.com/kb/1084/sharing)). Then allow port 443 only, with a rule on `autogroup:shared`
  ([docs](https://tailscale.com/kb/1337/policy-syntax)). That Serve works for a shared person is not stated: **Unverified**.
- **Time limit.** Cloudflare cuts a request after 125 seconds
  ([docs](https://developers.cloudflare.com/fundamentals/reference/connection-limits/)). One page took 15 to 30 s on this GPU ([research 13](13-deployment-on-device-vs-server.md)), but our server allows
  120 s per network pass and up to 4 requests in line. The limits below keep us under it.
- **Size limit.** The free plan accepts 100 MB per request (Partly verified, search extract of
  [this page](https://developers.cloudflare.com/workers/platform/limits/)); our own limit is 20 MB.
- **Another VPN on the PC or the phone** may conflict with Tailscale. An iPhone normally runs one VPN at a time (Unverified).
- Whether these services work well from Kyrgyzstan was **not tested**.

### 2.4 When the PC sleeps or is off

In layout A nothing opens: the visitor sees an error page of the tunnel, or no answer. If the PC stops while the
page is open, the app shows "The analysis server does not answer" with no colour and no demo result, as designed.
- Agree on a time for each session (Kyrgyzstan is UTC+6). Turn off automatic sleep for that time, start the server, check `/v1/health`.
- A login that has expired looks like a server that does not answer. Reload the page to log in again.
- Another GPU job on the PC slows the demo or makes it fail. Do not train during a session.

### 2.5 What must change (description only, nothing changed here)

**App (`mobile/`)**
1. `lib/server/analysis_api.dart`, `ServerAddress`: today only `http` with `127.0.0.1`, `localhost` or `10.0.2.2` passes. Add
   exactly one more case. On the web: the page's own origin (`Uri.base.origin`) when it is `https`, chosen by a build
   option such as `--dart-define=ECG_SAME_ORIGIN=true`. In the native app: one `https` origin fixed at build time. The
   user still cannot type a free address, so a photo cannot go to a stranger by mistake.
2. The remembered address (`server.v1`) must not override the address of such a build.
3. An unexpected HTML answer or redirect (login expired) needs its own message, "Reload the page".
4. Texts in RU, KY and EN that say "on this computer" become wrong (`welcomeBody`, `dataText`, `serverHint`,
   `failUnreachable`). They must say that the photo goes over the internet to the project's test server, and is not kept.
5. A fixed notice before the camera in this build: **"Test pages only. Do not photograph a patient's ECG."**
6. Build with `flutter build web --release --no-web-resources-cdn`, so that nothing loads from Google's servers.
7. Tests: other hosts, `http` on a non-local host, and user info in the address are still refused.

**Server (`backend/`)**
1. **Bind address: no change.** It stays `127.0.0.1`. The tunnel program on the same PC connects to it. Tailscale also
   recommends listening on localhost only, because its identity headers could otherwise be forged.
2. **Trusted hosts:** today three local names pass, so a tunnel's request is refused. Tailscale passes the original host name on
   ([source code](https://github.com/tailscale/tailscale/blob/main/ipn/ipnlocal/serve.go)). Add **one** exact name, given by a command-line option
   such as `--public-host NAME`, like `--replay`: never a wildcard, never an environment variable.
3. **CORS: no change** in layout A. In layout B, add the one exact page origin, with credentials.
4. **Serve the web build** as static files from the same server, only with that option.
5. **Authentication:** with `--public-host`, refuse to start unless a login method is named. For Tailscale, check the user in
   `Tailscale-User-Login` against a list kept outside git. For a named tunnel, turn on "Protect with Access", so that
   `cloudflared` checks the token. For a quick tunnel the e-mail list is the only gate, so never start it without `--allowed-mail`.
6. **Hide the developer pages** (`/` and `/dev/flatten`) in this mode.
7. **Limits:** keep 20 MB and 60 megapixels. Lower the queue from 4 to 2. Add a small limit per user, for example 5 photos a minute
   (our proposal), answered with a new error `rate_limited` (429).
8. **No photo stored:** already true (memory, or a temporary folder deleted after the request). Add a test for this mode, and
   check that logs hold no photo, file name or e-mail address.

**Contract (`docs/contracts/analysis-v1.md`), by its own PR**
- Section 4 says "listens on `127.0.0.1` only", and `settings.py` reads it as "never reachable from the network". Proposed text:
  *"The server listens on `127.0.0.1` only. By default it is not reachable from the network. In **test-access mode**, started
  by hand, one named HTTPS tunnel on the same computer may forward requests from an approved list of people. Printed test
  pages only, no patient ECG. Photos are never stored or logged."*
- Section 2: add `rate_limited` (429), and say that in this mode the tunnel may answer 401, 403 or a redirect.
- Section 3: no change. The safety rules are the same.
- Also to update: `mobile/README.md`, `backend/README.md`, the
  [data management plan](../privacy/DATA_MANAGEMENT_PLAN.md) and hazard H-11.

## 3. Other ways to reach the analysis

| Way | Change needed | Security and privacy | Cost | Verdict |
|---|---|---|---|---|
| Same Wi-Fi, plain HTTP | server must listen on the network; app must accept a private address; native iOS needs an exception, since iOS 17 blocks plain HTTP to IP addresses by default ([Apple](https://developer.apple.com/documentation/bundleresources/information-property-list/nsapptransportsecurity/nsallowslocalnetworking)), and a local-network permission text ([Apple](https://developer.apple.com/documentation/technotes/tn3179-understanding-local-network-privacy)) | no encryption, no login, open to all on that Wi-Fi | 0 USD | No: more change and less safe than Tailscale |
| Private network | section 2.5 | encrypted end to end, named people | 0 USD | **Maintainer** |
| Tunnel with login | section 2.5 | named people; the tunnel company can see content | 0 USD, or a domain | **Responsible person** |
| Small hosted CPU server | container, login, address; CPU time **never measured** (network of 59 M parameters) | photos leave the PC; hosting place is still open ([ADR 0007](../adr/0007-app-and-backend-stack.md)) | from about 5.49 EUR/month excluding VAT for the smallest plan ([Hetzner](https://www.hetzner.com/cloud)); we probably need a larger one | Only if the PC is too often off |
| Hosted GPU server | same | same | 0.27 to 0.69 USD/hour for 24 GB cards ([RunPod](https://www.runpod.io/pricing)): about 197 to 504 USD for a full month, or 5 to 14 USD for 20 hours | Same, by the hour |
| Demo sheets in the app | none | no photo leaves the phone | 0 USD | Good for showing screens |
| Server replay mode | same access as a real server | same | 0 USD, no GPU | Tests only: it recognises only saved pages |

With Tailscale and HTTPS the native app needs neither iOS exception: the address is a named HTTPS one, and Apple does not count VPN
interfaces as a local network (same Apple note).

## 4. iPhone

**Is a Mac needed?** Yes to build: Flutter's guide requires Xcode and macOS ([Flutter](https://docs.flutter.dev/deployment/ios)). The Mac can be rented
(end of this section). The maintainer has one, so Xcode is the way.

**Which Xcode?** It depends on the phone ([Apple](https://developer.apple.com/support/xcode/)): iOS 27 on the phone calls for Xcode 27, which needs macOS 26.6 or
later; Xcode 26 to 26.3 runs from macOS 15.6. **Check the version of the Mac first**; this is the most likely blocker.

| | Free Apple Account | Apple Developer Program |
|---|---|---|
| Price | 0 | 99 USD a year, local currency where available ([Apple](https://developer.apple.com/help/account/membership/program-enrollment)) |
| App works for | **7 days**, then rebuild and reinstall ([Apple](https://developer.apple.com/help/account/basics/about-your-developer-account)) | TestFlight build: 90 days ([Apple](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testflight-overview)) |
| Phones | 3 phones, 3 apps per phone | ad hoc: 100 iPhones a year ([Apple](https://developer.apple.com/help/account/devices/devices-overview)) |
| TestFlight | no | yes |
| On the phone | Developer Mode on ([Apple](https://developer.apple.com/documentation/xcode/enabling-developer-mode-on-a-device)) | TestFlight: only the TestFlight app; ad hoc: not checked |

**TestFlight**
- *Internal:* up to 100 people who are users of our App Store Connect account
  ([Apple](https://developer.apple.com/help/app-store-connect/test-a-beta-version/add-internal-testers)). The page names no review. Best for one responsible person, with the lowest role that works.
- *External:* up to 10,000 by e-mail or link. The first build is reviewed ([Apple](https://developer.apple.com/testflight/)).
- *Risk at review:* a TestFlight app should be intended for public distribution (2.2), the back end must be on (2.1), and apps in regulated
  fields such as healthcare should come from a legal entity, not an individual (5.1.1 ix)
  ([Apple guidelines](https://developer.apple.com/app-store/review/guidelines/)). An individual account may be refused. Internal testing avoids most of this.

**Canada and Kyrgyzstan.** Apple gives no country list on the enrolment page, only "certain regions" with restrictions; Canada is not named
as one (Partly verified). Apple lists Kyrgyzstan among App Store countries
([Apple](https://developer.apple.com/help/app-store-connect/reference/app-information/app-store-localizations/), search extract), and Apple's public
lookup finds both the TestFlight and Tailscale apps in the Kyrgyz store (Verified). No page says that a tester there is excluded.

**Without a Mac (short, not our case).** All need the paid programme, because a free account has no access to certificates and profiles
([Apple](https://developer.apple.com/support/compare-memberships/)).
- *GitHub Actions:* standard macOS runners are free for public repositories, and ours is public; private ones pay 0.062 USD a minute
  ([GitHub](https://docs.github.com/en/billing/concepts/product-billing/github-actions)). Signing files go in GitHub secrets
  ([GitHub](https://docs.github.com/en/actions/how-tos/deploy/deploy-to-third-party-platforms/sign-xcode-applications)).
- *Codemagic:* 250 free macOS minutes a month for a personal account, then 0.095 USD a minute ([Codemagic](https://docs.codemagic.io/billing/pricing/)).
- *Tools such as Sideloadly* sign with a free account from Windows, also for 7 days ([its site](https://sideloadly.io/)). Not recommended: they are not
  from Apple and handle the Apple login.

## 5. Android (short)

Kept because most phones in Kyrgyzstan are Android ([ADR 0002](../adr/0002-android-first.md)), so a pilot will need it.
- **Build:** GitHub's Linux runner can probably build the APK without an SDK on the PC (Unverified). Our release build is still signed with
  the *debug* key; it needs its own key ([Flutter](https://docs.flutter.dev/deployment/android)).
- **Firebase App Distribution:** no cost ([pricing](https://firebase.google.com/pricing)); 500 testers, releases removed from the dashboard after 150 days
  ([limits](https://firebase.google.com/docs/app-distribution/troubleshooting)).
- **Google Play:** 25 USD once, ID check, access to an Android phone for personal accounts
  ([Google](https://support.google.com/googleplay/android-developer/answer/6112435)). Internal test: 100 testers anywhere
  ([Google](https://support.google.com/googleplay/android-developer/answer/9845334)). A personal account made after 2023-11-13 needs 12 testers for 14 days in
  a row before production ([Google](https://support.google.com/googleplay/android-developer/answer/14151465)).
- **Medical apps need an organisation account** with a D-U-N-S number
  ([Google](https://support.google.com/googleplay/android-developer/answer/10788890)). A personal account is therefore a dead end for a public release.
- **Developer verification.** Since 2026-09-30 it applies to listed stores in Brazil, Indonesia, Singapore and Thailand. Files installed directly are
  not affected yet. It becomes global "in 2027", no month given ([Google](https://developer.android.com/developer-verification),
  [FAQ](https://developer.android.com/developer-verification/guides/faq)). For a small pilot, a free limited account covers 50 devices without an ID
  document ([Google](https://developer.android.com/developer-verification/guides/limited-distribution)).

## 6. Medical and privacy rules

| Subject | Apple | Google |
|---|---|---|
| Medical apps | 1.4.1: closer review; accuracy claims need data and method; users must be reminded to check with a doctor | Health policy ([Google](https://support.google.com/googleplay/android-developer/answer/16679511)) |
| Status | Regulated-device status must be declared for the EEA, UK and US if the category is Medical or Health & Fitness, or medical content is "frequent" ([Apple](https://developer.apple.com/help/app-store-connect/manage-app-information/declare-regulated-medical-device-status/)) | Health apps declaration from *closed* testing on; internal testing is not named; "Clinical Decision Support" is a category ([Google](https://support.google.com/googleplay/android-developer/answer/14738291)) |
| Proof | link to clearance if there is one | proof of approval on request for a medical device |
| Research on people | consent and an independent ethics board (5.1.3) | "Human Subjects Research" apps need an organisation account |
| Privacy policy | link in the store and in the app (5.1.1) | not checked |

**A trap in Google's wording.** An app that is not a regulated device must state that it is "not a medical device and does not diagnose, treat,
cure, or prevent any medical condition". Our own [research 07](07-regulatory-ethics.md) says the app almost certainly *is* medical
device software under Kyrgyz and EAEU rules. A sentence in the store does not change that. Do not use Google's sentence in a public
release before a lawyer or the regulator has answered.

**Wording for test builds** (from D1, D2 and D12 of the [intended use](../safety/INTENDED_USE.md)):
> Research prototype for invited testers. Decision support for trained health workers. Not a diagnosis. Do not use it for the care of a
> patient. Printed test pages only. A green result does not exclude disease.

**Privacy label.** Apple says data is "collected" when it leaves the device and is kept longer than needed to answer the request
([Apple](https://developer.apple.com/app-store/app-privacy-details/)). A photo analysed and dropped at once would not count. This holds only while the server,
the tunnel and the logs keep nothing. If one case is stored, declare "Health" and "Photos or Videos".

**Before a public release, all of this must be true**
1. Regulatory status settled in each country, with registration or a written "not required".
2. A legal entity as publisher, with developer accounts in its name.
3. Validation on real Kyrgyz paper ECGs, with published method and numbers.
4. Cardiologist approval of urgency rules, thresholds and action texts; native medical review of the Kyrgyz.
5. Ethics approval for any study with patients; consent, storage and hosting rules settled.
6. Offline analysis, or a maintained server with login, monitoring and a retention rule.
7. Privacy policy in three languages, a contact address, and a way to report a wrong result and to withdraw a version.

## 7. App identity and readiness

| Item | Today | To do |
|---|---|---|
| iOS project | no `mobile/ios/` | `flutter create --platforms=ios --org kg.ecgai .` (tried in a scratch copy on Windows: works, iOS 15.0) |
| Identifier | Android `kg.ecgai.ecg_ai_kg`; Flutter proposes `kg.ecgai.ecgAiKg` for iOS | Choose one base name **before the first upload**: on Google Play it cannot change later ([Flutter](https://docs.flutter.dev/deployment/android)). Whether we control the matching domain is not known |
| Name | "ecg_ai_kg" on Android, "ECG-AI KG" on the web | "ECG-AI KG" everywhere |
| Icon | Android and web | add iOS sizes to `tool/gen_icons.py`, 1024 px without transparency (Unverified) |
| Version | `1.0.0+1`, but the README says `0.2.0-poc` | `0.2.0+1`; raise the number after `+` at every upload |
| Minimum iOS | none set | **15.0**, required by `image_picker_ios` 0.8.13+14 (others: 13.0) |
| Minimum Android | Flutter default | **API 24** (Android 7), required by `image_picker_android` and `shared_preferences_android`; target API 36 |
| Upload to Apple | - | built with Xcode 26 or later ([Apple](https://developer.apple.com/news/upcoming-requirements/)) |
| Permission texts | none | camera and photo library; the package README says the photo text is needed even if never shown. No microphone |
| Signing keys | `.gitignore` covers `key.properties`, `*.jks`, `*.keystore`, `*.pem`, `*.key` | also ignore `*.p8`, `*.p12`, `*.mobileprovision`; keep a backup outside the PC |
| CI secrets | none | only in a protected GitHub environment, never for pull requests. The repo is public: do not leave installable builds as open artifacts |
| Crash reports | none | start with none: testers send a screenshot. Later, Crashlytics is free on mobile, but only with no photo, signal, answers or result, and a note in the data plan |

**Permission texts (drafts; RU to be checked, KY needs native review)**

| | Camera | Photo library |
|---|---|---|
| EN | The camera is used to photograph a printed ECG test page for analysis. | Choose a photo of a printed ECG test page for analysis. |
| RU | Камера нужна, чтобы сфотографировать распечатанную тестовую страницу ЭКГ для анализа. | Выберите фото распечатанной тестовой страницы ЭКГ для анализа. |
| KY | Камера басылган тесттик ЭКГ барагын талдоо үчүн сүрөткө тартууга керек. | Талдоо үчүн басылган тесттик ЭКГ барагынын сүрөтүн тандаңыз. |

## 8. Steps

**[M]** = only the maintainer (account, payment, agreement, own device). **[PR]** = can be prepared by an agent and reviewed.

### A. The maintainer's iPhone, this week

*Web demo with real results*
1. [M] Accept or change ADR 0010 and the new contract text.
2. [PR] Contract change first, then app and server changes of section 2.5, with tests.
3. [M] Create a Tailscale account. Give the PC a neutral name. Install it on the PC and the iPhone, accept the VPN profile, turn on HTTPS certificates.
4. [M] Build the web app. Start the server with the new option and the PC's `ts.net` name.
5. [M] Start `tailscale serve 8000`. Check that it says "Available within your tailnet". Do **not** use Funnel.
6. [M] Open the address in Safari with Wi-Fi off, then add it to the Home Screen.
7. [M] Test with printed pages: camera, gallery (HEIC), crop, result, PDF, all three languages, PC asleep, server stopped.
8. [M] Stop `tailscale serve` after the session.

*Native app, in parallel*
1. [M] On the Mac: check macOS and iOS versions against section 4; install Xcode and Flutter 3.47.9.
2. [PR] Add `mobile/ios/` with name, identifier, icon and permission texts.
3. [M] In Xcode, sign in with the Apple Account and choose the personal team. Connect the iPhone, turn on Developer Mode.
4. [M] Run `flutter run --release`. Demo sheets work at once; real photos work after step 2 of the web demo, with the address fixed in the build.
5. [M] Reinstall every 7 days, or join the paid programme.

### B. The responsible person

1. [M] Finish A first, so that problems are found at home.
2. [M] Ask for: iPhone model and iOS version, the e-mail address to allow, and a time for the session.
3. [M] Send printed or printable **test pages** made from public data, with the rule: no patient ECG.
4. [M] Install `cloudflared` 2026.9.2 or later and accept its terms. Start a quick tunnel with `--allowed-mail` for the two or three addresses,
   and start the server with the name it prints.
5. [M] Try the link from another phone: an address that is not on the list must be refused. Only then send it.
6. The responsible person opens the link in Safari, types the code received by e-mail, and tests during the call.
7. [M] Stop the tunnel after the session. The link then stops working.
8. [M] If this is repeated: buy a domain, make a named tunnel with Access, and list the same addresses.
9. [M] For a real app later: join the Apple programme (99 USD/year), upload a build marked internal only, add the person as an App Store
   Connect user. Renew before 90 days.
10. If the tunnel does not work from Kyrgyzstan, share the PC through Tailscale, or show the demo sheets.

## 9. Not verified

- Nothing was tried on an iPhone: camera, HEIC photos, PDF, speed and memory in Safari.
- Quality of Tailscale and Cloudflare from Kyrgyzstan, and arrival of the e-mail code there.
- Tailscale Serve for a person outside the network; login by e-mail code inside a Home Screen page.
- Whether Apple would accept this app for external testing from an individual account.
- Google Play for users in Kyrgyzstan: the country table could not be read. Developer registration there is listed, in an old copy.
- Analysis time on a CPU-only server, and so the size and price of such a server.
- The version of macOS on the Mac and of iOS on both phones.
