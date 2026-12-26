# 19 - Running the whole analysis offline on a phone

Date of research: 2026-12-26. Updates [note 13](13-deployment-on-device-vs-server.md) (2026-11-04), which compared phone and
server. This note asks only: how do we get the **complete** analysis on the phone, with no server?
Decision proposed in [ADR 0009](../adr/0009-offline-analysis.md).

Marks: **[V]** source page or file read. **[M]** measured on this PC for this note. **[P]** only a search summary or a
secondary source seen. **[E]** our own estimate or reasoning. **[U]** not verified. A developer's own claim is marked as such
even when we read the page.

## Summary

1. **It is possible.** One research app already analyses ECG photos entirely on an iPhone, and one open project says it runs a
   U-Net digitiser on an iPhone 14 Pro in about 2 s (developer's claim, no accuracy given). We found no equivalent for
   mid-range Android.
2. **Everything except the digitiser network is small.** The classifier needs 0.4 billion multiply-adds (GMAC) per model. The digitiser
   needs **299 GMAC per tile**, and today **36 passes per page: 10,800 GMAC**.
3. **Most of that may be waste.** On 6 of our photos, 4 passes instead of 36 read the same number of leads (61 of 72). This
   is a very small sample; it must be repeated on all photos.
4. **Two shortcuts look bad.** A smaller image (75 %) read only 28 of 72 leads. A simple simulated int8 version read 55 of 72.
5. **Recommendation:** train a **small student network** on synthetic pages and on the masks of the present network, and run it
   with ONNX Runtime. Rewrite the other steps in Dart. Before training, time *untrained* students on a real phone: speed does not
   depend on the weights. Keep the present network with 4 passes as the reference and as a fallback for strong phones.
6. **First experiment, on this PC:** 4 passes against 36 on all test photos. It also makes the present server faster.

## 1. Our network, measured

Method: weights loaded read-only in `venv-digitiser`, CPU only (Ryzen 5 5600X, 4 threads), PyTorch 2.14. Multiply-adds are counted with
a hook on every convolution.

| Quantity | Value | Mark |
|---|---|---|
| Architecture | Plain 2D U-Net, 9 levels, 32 to 512 channels, 42 convolutions + 8 transposed convolutions, InstanceNorm, LeakyReLU | [M] |
| Parameters | 59,205,192 | [M] |
| Weights, float32 / float16 / int8 | 237 / 118 / 59 MB (computed). The 475 MB file on disk also holds training state | [M] |
| Input | 1 channel (red), page 2200 x 1700 | [M] |
| Tile | 1280 x 1024, 13 output classes | [M] |
| One pass (one tile) | **299 GMAC** | [M] |
| Tiles per page | 9 with the present overlap (50 %), 4 with the least overlap that covers the page | [M] |
| Passes per page today | 9 tiles x 4 mirrored versions = **36**, about 10,800 GMAC | [M] |
| Passes without mirroring, 4 tiles | **4**, about 1,200 GMAC | [M] |
| Time per pass | 3.7 s, about 80 GMAC/s | [M] |
| Extra process memory during a pass | about 1.55 GB, with PyTorch's own work buffers | [M] |
| Lowest possible working memory | about 670 MB float32, 335 MB float16, 170 MB int8: the last level alone holds 128 channels at full tile size | [E] |
| Classifier | 3.32 M parameters, 13.4 MB, 0.42 GMAC, 23 ms on one PC thread; three seeds = 40 MB | [M] |

Merging tiles also costs memory: 13 class maps at page size are 194 MB in float32. A phone version should keep only the winning class
and its score. [E]

Correction to note 13: its int8 size (about 114 or 160 MB) came from a wrong parameter count. The right value is about 59 MB.

### Quick accuracy check (6 photos, exploratory)

The photos were fixed before the run: every 25th of the 141 photos with a 3x4 layout. "Leads read" and the urgency rule are those of
[`score_variants.py`](../../ml/digitise/score_variants.py).

| Version | Passes | Leads read | Median SNR per photo (dB) | Rhythm urgency differs from the true signal |
|---|---|---|---|---|
| Saved result, 36 passes (GPU) | 36 | 61/72 | 9.0, 12.9, 12.2, 11.9, 8.1, 11.4 | 2 of 6 |
| **No mirroring, 4 tiles** | 4 | **61/72** | 11.9, 14.2, 11.4, 12.0, 7.9, 9.7 | 0 of 6 |
| Same, int8 simulated | 4 | 55/72 | 10.2, 12.1, 11.0, 11.3, 7.9, 9.5 | 1 of 6 |
| Same, page at 75 % | 4 | 28/72 | 8.0, 7.6, 4.6, 5.0, 6.0, 5.6 | 4 of 6 |
| Same, page at 58 % (2 photos) | 1 | 0/24 | -5.4, -0.3 | 1 of 2 |

All [M]. Read with care:
- Six photos show a direction, not a result. The saved run is older than `clean_mask.py`, so the first two rows differ in more than
  the number of passes.
- int8 was **simulated** in PyTorch: 8-bit weights per channel, 8-bit inputs of each convolution, ranges from one other photo by simple
  min/max. A real converter with better calibration may do better, or worse.
- The int8 mask still overlapped the float mask by 98 to 99 % (Dice) while 6 leads were lost. **Mask overlap must not be the pass
  criterion. Leads read and urgency must be.**
- The present network fails at lower resolution because it was not trained for it. A student trained at that size may not. [E]

## 2. State of the art

### 2.1 Already on a phone

| Project | What it shows | Accuracy published? | Licence | Mark |
|---|---|---|---|---|
| [CarDSScan](https://apps.apple.com/us/app/id6751209518) (CarDS Lab) | iPhone app, photo of a 12-lead ECG, models "entirely on your iPhone", 243 MB, iOS 17.6+, research use only. The names of its models suggest that it reads the image **directly**, without making a signal [E] | Not on the page | Closed | [V] store page |
| [PierreElias/ecg-digitizer](https://github.com/PierreElias/ecg-digitizer) | iOS app, U-Net of Open-ECG-Digitizer through ONNX Runtime. States 0.8 s for segmentation and about 2 s in total on an iPhone 14 Pro | No | No licence file; built on CC BY-SA code | [V] page; timing is the developer's claim |
| [ECGLight](https://arxiv.org/html/2607.07683) | Called "on-device", but measured on a laptop: 25 to 30 s, YOLOv11x models of 57 to 62 M parameters. No phone test | 4.5 dB on degraded synthetic pages | [Non-commercial](https://github.com/derekluo/ECGLight), uses AGPL YOLO | [V] |

We found **no** published paper-ECG digitiser timed on an Android phone, and **nobody** running nnU-Net on a phone. The
[nnU-Net ONNX exporter](https://github.com/MIC-DKFZ/nnUNet/pull/1826) was closed without being merged [V]. That is not a blocker: the trained
network is an ordinary PyTorch U-Net and can be exported alone. [E]

### 2.2 Digitisers since 2024

The main change since note 13 is the Kaggle competition "PhysioNet - Digitization of ECG Images" (October 2025 to January 2026).

| Method | Result | Size | Code licence | Weights licence |
|---|---|---|---|---|
| ECG-Digitiser (ours), 2024 winner | [12.15 dB hidden set](https://arxiv.org/html/2410.14185v1) [P] | 59 M, 10,800 GMAC as used | BSD-2 [V] | In the same repository; no separate statement [V] |
| [Kaggle 1st](https://www.kaggle.com/competitions/physionet-ecg-image-digitization/leaderboard) | 23.33 dB [P] | Not published | Proprietary [P] | None |
| [Kaggle 3rd](https://github.com/tanghaozhe/physionet-ecg-image-digitization-3rd-place) | 22.76 dB [P]; page flattened with grid points, then a U-Net at 4352 x 1696 | ResNet34 to ConvNeXt V2 encoders | None stated [V] | Unknown |
| [Kaggle 5th](https://github.com/dangnh0611/kaggle_ecg_digitization) | 22.63 dB; five steps, grid points at 2048 x 2048 | ConvNeXt-Large + VGG19 and more, 19 GB of checkpoints | MIT [V] | "Unknown" on Kaggle [V] |
| [Kaggle 6th](https://github.com/GWwangshuo/Kaggle-2025-PhysioNet) | **21.61 dB with one U-Net of 21.8 M parameters** that gives the signal directly | 21.8 M | None stated [V] | "Unknown" [V] |
| [hengck23, steps 0 and 1](https://github.com/hengck23/kaggle-physionet-ecg-image-digitization) | Finds the page and the grid points; used by many teams | 278 MB for the demo weights | MIT [V] | "Unknown" on Kaggle [V] |
| [Open-ECG-Digitizer](https://arxiv.org/html/2510.19590) | Phone photos: 10.5 dB (iPhone), 12.2 dB (OnePlus); scans 19.7 dB; 16.8 s on a PC CPU | Not stated | CC BY-SA 4.0 [V] | Same repository; not allowed by ADR 0001 |
| [ECGtizer](https://github.com/UMMISCO/ecgtizer) | Classical, for PDF and scans, not photos | Small | Unlicense [V] | - |

- Competition scores and our SNR use different data and rules. **They cannot be compared directly.**
- The competition's images appear to be the PTB-XL part of [ECG-Image-Database](https://arxiv.org/abs/2409.16612) (977 records in both) [E]. We found
  no licence for that dataset ([note 09](09-dataset-followup.md)). Weights trained on it are therefore **not usable in the product** until this is clear.
- What we can reuse is the **idea**: flatten the page with the grid points first, then use a moderate network.

**A warning about our own digitiser.** An [independent study](https://github.com/Ishaanv1905/Ecg-digitization-robustness) (one GitHub project, MIT, not peer
reviewed) ran the same ECG-Digitiser on 7,785 images. Colour scans lost 0.006 AUROC, but phone photos of a print fell from 0.93 to 0.69, with a median
SNR of -11.8 dB. [V] It did not crop the page as we do, and it used an upstream rule that rescales the signal above 10 mV, which our
code does not call. Our own raw photos gave -7.8 dB and the cropped ones 12.5 dB, so cropping explains a large part. It still shows
that 79 % on our photos may not hold elsewhere.

**A second caution.** The present network was trained on 66,600 images made from PTB-XL [M, `dataset.json`]. That is about three per record of the
whole dataset, so it may have seen the ECGs that we printed. Our 79 % may be optimistic. [E]

### 2.3 Making a network smaller

| Evidence | Result | Mark |
|---|---|---|
| [Distilled nnU-Net, 3D brain MRI](https://arxiv.org/html/2601.09191v1) | 94 % fewer parameters, 98.7 % of the Dice kept, CPU time 83 s to 27 s | [V] in note 13 |
| [int8 nnU-Net, 3D CT](https://arxiv.org/html/2501.17343) | 26.9 to 8.9 MB, Dice 0.901 to 0.895. NVIDIA GPU, not a phone | [V] |
| [U-Net for photos on phones](https://arxiv.org/pdf/2004.12599), about 240 GMAC, 2020, through NNAPI | With transposed convolutions: 1.9 s (OPPO Reno3 5G), **32 s** (Pixel 4), **54 s** (Mate30 Pro), because the AI chips of the last two did not support them. With bilinear upsampling: 1.5, 8.4 and 1.2 s. Simple int8 lost about 2 dB of image quality | [V] tables 2 to 4 |

We found no work that distils an ECG digitiser, and none on thin traces in int8. Dice on organs says little about a line three pixels
wide; our own check above shows this.

## 3. Runtimes that Flutter can use

Versions read on 2026-12-26.

| | ONNX Runtime | LiteRT (TensorFlow Lite) | ExecuTorch | Core ML | NCNN |
|---|---|---|---|---|---|
| Flutter package | [`flutter_onnxruntime`](https://pub.dev/packages/flutter_onnxruntime) 1.10.0, 2026-11-29 | [`flutter_litert`](https://pub.dev/packages/flutter_litert) 4.5.0, 2026-12-16 | [`executorch_flutter`](https://pub.dev/packages/executorch_flutter) 0.9.1, 2026-11-15 | Through the other runtimes, or own Swift code | We did not look for a maintained one; own FFI code [U] |
| Licence, package / engine | MIT / MIT | Apache-2.0 / Apache-2.0 | MIT / BSD | Apple system library; [tools BSD-3](https://github.com/apple/coremltools) | - / BSD-3 |
| Android | CPU, XNNPACK, NNAPI | CPU (XNNPACK), GPU | CPU (XNNPACK); Vulkan experimental | - | CPU, Vulkan |
| iPhone | CPU, Core ML. iOS 16+ | CPU, Metal, Core ML | CPU, Core ML | All | CPU, Vulkan [U] |
| Our operators | [Core ML provider](https://onnxruntime.ai/docs/execution-providers/CoreML-ExecutionProvider.html) lists Conv, ConvTranspose, InstanceNorm, LeakyRelu, Concat. The [XNNPACK provider](https://onnxruntime.ai/docs/execution-providers/Xnnpack-ExecutionProvider.html) does **not** list InstanceNorm and LeakyRelu | [XNNPACK](https://raw.githubusercontent.com/google-ai-edge/LiteRT/main/tflite/delegates/xnnpack/README.md): TransposeConv, LeakyRelu, Concat in float and int8. InstanceNorm not mentioned: it would be split into smaller operators [E] | Not checked [U] | See ONNX Runtime | Not checked [U] |
| Limits | Android GPU not verified [U] | GPU interface takes float32 models only | Youngest package | iPhone only | Most work for us |
| Size | Android library: 45.6 MB for all processor types together [M]; one type is smaller [E] | GPU part about 3.3 MB on arm64; rest not found | Not found | 0 | Not checked |

All cells are [V] from the linked page unless marked. [NNAPI is deprecated](https://developer.android.com/ndk/guides/neuralnetworks/migration-guide) since Android 15 [V]:
do not build on it.

**Choice: ONNX Runtime first.** The same file runs on the PC, on Android and on the iPhone, so "same answer as Python" is easy to test.
`flutter_litert` is the second choice, if Android needs the GPU. This changes the order in ADR 0006. A student network should use
BatchNorm, ReLU and bilinear upsampling instead of InstanceNorm, LeakyReLU and transposed convolutions: these are common on every runtime [E],
and section 2.3 shows what one unsupported operator can cost.

### Speed: what is published, what we estimate

**Published.** No timing of a comparable segmentation network on a mid-range phone CPU was found. The nearest public anchor is
[NCNN's benchmark table](https://github.com/Tencent/ncnn/blob/master/benchmark/README.md) [V]. VGG16 also consists of 3x3 convolutions and needs about 15.5 GMAC [E]:

| Chip | VGG16, CPU | = GMAC/s [E] | 4 passes of our network (1,200 GMAC) | Student, 72 GMAC |
|---|---|---|---|---|
| Snapdragon 675, 2 threads | 565 ms | 27 | 44 s | 2.6 s |
| Snapdragon 660, 8 threads | 556 ms | 28 | 43 s | 2.6 s |
| Snapdragon 765G, 4 threads | 122 ms (GPU: 438 ms) | 127 | 9.4 s | 0.6 s |
| Snapdragon 888, 8 threads | 57 ms | 270 | 4.4 s | 0.3 s |

**The last two columns are our estimates [E], and they are optimistic**: VGG16 works on tiny images that fit in the cache. Real times may be
two to four times longer, plus heat. In this table int8 was often *slower* than float on the CPU, so int8 must be timed, not
assumed faster. The target is under 20 s for the whole offline run (C-42).

Reading: today's 36 passes are out of reach. Four passes may work on a good phone, not on a cheap one. A student fits almost everywhere.

## 4. The code that is not a network

About 1,400 lines of Python in `ml/quality`, `ml/ecg_rules`, `crop_page.py` and `clean_mask.py` [M], plus the mask-to-signal functions, the
orientation check, `unstretch` and `safety.py`.

| Part | What it needs | Difficulty |
|---|---|---|
| Crop, photo check | About 30 OpenCV functions, one small Fourier transform | Medium: many thresholds |
| Rotation | Canny, Hough lines, image rotation | Low |
| Mask to signal | Column means, linear interpolation, NaN for gaps | Low |
| Beat detection | One NeuroKit2 method: 5th-order Butterworth high-pass forwards and backwards, a mains filter, box smoothing, peaks by prominence. About 80 lines, MIT | Medium: the edges of the filter must match SciPy |
| Rules, urgency | Plain logic | Low |

| Option | For | Against |
|---|---|---|
| **Dart + [`opencv_dart`](https://pub.dev/packages/opencv_dart)** (Apache-2.0, 2.3.3, 2026-11-24) | One language with the app, tests run on the PC and in CI, no extra build chain | OpenCV 4 in the package, 5.1 on our server: small differences. Numeric code is written by hand |
| C++ through FFI | Fast, can also be called from Python | Android and Xcode builds to maintain, memory errors |
| Rust through FFI | Safe and fast | New language, OpenCV binding needed, fewest helpers |

**Choice: Dart** [E]. The heavy loops are inside OpenCV or the network. Move a function to C++ only if it takes more than 1 s on the phone.

**Proving equality.** Python stays the reference. A script saves the input and output of **every step** for fixed cases; the Dart
tests load them. Real photos and PTB-XL signals stay out of git, so CI uses synthetic cases and the full set runs locally.

| Step | Tolerance, fixed now |
|---|---|
| Page corners | at most 3 pixels of a 2200-pixel page |
| Mask, same model file on PC and phone | at least 99.9 % of pixels equal |
| Signal from the same mask | at most 0.01 mV on 99.9 % of samples; gaps in the same places |
| Beats | same number, each within 4 ms |
| Heart rate | within 0.5 beats per minute |
| Classifier score | within 0.001, and the same side of every threshold |
| Quality reasons, usable leads, **final urgency** | **identical in every case** |

Cases close to a threshold must be added on purpose; that is where two versions disagree.

## 5. Options

| | Accuracy risk | Speed on a mid-range phone [E] | Size | Work | Licence |
|---|---|---|---|---|---|
| (a) Present network as it is (36 passes) | None | 85 s to 7 min or more | 237 MB | Low | OK |
| (a2) Same, 4 passes, float16 | Low, to be proved (E1) | 10 to 45 s, up to 4 times more | 118 MB | Low | OK |
| (b) int8, pruning, lower resolution | **High**: 55/72 and 28/72 in our check | int8 may not be faster | 59 MB | Medium | OK |
| **(c) Small student** | Medium: must be trained and proved | about 0.5 to 10 s | 1 to 20 MB | High: several weeks part-time [E] | OK: PTB-XL is CC BY, ECG-Image-Kit is BSD-3, the teacher is BSD-2 |
| (d) Another digitiser | Unknown on our photos | Winners use several large networks | 80 MB to 19 GB | High | **Blocked** for all weights found |
| (e) Hybrid: rhythm offline, the rest online | Low for rhythm, but **no 12-lead answer offline** | Under 1 s | Small | Medium; two paths to keep equal | OK |

(e) does not reach the goal. It also needs a signal without the network, which is not proven. It is the fallback if (c) fails; then the
offline answer is grey, or yellow/red for a clear rhythm problem, never green.

Skipping the signal and classifying the image directly, as CarDSScan seems to do, would be smaller still. It would lose the drawing of what
was read and the rhythm rules, which are our safety net. Not recommended. [E]

### Shape of the student [E]

- U-Net, 6 levels, starting at 8 or 16 channels: 1.3 or 5.2 M parameters, 18 or 72 GMAC per tile (counted in note 13), so **72 or 288 GMAC per page**
  with 4 tiles. Working memory of a tile about 170 or 335 MB in float32, half in float16.
- Training pages: PTB-XL signals drawn with ECG-Image-Kit, then photo defects (blur, light, perspective, folds). The true mask is known, and the
  teacher's soft output is added. Fold 10 and every printed record are excluded.
- Our 149 photos are for the final test only, never for training. They have already been used to choose settings, so a fresh set is needed before
  any field claim.
- Folded pages (17 % of leads read today) can only improve if folds are in the training pages.

## 6. Running it safely on a phone

**Safety: a failure is never green.** The rules of the [contract](../contracts/analysis-v1.md) move to the phone unchanged. In addition:
- The result starts as grey and is written once, after every step has finished. A killed app, a time limit, too little memory, a model that does not load
  or a wrong checksum all leave grey, with the step named in `failed_steps`.
- A self-test runs after each install or update and after a change of phone software: one built-in synthetic page must give the stored answer.
  If it fails, analysis is off and the app says so.
- NaN or infinite outputs count as a failure. GPU and Core ML may give slightly different numbers than the CPU, so each one must pass the golden tests on that
  phone, otherwise the CPU is used.
- "Patterns unavailable" must stay visible, as today.

**Model updates and integrity.** Ship the weights inside the app for the first version: the store signature covers them and nothing must be
downloaded in a clinic. Later, one signed list (Ed25519) gives file names, sizes, SHA-256 and the lowest app version. Download only on
request, check, keep the old set, change all parts together (networks, thresholds and rules belong together), run the self-test, then
switch. Every result stores the versions. No ONNX or `.pth` file from another place is ever loaded. [E]

**Memory.** Android 17 introduces [memory limits per app](https://android-developers.googleblog.com/2026/08/app-broader-memory-limits.html), planned over the next year for phones with 4 GB and
more; an app above its limit is stopped. The article gives no numbers. [V] So: aim for a peak under 500 MB, load one network at a time, release
it before the next, and save the photo and the step before starting. The app then restarts with a grey "not finished", not with an empty screen.

**Heat and battery.** One analysis lasts seconds, so battery use should be small; it is unmeasured [U]. Heat matters for series. Android offers
[`getThermalHeadroom`](https://developer.android.com/games/optimize/adpf/thermal) from version 11 [V]. If the phone is hot, wait and tell the user; never change to a less accurate model
silently.

## 7. Plan, with criteria fixed now

The baseline is the present pipeline, **re-run with the present code** on the same photos. "Points" are percentage points.

| # | Experiment | Where | Go if |
|---|---|---|---|
| **E1** | 4 passes without mirroring against 36 passes, all 141 scored photos | **This PC**, a few minutes of GPU | Leads read at most **2 points** lower; same urgency in at most **1 photo fewer**; **no** additional under-triaged photo |
| E2 | Export to ONNX: present network and three *untrained* students (1.3 M, 5.2 M, one with a reduced first layer). Compare PyTorch and ONNX Runtime | **This PC**, CPU | At least 99.9 % of mask pixels equal on 10 pages |
| **E3** | Time and memory of the E2 files: 20 runs in a row | **Real phones**: one Android with 4 GB, one with 6 to 8 GB, one iPhone | Slowest of the last five runs at most **12 s** per page for the network, peak app memory at most **500 MB**, no crash. The rest of the 20 s is for the other steps |
| E4 | float16 and real int8 (calibration on 100 synthetic pages) | **This PC** | Same limits as E1. If int8 fails, use float16 |
| **E5** | Train the largest student that passed E3 | Colab, then this PC | On synthetic test pages at most 2 points below the teacher; then once on the photos: at least **77 %** of leads read, same urgency in at least **92 %**, at most **2** under-triaged |
| E6 | Dart version of the other steps | **This PC** | Table of section 4, all cases, urgency identical |
| E7 | Everything together in flight mode, 30 pages photographed with the phone | Real phones | Under **20 s** in 95 % of cases, urgency identical to the PC in 30 of 30, and forced failures (app killed, broken file, no memory) give grey **every time** |

- Stop rules: if the smallest student fails E3 on the 4 GB phone, raise the minimum phone or go to option (e). If E5 fails twice, go to (e), or to (a2) for the
  phones that passed.
- E1, E2, E4 and E6 need only this PC. E3 and E7 need real phones; an emulator says nothing about speed. The iPhone also needs a Mac or a cloud build [E].
- Order: E1 and E2, then E3 **before** any training. E6 can run in parallel.

## 8. Not verified

- Speed and memory of any candidate on any phone. This is the main gap.
- Android GPU use through `flutter_onnxruntime`, and how well each runtime handles InstanceNorm on a GPU.
- Licence and rules of the Kaggle competition data and the write-ups: the pages did not load without an account.
- Whether the present network was trained on our printed records.
- Which phones feldshers really have (open since [note 13](13-deployment-on-device-vs-server.md)).
