# Contract: photo analysis v1

Shared by the quality check (`ml/quality/`), the server (`backend/`) and later the app (`mobile/`).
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
  "model_versions": {"digitiser": "", "rules": "", "classifier": ""},
  "disclaimer": "Decision support only, not a diagnosis.",
  "timings_ms": {"total": 0}
}
```

- `GET /v1/health` reports which parts are loaded.
- Errors: `400` unreadable image, `413` too large, `503` model not ready; body `{"error": {"code", "message"}}`.
- A photo that cannot be interpreted is a **successful** answer (`200`) with `urgency: "grey"`.

## 3. Safety rules (tested on the server)

1. A quality verdict other than `good`, a failed step or an exception never gives `green`.
2. `urgency` is the highest of the rhythm rules and the pattern network (ADR 0005). A pattern above
   its threshold can never leave the result `green`. The pattern-to-urgency table is a draft pending
   cardiologist review and lives in one file.
3. When patterns are unavailable, the answer says so (`patterns_status`), so that the app cannot
   suggest that ischaemia was excluded.
4. The word "normal" never appears as a result.

## 4. Privacy

Local proof of concept: listens on `127.0.0.1` only. Photos are processed in memory or in a temporary
folder deleted after the request, never logged. No patient fields in the API.
