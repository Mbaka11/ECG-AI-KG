# Contract: photo analysis v1

Shared by the quality check (`ml/quality/`), the server (`backend/`) and the app (`mobile/`).
Status: proof of concept, draft. Change it by PR, not silently in code.

## 1. Quality check (Python)

```python
from quality import check_photo, check_signal

check_photo(bgr: np.ndarray) -> QualityResult             # before the network, target < 1 s on CPU
check_signal(signals: dict[str, np.ndarray], fs: int) -> QualityResult   # after the network

@dataclass(frozen=True)
class QualityResult:
    verdict: str            # "good" | "retake" | "reject"
    reasons: list[str]      # codes below, most important first; empty when good
    metrics: dict[str, float]
```

- `retake`: a better photo would probably fix it. `reject`: no ECG page can be used.
- The image is a BGR uint8 array with the EXIF rotation already applied.
- Reason codes: `no_page`, `cut_off`, `too_small`, `blurry`, `too_dark`, `glare`, `uneven_light`,
  `folded`, `upside_down`, `leads_missing`, `signal_implausible`, `unsupported_layout`.
  The app owns the translated wording; the API returns codes only.
- Lead names: `I II III aVR aVL aVF V1 V2 V3 V4 V5 V6`, values in mV.
- In the signals given to `check_signal`, **NaN means "no trace was read here"**. It is not zero and must not be
  filled in before the check.
- `check_signal` sets `metrics["usable_<lead>"]` to 1 or 0. **0 means that the lead counts as not read**, also when the
  verdict is `good`: the server leaves it out of the rules, the patterns and `signals`, and reports `leads_missing`.

## 2. HTTP API

`POST /v1/analyses` - multipart field `photo` (JPEG or PNG, at most 20 MB). Optional field `corners`:
JSON list of four `[x, y]` points in the upright photo, clockwise from the top-left of the grid,
when the user has adjusted the crop.

```json
{
  "id": "uuid", "api_version": "1", "status": "done",
  "urgency": "red | yellow | green | grey",
  "quality": {"verdict": "good", "reasons": [], "metrics": {}},
  "rhythm": {"heart_rate_bpm": 41.0, "findings": [{"rule": "bradycardia", "urgency": "green"}]},
  "patterns": [{"code": "MI", "probability": 0.81, "above_threshold": true}],
  "patterns_status": "ok | unavailable | not_enough_leads",
  "signals": {"fs": 500, "leads": {"II": [0.01, 0.02]}},
  "crop": {"corners": [[0, 0], [1, 0], [1, 1], [0, 1]], "method": "auto | manual"},
  "failed_steps": [],
  "model_versions": {"digitiser": "", "rules": "", "classifier": ""},
  "disclaimer": "Decision support only, not a diagnosis.",
  "timings_ms": {"total": 0}
}
```

**Null** is allowed in two places only:

| Field | `null` means |
|---|---|
| `rhythm.heart_rate_bpm` | no trustworthy rate (lead II not read, or refused by the rules) |
| `crop` | no page was found, or the photo was rejected before the search |

- `crop.corners` are pixels of the **upright** photo (EXIF rotation applied), clockwise from the top-left of the grid *as
  it is read*. On a photo of a turned page the first corner is therefore not the top-left one of the photo. A
  corner may lie up to 10 % outside the photo; it can be sent back as it is.
- `signals.leads` holds only the leads that were read. Gaps inside a lead are bridged with a straight line.
- `failed_steps` names the steps that **crashed**, among `photo_quality`, `page`, `digitise`, `signal_quality`, `rhythm`,
  `patterns`. Not empty means that the server failed and the photo may be fine: the app offers to try again, not
  to retake the photo. `reasons` may then hold a consequence of the crash, such as `leads_missing`.
- `probability` is a model score for developers. It is not a chance of disease and the app never shows it.
- `GET /v1/health` reports which parts are loaded, and from where (`source`: `real`, `replay`, `stub`, ...). `replay` is
  a test mode that returns saved network outputs; `model_versions.digitiser` then starts with `REPLAY`.
- A photo that cannot be interpreted is a **successful** answer (`200`) with `urgency: "grey"`.

Errors have the body `{"error": {"code", "message"}}`. `message` is for developers, in English.

| Status | `code` | Meaning |
|---|---|---|
| 400 | `unreadable_image` | not a readable JPEG or PNG |
| 400 | `bad_corners` | not four points around the grid inside the photo, or crossed |
| 400 | `bad_request` | no file field `photo` |
| 413 | `too_large` | more than 20 MB |
| 413 | `too_many_pixels` | more than 60 million pixels |
| 503 | `model_not_ready` | the network is loading, restarting or could not be loaded; see `/v1/health` |
| 503 | `busy` | too many analyses are waiting; try again in a few seconds |
| other | `http_error` | unknown address, wrong method |

In **test-access mode** only (section 5), three more, possible on every address:

| Status | `code` | Meaning |
|---|---|---|
| 401 | `login_required` | no valid login, or it has ended. A request for a page gets the login page instead of JSON |
| 403 | `forbidden_origin` | a `POST` sent by a page of another site |
| 429 | `rate_limited` | too many requests in a short time; `Retry-After` gives the seconds to wait |

In that mode the tunnel can also answer by itself (401, 403, a redirect, an HTML page). The app treats HTML from
`/v1/...` as an ended login.

## 3. Safety rules (tested on the server)

1. A quality verdict other than `good`, a failed step or an exception never gives `green`.
2. `urgency` is the highest of the rhythm rules and the pattern network (ADR 0005). A pattern above
   its threshold can never leave the result `green`. A `retake`, a missing lead or a failed step **only blocks green**: a
   yellow or red finding stays, and the app shows both. A `reject` is always grey. The pattern-to-urgency table is a draft pending
   cardiologist review and lives in one file.
3. When patterns are unavailable, the answer says so (`patterns_status`), so that the app cannot
   suggest that ischaemia was excluded.
4. The word "normal" never appears as a result.

## 4. Privacy

The server listens on `127.0.0.1` only. By default it is not reachable from the network. Photos are processed in memory
or in a temporary folder deleted after the request, never stored or logged. No patient fields in the API.

## 5. Test-access mode

Off by default, started by hand with a command-line option, for tests with a phone
([ADR 0010](../adr/0010-phone-distribution.md)). **Printed test pages only, no patient ECG.** Sections 1 to 4 stay
as they are, and the safety rules are the same. In addition:

1. **Address.** The server still listens on `127.0.0.1` only. An HTTPS tunnel on the same computer, opened by the
   maintainer, forwards the requests. The server accepts one exact public host name, given at the start, and
   `127.0.0.1` / `localhost`. Any other name gets 400. No wildcard, no CORS.
2. **One origin.** The server gives the web app at `/` and the API at `/v1/...`. It refuses to start with a web build that
   was not made for this mode, because that build does not show the notice "test pages only".
3. **Login.** Everything except the login itself needs it, also on `127.0.0.1`. `POST /login` with the form field `code`
   sets a session cookie (`HttpOnly`, `SameSite=Lax`; `Secure` with the `__Host-` prefix on the public name). A session ends
   after 8 hours or when the server stops. The code comes from the environment or a git-ignored file. The server
   does not start when it is missing or weak, and never prints it.
4. **Limits.** 20 MB per photo as before; 5 analyses and 300 requests per minute for each session; 2 analyses at a time
   (one is read, one waits); 10 wrong codes in 5 minutes for everybody together, then no login for a while.
5. **Hidden.** The developer page, `/dev/...` and the API description do not exist in this mode.
6. **Logs** hold no photo, file name, network address, e-mail address, code or cookie.
7. **App.** One more server address, fixed by the build: the page's own origin on the web, or one `https` origin. The user
   cannot type or restore another one. The build says "printed test pages only, no real patient ECG" before the camera.
