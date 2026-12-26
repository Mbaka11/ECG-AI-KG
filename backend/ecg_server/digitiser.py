"""Client side of the network process (worker.py): start it, talk to it, restart it when it dies."""

from __future__ import annotations

import logging
import os
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import frames, settings

log = logging.getLogger("ecg_server")
VERSION = "ECG-Digitiser e6f62aa M3 (nnU-Net)"


class NotReady(Exception):
    """The network is still loading, or could not be loaded."""


class NetworkError(Exception):
    """The network failed on this page."""


@dataclass(frozen=True)
class Reading:
    signals: dict[str, np.ndarray]  # mV at 500 Hz; NaN where the trace was not seen
    mask: np.ndarray                # class per pixel (0 = background, 1-12 = lead), reduced


class NetworkProcess:
    version, source = VERSION, "real"

    def __init__(self, python: Path = settings.WORKER_PYTHON, extra_path: tuple[str, ...] = (),
                 weights: Path | None = settings.WEIGHTS, replay: Path | None = None):
        self._python, self._weights, self._args = Path(python), weights, []
        self._env = {**os.environ, "PYTHONPATH": os.pathsep.join([*extra_path, str(settings.ML_DIR), str(settings.REPO / "backend"),
                                                                      os.environ.get("PYTHONPATH", "")]),
                     "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1",
                     "ECG_DIGITISER_DIR": str(settings.DIGITISER_DIR),
                     "ECG_CLASSIFIER_DIR": str(settings.CLASSIFIER_DIR)}
        if replay is not None:  # test mode, see replay.py: no digitiser weights and no GPU, whatever happens
            self._weights, self._args = None, ["--replay", str(Path(replay).resolve())]
            self._env["CUDA_VISIBLE_DEVICES"] = "-1"  # an empty value is ignored on Windows
            self.source, self.version = "replay", f"REPLAY of saved outputs, {VERSION}"
        self._proc: subprocess.Popen | None = None
        self._lock = threading.Lock()  # one job at a time on the GPU
        self._stopping = False
        self.state, self.detail, self.device, self.gpu_mb = "loading", "", "", 0.0
        self.has_classifier, self.classifier_detail = False, ""

    def start(self) -> None:
        """Load in the background; `state` becomes "ready" or "failed"."""
        self.state, self.detail = "loading", ""
        threading.Thread(target=self._load, daemon=True, name="network-load").start()

    def _load(self) -> None:
        with self._lock:
            if self._stopping:
                return
            for path, what in ((self._python, "Python of the digitiser environment"), (self._weights, "digitiser weights")):
                if path is not None and not path.exists():
                    self._fail(f"{what} not found. Set ECG_DATA_DIR to the data/ folder of the main checkout.")
                    return
            try:
                self._proc = subprocess.Popen([str(self._python), "-m", "ecg_server.worker", *self._args],
                                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=self._env)
                hello = self._timed(lambda p: frames.read(p.stdout)[0], settings.START_TIMEOUT_S)
            except Exception as e:  # noqa: BLE001
                self._kill()
                self._fail(f"the network process did not start ({type(e).__name__}); see the server output")
                return
            self.device, self.has_classifier = hello["device"], hello["classifier"]
            self.classifier_detail = hello["classifier_detail"]
            self.state = "ready"
            log.info("network ready on %s", self.device)

    def _fail(self, why: str) -> None:
        self.state, self.detail = "failed", why
        log.error("network not available: %s", why)

    def _timed(self, action, seconds: float):
        """Run a blocking exchange; past the limit the process is killed, which ends the exchange."""
        proc, late = self._proc, threading.Event()

        def expire() -> None:
            late.set()
            proc.kill()

        timer = threading.Timer(seconds, expire)
        timer.start()
        try:
            return action(proc)
        except Exception as e:
            raise (TimeoutError("time limit") if late.is_set() else e) from None
        finally:
            timer.cancel()

    def _call(self, header: dict, arrays: dict[str, np.ndarray]) -> tuple[dict, dict[str, np.ndarray]]:
        with self._lock:
            if self.state != "ready":
                raise NotReady(self.detail or "the network is loading")

            def exchange(p):
                frames.write(p.stdin, header, arrays)
                return frames.read(p.stdout)

            try:
                head, out = self._timed(exchange, settings.CALL_TIMEOUT_S)
            except Exception as e:  # noqa: BLE001  dead or stuck process: restart it, this request fails
                self._kill()
                log.error("network process lost (%s), restarting", type(e).__name__)
                if not self._stopping:
                    self.start()
                raise NetworkError(type(e).__name__) from None
        if not head["ok"]:
            raise NetworkError(head["error"])
        self.gpu_mb = head.get("gpu_mb", self.gpu_mb)
        return head, out

    def read_page(self, bgr: np.ndarray) -> Reading:
        _, out = self._call({"op": "digitise"}, {"rgb": np.ascontiguousarray(bgr[:, :, ::-1])})
        return Reading({k[5:]: v for k, v in out.items() if k.startswith("lead_")}, out["mask"])

    def patterns(self, signals: dict[str, np.ndarray]) -> dict:
        return self._call({"op": "patterns"}, signals)[0]["result"]

    def stop(self) -> None:
        self._stopping = True
        self._kill()
        self.state, self.detail = "failed", "stopped"

    def _kill(self) -> None:
        if self._proc is not None:
            self._proc.kill()
            self._proc.wait(10)
            self._proc = None
