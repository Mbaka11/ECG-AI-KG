# backend - local analysis server

A photo of a paper ECG goes in, one JSON answer comes out, as written in
[docs/contracts/analysis-v1.md](../docs/contracts/analysis-v1.md). **Proof of concept, not a medical device.**
It listens on `127.0.0.1` only and keeps nothing. A phone can reach it only in the [test-access mode](#test-access-mode).

## Start

From the repository root, with [uv](https://docs.astral.sh/uv/) and the digitiser set up once as in
[ml/digitise/README.md](../ml/digitise/README.md):

```bash
uv run --project backend ecg-server
```

Then open <http://127.0.0.1:8000/>, a developer page where you can drop a photo. `GET /v1/health` says when the
network is loaded. In a git worktree, `data/` is missing: add `ECG_DATA_DIR=<main checkout>/data` in front.

| Variable | Default | |
|---|---|---|
| `ECG_DATA_DIR` | `../data` beside the repository, or `<repo>/data` | Where the digitiser, its weights and its Python environment are |
| `ECG_SERVER_PORT` | `8000` | The address stays `127.0.0.1` |
| `ECG_DIGITISER_TIMEOUT` | `120` | Seconds for one network pass; raise it without a GPU |
| `ECG_START_TIMEOUT` | `180` | Seconds to load the network; `start-web-demo.ps1` sets it from `-TimeoutSeconds` |

### Test mode without the GPU

```bash
uv run --project backend python backend/tools/make_demo_photos.py temp/demo   # synthetic photos, no patient
uv run --project backend ecg-server --replay temp/demo                        # then send temp/demo/photos/*.jpg
```

`--replay FOLDER` replaces **only the digitiser network** with outputs saved earlier (`crop/*.png` with
`sig/crop/*.npz`, as made by `ml/digitise/run_variants.py`; for our own test photos the folder is `data/photo_work`). The
photo check, corners, orientation, signal check, rules, classifier (on the CPU) and final urgency are the real code. The
page is recognised by its picture; a page that is not in the folder gives a grey answer with `failed_steps:
["digitise"]`. After the corners are moved, the saved output of the same photo is returned, so the mode does not
show the effect of the new corners on the reading. It can only be started with this option, never by an environment
variable, and it shows in `/v1/health` (`"source": "replay"`), in every answer (`model_versions.digitiser`) and in the app.

From the app: Flutter web on `localhost` is allowed (CORS); the Android emulator uses `http://10.0.2.2:8000`; a
phone on USB uses `adb reverse tcp:8000 tcp:8000`.

## Test-access mode

For a test with a phone: the server also gives the web app, behind a login, so that **one HTTPS address** is enough.
Rules: [contract, section 5](../docs/contracts/analysis-v1.md#5-test-access-mode). Decision still open:
[ADR 0010](../docs/adr/0010-phone-distribution.md). **Printed test pages only, never a patient's ECG.**

**On this computer** (nothing is open to the network):

```bash
cd mobile && flutter build web --release --no-web-resources-cdn --dart-define=ECG_TEST_ACCESS=same-origin && cd ..
uv run --project backend python -m ecg_server.access          # once: writes a random code to secrets/access-code.txt
uv run --project backend ecg-server --public-host pc.example.ts.net
```

Try it at <http://127.0.0.1:8000/> with the code from the file. Another port: `ECG_SERVER_PORT`. No GPU: add `--replay FOLDER`.
The code can also come from `ECG_ACCESS_CODE` or `--access-code-file FILE`. The server does not start without a strong code,
or with a web build that was not made for this mode.

**Only the maintainer, by hand** (accounts, terms and network access; never an agent or a script):

1. Accept ADR 0010. Give the PC a neutral name: the certificate makes it public.
2. Install Tailscale on the PC and the phone, and turn on HTTPS certificates.
3. Start the server with the exact `ts.net` name of the PC, then `tailscale serve 8000`. It must say "Available within your
   tailnet". Never use Funnel, a router port or another bind address.
4. Open `https://<name>/` on the phone and type the code. For a person far away, use a Cloudflare quick tunnel
   and start the server again with the name it prints (the script below does both). Send the code by another way than the link.
5. After the session: stop the tunnel, then the server. To change the code, delete the file and make a new one.

### Send a link to one person

`scripts/start-web-demo.ps1` does steps 3 to 5 with a Cloudflare quick tunnel. Only the maintainer runs it: it opens this computer to
the people who have the link and the access code. Once: install [cloudflared](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/)
2026.9.2 or later, read Cloudflare's terms, and make the web build (above). Then stop the usual server and run:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start-web-demo.ps1    # -Port 8010, -Replay temp\demo (no GPU)
```

It opens the tunnel, starts the server under the generated name and prints the link. The visitor types our access code, nothing else.
Send that code by another way than the link.
**Ctrl+C** (or closing the window) stops the tunnel, then the server. The link is new each time and works only while the script runs.

- **The access code is the only lock** (maintainer's decision, test pages only). A stranger with the link sees the login page, and ten wrong
  codes stop new logins for up to 5 minutes. If the link and the code leak together, delete the code file and start again.
- `-AskMails` adds a second lock: Cloudflare then lets in only the typed e-mail addresses, with a PIN sent by e-mail. In this mode an old
  cloudflared, or a tunnel that does not confirm the check, stops the script.
- The addresses are in no file or log of ours. Other programs of the same Windows user can see them in the command line of cloudflared.
- The access code is never printed, only the path of its file.

**How the login works.** A plain HTML form sends the code; the server compares digests in constant time and answers with
a random session cookie that scripts cannot read. The page and the API have the same origin, so Safari sends the cookie by itself.
HTTP Basic was not used: the browser keeps the password, there is no session end, and Safari can ask again
inside an installed page. There are no user names: everybody shares one code, so change it after each group of testers.
Sessions are in memory: stopping the server ends them all.

**Known limits.** Ten wrong codes from a stranger stop new logins for up to 5 minutes (open sessions go on): a tunnel with its
own list of people (`-AskMails` below) prevents this. A session ends after 8 hours: reload the page. The page icon file (`manifest.json`) is
also behind the login, and browsers ask for it without the cookie. Cloudflare cuts a request after about 2 minutes, so do not run
another job on the GPU.

## How it works

```
photo -> decode + EXIF -> photo check -> grid corners -> flatten -> network -> which way up? -> signal check
      -> rhythm rules (lead II) -> disease patterns -> final urgency
```

| File | Role |
|---|---|
| `app.py`, `schemas.py` | HTTP, limits, typed answers. `openapi.json` is generated by `python -m ecg_server.export_openapi`; a test checks it |
| `pipeline.py` | The steps. A step that fails is recorded, never hidden |
| `safety.py` | The safety rules of the contract, one pure function |
| `pattern_urgency.py` | Pattern-to-urgency table: **draft, pending cardiologist review** |
| `parts.py` | The one place that picks the real quality check and classifier, or the stand-ins |
| `orientation.py` | Upside-down pages, without the QR code |
| `digitiser.py`, `worker.py`, `frames.py` | The network, in its own process |
| `replay.py` | Test mode: saved outputs instead of the network |
| `access.py` | Test-access mode: host, login, limits, headers |

**Two processes.** The network needs torch and nnU-Net, which already have their own environment. The server starts
`worker.py` with that Python and talks to it over a pipe; its own environment stays small. The network is loaded once,
answers one page at a time (so one GPU job at a time), and is restarted if it dies or hangs.

**Which way up.** The network names the leads correctly on an upside-down page too. On paper, leads are printed column by
column (I, II, III, aVR ... V6), so their positions tell which way the page is turned. Only a page that is not
clearly upright is turned and read a second time.

**Unusable leads.** A lead that the signal check marks `usable_<lead>: 0` counts as not read, even when its verdict is
`good`: it is left out of the rules, the classifier, the lead count and `signals`, and `leads_missing` is reported (so the
overall verdict is `retake`). Without a usable lead II there is no rhythm result, and the answer is grey.

**Final urgency.** No usable signal gives grey, always. Otherwise the highest of rhythm and patterns wins. Green must be
earned: a photo or signal check that is not `good`, a missing lead or a failed step turns green into grey, but never
hides a yellow or a red.

A step that crashes is named in `failed_steps`, so that the app can tell a server problem from a bad photo.

## Plugging in the parts still being built

- **Quality check:** as soon as `from quality import check_photo, check_signal` works, it replaces the stub. The stub
  sees only size, darkness, blank images, missing leads and impossible signals: **not blur, glare or folds**.
- **Disease patterns:** `classifier.py` uses `ml/classify` when it is in the checkout and its weights are in
  `data/classifier_v2/` (or `ECG_CLASSIFIER_DIR`; the first model is in `data/classifier/`). Otherwise the answer says `"patterns_status": "unavailable"`. With fewer
  than 12 usable leads only AFIB is returned, with `"not_enough_leads"`. The model's NORM output is never returned.

Only the 3x4 layout is accepted: on another one the time scale would be wrong, so green becomes grey with the reason
`unsupported_layout`.

`GET /v1/health` shows which one is in use.

## Tests

```bash
uv run --project backend --extra dev pytest backend/tests                                   # network faked
uv run --project backend python backend/tools/check_photos.py data results.csv [--turn]     # real photos, server running
```

`tests/test_real_model.py` uses the real network and is skipped when the weights are missing.
