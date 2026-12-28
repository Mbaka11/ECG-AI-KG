# ADR 0010 — How testers get the app, and how a phone reaches the analysis

Status: **proposed** (2026-12-25; needs the maintainer's decision) · Phase 4

## Context
The app has only run in Chrome on the PC that also runs the analysis server. The server listens on `127.0.0.1` only, so no phone gets a
result. The maintainer has a Mac and an iPhone 16; the responsible person has an iPhone and is far away. Offline analysis is the
target ([ADR 0006](0006-inference-location.md)) but comes later. Facts and sources: [research 20](../research/20-phone-testing-and-release.md).

## Options
| Option | Verdict |
|---|---|
| Web demo, page and API from the PC on one HTTPS address | **First** |
| Page on a static host, API on the PC | Later, if the page must open while the PC is off |
| Xcode install, free Apple Account (7 days) | **In parallel**, maintainer only |
| TestFlight, internal testers (99 USD/year) | **Next**, for the responsible person |
| TestFlight external, public stores | Not now: review, legal entity, regulatory status |
| Hosted CPU or GPU server | Only if the PC is too often off |
| Open router port, or server listening on the Wi-Fi | Rejected |

## Decision
1. **Web demo before the native app.** It needs no signing, and its server change is needed by the native app too.
2. **Reaching the PC:** Tailscale Serve for the maintainer. For the responsible person, a Cloudflare tunnel limited to named e-mail
   addresses: a quick tunnel per session first, a named tunnel with Access if it becomes regular.
3. **The server keeps listening on `127.0.0.1`.** A test-access mode, started by hand, accepts one exact public host name and requires a login.
   The contract is changed first, by its own PR.
4. **The app accepts one extra address**, fixed by the build and `https` only. Users cannot type another one.
5. **Printed test pages only.** No real patient ECG until ethics and data rules are settled. The build says so before the camera.
6. **Nothing is stored:** no photo, no e-mail address in the logs. The tunnel is closed after each session.

## Consequences
- The PC must be on, awake and free of other GPU jobs during a session.
- Cloudflare can technically see the test photos. This is acceptable for test pages, and **not** for patient ECGs.
- A mistake in the tunnel settings could open the server to strangers. The host check, the login and the size and rate limits reduce this risk.
- The contract, both READMEs, the data management plan and hazard H-11 need updates.
- Android stays the pilot platform ([ADR 0002](0002-android-first.md)); this ADR only orders the first tests.

## Notes
- 2026-12-26: the maintainer chose the Cloudflare quick tunnel first, before Tailscale: one responsible person opens the app as a website, on
  a phone or a computer. Started with `scripts/start-web-demo.ps1`, always limited to named e-mail addresses.
- 2026-12-27: the maintainer dropped the e-mail check for this demo; the access code (20 random characters) is the only lock. This changes
  point 2 of the decision, for printed test pages only. Accepted risk: anybody with the link reaches the login page. The check stays
  available (`-AskMails`) and must be decided again before any patient data.

## Open (maintainer)
Accept the change to the contract; create the Tailscale account; buy a domain or not; join the Apple programme (99 USD/year) or not; choose the
permanent app identifier.
