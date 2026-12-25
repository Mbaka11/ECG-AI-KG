"""All limits of the quality check, each with the reason for its value.

"Real" = our own photos; "copies" = degraded copies of good photos (degrade.py). The values were set on
the even pages and the numbers below describe those. They come from one phone, one session and one page style: developer drafts, to be
measured again on the local ECG paper.
"""

# --- before the network ------------------------------------------------------------------------------

# Below this nothing on a page is legible; also protects the image filters. Not tuned.
MIN_IMAGE_SIDE_PX = 300

# Brightness of the paper, 0-255. Real photos: 188 or more. Noisy copies at 55 read 5 to 8 leads, at 27 6 to 7.
# The limit sits above them because nothing between 55 and 188 was measured, and light is easy to add.
DARK_PAPER = 80

# A pixel counts as burnt out when all three colours reach this value: no ink can be seen there.
SATURATED = 250

# Burnt-out share of the grid (%). Real photos: 0.014 at most, flash included. A copy at 0.6 lost about
# two leads. At 0.3 the hidden patch is already about as wide as one heartbeat on the strip.
GLARE_PCT = 0.3

# Distance from the grid to the picture edge, % of the long side. Real photos: 1.7 or more. When the
# grid runs out of the picture the distance is 0 to 0.05.
MIN_EDGE_PCT = 0.5

# Long side of the grid in the photo, pixels. Real photos: 2000 or more. Copies at about 1250 were read
# normally; at 740-1100 some lost half of the leads.
MIN_GRID_PX = 1000

# Steepest ink edges on the flattened page (0-1). Real photos: 0.285 or more. Hand-shake copies with 1 to
# 4 leads read: 0.15 or less. Halfway, although slightly soft copies (0.16-0.19) were still read well:
# hand shake destroys the narrow QRS first, so a retake is the safer mistake.
MIN_SHARPNESS = 0.215

# Do grid lines two squares apart agree (0-1)? Flat pages: 0.85 or more; folded: 0.71 or more; page torn
# apart by a hard shadow or a wrong crop: 0.39 or less.
MIN_REGULARITY = 0.5

# How far grid lines stray from a flat sheet, % of page width (0.3 % is about 0.8 mm on A4). Flat real
# photos: 0.17 or less; folded: 0.70 or more. Copies bent by 0.25 lost one lead, by 0.5 about half.
MAX_BEND_PCT = 0.3

# --- after the network -------------------------------------------------------------------------------

# Share of a lead where a trace was seen. Good pages: 0.94 or more in the worst lead. A 20 % hole in
# 2.5 s (0.5 s) can hide a whole beat. A lead below this is marked unusable, the page is not refused.
MIN_READ = 0.8

# Height of a lead (mV). Smaller is a flat line (same limit as ecg_rules), larger does not fit in the
# space of one row on a 3x4 page (6 mV = 6 cm).
MIN_SIZE_MV, MAX_SIZE_MV = 0.05, 6.0

# Usable leads needed, of 12. Good pages have 12. Two may be missing: the rhythm needs only the strip,
# and the server tells the user when patterns had too few leads.
MIN_LEADS = 10

# Median distance of the traces from where a 3x4 page prints them (mV, 1 mV = 1 cm). Good pages: 0.17 or
# less; two-column pages: 0.65 or more.
MAX_OFFSET_MV = 0.3

# Growth of that distance from one row to the next (mV). Good pages: 0.15 or less. An upside-down page
# gives 7.1 to 7.2, twice the row spacing, because the rows are named from the wrong end. Limit: half.
REVERSED_ROWS_MV = 3.6

# Do the short leads beat at the same moments as the strip (median correlation)? Good pages: 0.75 or
# more; page cut on the right: 0.1 or less.
MIN_BEAT_MATCH = 0.6

# Einthoven's law, best of II = I + III and 1.5 II = aVF - aVR (correlation). Good pages: 0.72 or more.
MIN_EINTHOVEN = 0.5

# The strip is another lead: it copies a short lead almost perfectly and obeys Einthoven clearly less.
# Pages with lead I as strip: 0.98 and a gap of 0.33; good pages: a gap of 0.11 or less.
STRIP_COPY, STRIP_COPY_GAP = 0.95, 0.2
