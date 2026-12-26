# ADR 0009 - Full offline analysis on the phone with a small student digitiser

Status: **proposed** (2026-12-26). If accepted, it refines [ADR 0006](0006-inference-location.md) (inference location) and
[ADR 0004](0004-digitiser-approach.md) (digitiser). Evidence: [research 19](../research/19-offline-on-device.md).

## Context
Clinics may have no internet, so the complete analysis must run on the phone, mid-range Android first, then iPhone. The digitiser network is
the only heavy part: 59.2 M parameters, 299 GMAC per tile, 36 passes per page today. The classifier needs 0.4 GMAC per model.

In a check on 6 photos, 4 passes read as many leads as 36 (61 of 72). A 75 % image (28 of 72) and a simple simulated int8 version (55 of 72) were
worse. No weights of a better or smaller digitiser with a usable licence were found (ADR 0001). No timing on a mid-range phone was found.

## Decision
1. **Goal:** the whole analysis runs on the phone without a server. The server stays as the reference for tests.
2. **Digitiser:** train a small student (about 1 to 5 M parameters) on synthetic pages and on the outputs of the present network. The present
   network with 4 passes is the reference, and the fallback for strong phones.
3. **Speed first:** time untrained students on real phones before any training.
4. **Runtime:** ONNX Runtime through `flutter_onnxruntime`, behind a Dart interface. `flutter_litert` is the second choice. This changes the order in
   ADR 0006.
5. **Other steps:** rewritten in Dart, with `opencv_dart` for image geometry. Python stays the reference; golden tests compare every step, and the final
   urgency must be identical.
6. **Safety:** the result is grey until every step has finished. A crash, time limit, lack of memory, wrong checksum or failed self-test
   stays grey. The rules of contract v1 do not change.
7. **Weights** are shipped inside the app at first. Later updates are signed, checked, switched as one set, and can be rolled back.

The numeric pass criteria are in section 7 of the research note. They are fixed before the experiments and changed only by a PR that gives the
reason.

## Alternatives
- **Present network unchanged:** too slow (about 10,800 GMAC per page).
- **int8 or a smaller image only:** lost leads in our check. int8 is tested again with a real converter.
- **Another digitiser:** licences of the weights unknown or not allowed.
- **Rhythm offline, the rest online:** no 12-lead answer without internet. Kept as the fallback if the student fails.

## Consequences
- We train a digitiser, which earlier notes had excluded.
- Two versions of the rules exist (Python and Dart); golden tests are needed at every change.
- Real phones are needed early: one 4 GB Android, one better Android, one iPhone.
- A fresh photo set is needed before any claim about the student in the field.

## Open
Maintainer: accept training a student; which phones for the tests; lowest phone supported.
