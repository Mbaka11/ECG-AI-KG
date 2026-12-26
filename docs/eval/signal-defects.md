# Three defects of the signal path (2026-12-25)

Photo of a paper ECG -> digitised signal -> rhythm rules. Research output, not a clinical validation.
No clinical threshold (rates, urgency levels, irregularity cut-offs) was changed.

## 1. False beats in the rhythm rules

**Question.** On the true signal of printed page 20 (record 611) and page 25 (record 10806) the rules said
yellow, "irregular rhythm", but green on the photos IMG_9065, IMG_9177 and IMG_9182. Which one is right?

**Answer: the photo. The extra beat is false.** At 5.8 s (page 20) and 6.6 s (page 25) there is only flat
baseline, in all 12 leads. The detected "beat" has 6 % of the slope of the real ones, and the real beats
before and after it are evenly spaced. No finding was missed.

**Cause.** NeuroKit compares the slope of the signal with 1.5 x its mean over the surrounding 0.75 s. In a slow
rhythm, or at the end of the strip, that window contains no QRS: the threshold falls to the noise level.
About half of the false beats are in the last 0.3 s of the strip.

**How often.** All of PTB-XL, lead II (100 Hz records resampled to 500 Hz). A beat is called false when the
other 11 leads show nothing there (median slope under 30 % of their usual beat). Folds 1-8: 2813 false beats of
208 879, in 1979 of 17 394 strips (11 %).

**Fix** (`drop_flat_beats`). A beat with less than 15 % of the slope of the strip's steep beats is dropped.
Timing is not used, so an early beat is never suspicious in itself. The irregularity rule still runs on
the same strips as before: without this, going from 8 to 7 beats would have switched it off and turned
two complete AV blocks from yellow to green. The 15 % limit was chosen on folds 1-8. It removes 30 % of the
false beats. At 20 % the first small ventricular beats disappear, so we stopped there.

"Irregular rhythm" flagged, before -> after, Wilson 95 % interval; difference with patient bootstrap:

| Label | Folds 1-9 (1-8 used for the choice) | Fold 10 (run once) | Difference, fold 10 |
|---|---|---|---|
| AF | 1181 -> 1177 of 1362 (86.7 -> 86.4 %) | 135 -> 134 of 152 (88.8 -> 88.2 % [82.1, 92.4]) | -0.7 pt [-2.1, 0] |
| Ventricular premature beats | 847 -> 847 of 1029 | 100 -> 100 of 114 (87.7 % [80.4, 92.5]) | 0 |
| Atrial premature beats | 268 -> 267 of 358 | 25 -> 25 of 40 (62.5 % [47.0, 75.8]) | 0 |
| Bigeminy, trigeminy | 87 -> 87 of 92 | 9 -> 9 of 10 | 0 |
| Complete AV block | 13 -> 13 of 14 | 2 -> 1 of 2 | |
| Sinus bradycardia, no irregular label (false alarm) | 131 -> 82 of 556 (23.6 -> 14.7 %) | 16 -> 6 of 60 (26.7 -> 10.0 % [4.7, 20.1]) | -16.7 pt [-26.7, -8.1] |
| Normal, no irregular label (false alarm) | 330 -> 295 of 7864 (4.2 -> 3.8 %) | 28 -> 24 of 874 (3.2 -> 2.7 % [1.9, 4.1]) | -0.5 pt [-0.9, -0.1] |

- AF shown yellow or red: 1205 -> 1203 of 1362 on folds 1-9, 137 -> 137 of 152 on fold 10.
- Rate: sinus bradycardia found under 60/min 526 -> 539 of 573 and 58 -> 59 of 64; tachycardia unchanged
  (720 of 744, 78 of 82).
- **Alarms lost.** Six AF strips, one with atrial beats and one complete AV block (11500, fold 10) go from "irregular" to
  "regular enough". We looked at each: the dropped beat is false every time. They had been flagged by luck;
  the real intervals are just under the cut-offs. The safety net is a little weaker for them.
- **Red gained.** 8 strips become red, "possible high-grade AV block": really slow and regular, below 40/min, which the
  false beat had hidden. Most are labelled sinus bradycardia, so this is over-triage by the existing rule.
- Fold 10 contains the two records that showed the defect. Two strips do not explain the difference.

On our 149 cropped photos, with holes bridged as the server does: "less urgent than the truth" 3 -> 0, "more urgent"
0 -> 1, same urgency 143 -> 145, refused 3 -> 3. The truth itself changed for pages 20 and 25.

**Found on the way, not changed in that PR: strips with fewer than 8 beats are never checked for irregularity**
(`AF_MIN_BEATS`). 62 of the 21 799 records are green although their intervals exceed both cut-offs;
at least 13 are labelled AF. In 10 s, 8 beats means about 48/min: slow AF can be shown green.

**Changed afterwards (`AF_MIN_BEATS_YELLOW`).** Strips with 4 to 7 beats are now checked with the same cut-offs, and are yellow at
most. Measured again on the merged code, all 21 799 records: 59 go from green to yellow and nothing else changes. Of these 59, 10 are
labelled AF, 1 atrial flutter, 4 normal. AF records not shown green: 1348 -> 1358 of 1514. On our 149 cropped photos no
urgency changes. To be confirmed by the cardiologist (OPEN_QUESTIONS C20).

## 2. Stretched short leads

**Cause.** The network gives a lead's class to a few pixels far away: on our pages the QR code, called aVR.
Upstream cuts the mask from the first to the last pixel, takes the lead for the 10 s strip, stretches
it to 5000 samples and reads its height from the strip's row. **The offset of about 10 mV has the same
cause** (wrong reference row), so nothing has to be subtracted afterwards.

**Fix** (`digitise/clean_mask.py`). Isolated pixels are removed from the class mask before upstream cuts it,
in `fast_digitise.py` and `run_digitiser.py`. Lead II, real long strips, and pages where more than a
quarter of the leads are too wide (other layouts, failed readings) are left alone.

Replayed on the saved masks (half size, so a few stray pixels are already gone):

| | Photos with a stretched lead | Leads read (r >= 0.9) with the later repair -> with the fix |
|---|---|---|
| Automatic crop (149) | 21 -> 0 | 562 -> 568 |
| Aligned on the original (149) | 29 -> 2 (two-column pages) | 631 -> 643 |
| Grey / black and white / flattened (50 each) | 10 -> 1 / 9 -> 0 / 6 -> 0 | 178 -> 183 / 176 -> 180 / 184 -> 187 |
| Original pages (54), raw photos (149) | unchanged | unchanged |

Affected leads of the crops: median offset 10.7 -> 0.08 mV, median r 0.07 -> 0.85 (r counts holes as 0 mV, which
makes the offset look worse than it was for the classifier).

**Live check**, real network on CPU: 10 photos, 8 with the defect. Stretched leads 9 -> 0, offset 10.1-10.6 mV ->
0.6 mV or less, one more lead read on 4 photos, none lost. The 2 other photos are identical to the bit. In
affected photos the other leads change slightly, because the time scale is now averaged over all short leads.

The later repairs (`classify.data.digitised_to_input`, the server's `unstretch`) stay in place. They change
nothing on the clean output of all 149 crops.

## 3. Crop under a hard shadow

**Cause.** The paper is found by brightness. A hard shadow makes half of the sheet as dark as the table, so the lit
half was returned as "grid".

**Fix** (`digitise/crop_page.py`).
1. The fine-line texture is relative to the local brightness and does not see the shadow. If the same patch of
   lines continues in the dark up to a blank margin, and is four-sided, it is the grid.
2. If the lines clearly go on beyond a side of the area found, with no blank band between, the function returns no corners
   ("only a part of the grid"). This covers paper whose grid runs to the edge, where step 1 cannot work.

**Real photos: corners of all 149 identical before and after.** Same for degraded copies of 6 photos with 17 other
defects (blur, folds, glare, dark, low resolution, cut).

Synthetic shadows: straight line or band, random place and angle, 20 to 70 % of the light left. Developed on
even pages, tested on odd pages. Right = every corner within 2 % of the page width.

| Odd pages | Right | Wrong, not reported | Refused |
|---|---|---|---|
| Our pages, before (1248 copies of 78 photos) | 314 (25 %) | 934 (75 %) | 0 |
| Our pages, after | 1215 (97 %) | 27 (2 %) | 6 |
| Grid up to the paper edge, after (416 copies of 26 photos, montage) | 85 (20 %) | 37 (9 %) | 294 (71 %) |

Of the 27 wrong ones half are off by less than 9 % of the width. The montage without margin is also a little off
without any shadow (7 of 26).

**A photo that used to be refused is now analysed, so the next steps were checked too:** 6 good photos x 4 shadow
levels, real network on CPU. All 24 pass both quality checks, 9 to 12 of 12 leads are read (0 before), and the
rhythm urgency equals that of the true signal in 24 of 24.

## Limits

- PTB-XL has 100 Hz copies here; only 49 records are at 500 Hz. Labels are per record, not per beat; "false beat" is
  our definition from the other leads.
- 70 % of the false beats remain (steeper noise, P and T waves): 10 % of regular slow strips are still
  flagged irregular on fold 10.
- Shadows are synthetic: no photo of a real hard shadow exists yet. One phone, one table, one page style.
- A page refused for "only a part of the grid" gets `reject` / `no_page` from `check_photo`, not `retake` as before,
  because `find_grid` reports no page at all. The answer stays grey either way; the wording may need a look.
- Since 2026-12-26 a page whose grid lines can be followed into the shadow is analysed even without a blank margin
  (`digitise/grid_lattice.py`, see `ml/digitise/README.md` section D); the shadow tables above are older.
- Full page finding now takes about 0.4 s instead of 0.3 s (CPU, one thread).
- `ml/quality/README.md` still says that a hard shadow is always refused; that is no longer true.

Plots, scripts and numbers: `data/signal_fixes/` (git-ignored).
