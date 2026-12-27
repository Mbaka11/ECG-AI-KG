"""TEST-ACCESS MODE (section 5 of docs/contracts/analysis-v1.md): the gate in front of the server when a tunnel
forwards a phone to it. Off by default, started only by `ecg-server --public-host NAME`. Printed test pages only.

The login is one access code typed in a plain HTML form; the answer is a session cookie. The page, its files and
the API have one origin, so the browser sends the cookie by itself and the app needs no login code.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import mimetypes
import os
import re
import secrets
import sys
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import parse_qs

from starlette.datastructures import Headers, MutableHeaders
from starlette.requests import cookie_parser
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse
from starlette.staticfiles import StaticFiles

from . import settings

log = logging.getLogger("ecg_server")

CODE_VARIABLE = "ECG_ACCESS_CODE"
CODE_FILE = settings.REPO / "secrets/access-code.txt"  # secrets/ is git-ignored
WEB_DIR = settings.REPO / "mobile/build/web"
# The title of the app in a build for this mode (mobile/lib/server/test_access.dart); no other build has this text.
BUILD_MARK = b"ECG-AI KG - test pages only"

MAX_REQUESTS = 2  # one analysed, one waiting: a tunnel may cut a request after about two minutes
MAX_LOGIN_BODY = 4096
MAX_SESSIONS = 20
SESSION_S = 8 * 3600
ANALYSES = (5, 60)  # per session: number, seconds
REQUESTS = (300, 60)  # per session; opening the app takes a few dozen
WRONG_CODES = (10, 300)  # everybody together: behind a tunnel, all visitors have the address 127.0.0.1

LOCAL = ("127.0.0.1", "localhost")
_NAME = re.compile(r"(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]([a-z0-9-]{0,61}[a-z0-9])?")
_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"  # easy to type on a phone, nothing that looks alike


class AccessError(Exception):
    """The mode cannot start. The message never holds the code."""


def check_host(name: str) -> str:
    """One exact public DNS name, without scheme, port, path or wildcard."""
    if not _NAME.fullmatch(name) or name.endswith((".localhost", ".local")):
        raise AccessError("the public host must be one exact lower-case DNS name, such as pc.example.ts.net")
    return name


def check_code(code: str) -> str:
    """Refuse a missing or weak code."""
    runs = "0123456789 abcdefghijklmnopqrstuvwxyz qwertyuiop asdfghjkl zxcvbnm"
    low = code.lower()
    if not code:
        raise AccessError("no access code. Make one with: python -m ecg_server.access")
    if (len(code) < 16 or len(set(low)) < 10 or not re.fullmatch(r"[!-~]+", code)
            or not re.search(r"[a-zA-Z]", code) or not re.search(r"\d", code)
            or any(low[i:i + 4] in s for s in (runs, runs[::-1]) for i in range(len(low) - 3))
            or any(w in low for w in ("password", "parol", "ecg-ai", "ecgai"))):
        raise AccessError("the access code is too weak: at least 16 characters with letters and digits, 10 of them "
                          "different, no space, no sequence. Make one with: python -m ecg_server.access")
    return code


def new_code() -> str:
    while True:
        code = "".join(secrets.choice(_ALPHABET) for _ in range(20))  # 99 bits
        try:
            return check_code(code)
        except AccessError:
            continue


def load_code(file: Path | None = None) -> str:
    """From the environment (then removed, so that no child process gets it), or from a file."""
    code = os.environ.pop(CODE_VARIABLE, "").strip()
    if not code or file:
        path = file or CODE_FILE
        try:
            code = path.read_text(encoding="utf-8-sig").strip()
        except FileNotFoundError:
            code = ""
        except (OSError, UnicodeError) as e:
            raise AccessError(f"the access code file cannot be read ({type(e).__name__})") from None
    return check_code(code)


def check_web(folder: Path) -> Path:
    """The Flutter web build, made for this mode: another build has no notice and calls the wrong address."""
    script = folder / "main.dart.js"
    if not (folder / "index.html").is_file() or not script.is_file():
        raise AccessError(f"no web build in {folder}. See backend/README.md, Test-access mode")
    if BUILD_MARK not in script.read_bytes():
        raise AccessError("this web build was not made for the test-access mode: add --dart-define=ECG_TEST_ACCESS=same-origin")
    return folder


@dataclass(frozen=True)
class Access:
    """Checked settings of the mode."""
    host: str
    code: str = field(repr=False)
    web: Path

    @classmethod
    def load(cls, host: str, web: Path | None = None, code_file: Path | None = None) -> Access:
        return cls(check_host(host), load_code(code_file), check_web(web or WEB_DIR))


# Python reads these from the Windows registry, where another program may have made `.js` a plain text: with
# `nosniff` the browser then refuses to run the app.
_TYPES = {".html": "text/html", ".js": "text/javascript", ".json": "application/json", ".wasm": "application/wasm",
          ".css": "text/css", ".png": "image/png", ".ttf": "font/ttf", ".otf": "font/otf", ".woff2": "font/woff2"}


def web_files(folder: Path) -> StaticFiles:
    for ending, kind in _TYPES.items():
        mimetypes.add_type(kind, ending)
    return StaticFiles(directory=folder, html=True)


class Window:
    """At most `limit` events in `seconds`."""

    def __init__(self, limit: int, seconds: float):
        self.limit, self.seconds, self._times = limit, seconds, deque()

    def wait(self, now: float) -> int:
        """Seconds until one more is allowed, 0 when it is allowed now."""
        while self._times and now - self._times[0] >= self.seconds:
            self._times.popleft()
        return 0 if len(self._times) < self.limit else int(self.seconds - (now - self._times[0])) + 1

    def add(self, now: float) -> None:
        self._times.append(now)


class Session:
    def __init__(self, now: float):
        self.end = now + SESSION_S
        self.requests, self.analyses = Window(*REQUESTS), Window(*ANALYSES)


_COMMON = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    # Not `no-referrer`: browsers would then send `Origin: null` with the login form, and we check the origin.
    "Referrer-Policy": "same-origin",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Permissions-Policy": "geolocation=(), microphone=(), payment=(), usb=()",
    "X-Robots-Tag": "noindex, nofollow",
}
# Flutter: CanvasKit is WebAssembly, the engine writes style elements, a chosen photo is a blob.
APP_CSP = ("default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; "
           "img-src 'self' blob: data:; font-src 'self' data:; connect-src 'self' blob: data:; worker-src 'self' blob:; "
           "manifest-src 'self'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'")
LOGIN_CSP = "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"

_TEXT = {
    "": "",
    "wrong": "Неверный код. · Код туура эмес. · Wrong code.",
    "wait": "Слишком много попыток. Подождите 5 минут. · Аракеттер өтө көп. 5 мүнөт күтүңүз. · Too many attempts. Wait 5 minutes.",
}
# The `referrer` line repeats our header: a protected Cloudflare quick tunnel replaces the header with `no-referrer`, and
# the browser then sends the form with `Origin: null`, which we refuse. The line in the page wins over the header.
_PAGE = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="same-origin">
<title>ECG-AI KG - login</title>
<style>
body{font:17px/1.45 system-ui,sans-serif;max-width:26rem;margin:0 auto;padding:24px 20px;color:#1b1f24;background:#fff}
h1{font-size:24px}.box{background:#fff4d6;border:2px solid #7a4d00;border-radius:8px;padding:4px 14px;font-weight:600}
label{display:block;margin:20px 0 6px}
input,button{font:inherit;font-size:18px;width:100%;box-sizing:border-box;min-height:56px;padding:8px 12px;border-radius:8px}
input{border:2px solid #5f6368}button{margin-top:14px;border:0;background:#1b1f24;color:#fff;font-weight:600}
</style></head><body>
<h1>ECG-AI KG</h1>
<div class="box">
<p lang="ru">Только распечатанные тестовые страницы. Не ЭКГ реального пациента.</p>
<p lang="ky">Басып чыгарылган сыноо барактары гана. Чыныгы бейтаптын ЭКГсы эмес.</p>
<p lang="en">Printed test pages only. No real patient ECG.</p>
</div>
<p role="alert">@MESSAGE@</p>
<form method="post" action="/login">
<label for="code">Код доступа · Кирүү коду · Access code</label>
<input id="code" name="code" type="password" autocomplete="current-password" autocapitalize="none" autocorrect="off"
 spellcheck="false" maxlength="200" required autofocus>
<button>Войти · Кирүү · Log in</button>
</form></body></html>"""


def _login_page(status: int, message: str = "", wait: int = 0) -> HTMLResponse:
    r = HTMLResponse(_PAGE.replace("@MESSAGE@", _TEXT[message]), status, {"Content-Security-Policy": LOGIN_CSP})
    if wait:
        r.headers["Retry-After"] = str(wait)
    return r


def _error(status: int, code: str, message: str, wait: int = 0) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message}}, status, {"Retry-After": str(wait)} if wait else None)


async def _read(receive, limit: int, keep: bool) -> bytes | None:
    """The body, or None when it is too large or the client has gone. Without `keep` it is thrown away: reading it
    lets the browser see our answer instead of a broken connection."""
    size, parts = 0, []
    while True:
        msg = await receive()
        if msg["type"] == "http.disconnect":
            return None
        chunk = msg.get("body", b"")
        size += len(chunk)
        if size > limit:
            return None
        if keep:
            parts.append(chunk)
        if not msg.get("more_body"):
            return b"".join(parts)


class Gate:
    """The outermost layer: host, origin, login, rates, headers. Nothing behind it runs without a valid session."""

    def __init__(self, app, access: Access, clock: Callable[[], float] = time.monotonic):
        self.app, self.access, self.clock = app, access, clock
        self._digest = hashlib.sha256(access.code.encode()).digest()
        self._sessions: dict[str, Session] = {}
        self._wrong = Window(*WRONG_CODES)

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            return await self.app(scope, receive, send)
        if scope["type"] != "http":
            return await send({"type": "websocket.close", "code": 1008})
        headers = Headers(scope=scope)
        public = self._public(headers)
        started = False

        async def send_safe(msg):
            nonlocal started
            if msg["type"] == "http.response.start":
                started = True
                h = MutableHeaders(scope=msg)
                for k, v in _COMMON.items():
                    h[k] = v
                h.setdefault("Content-Security-Policy", APP_CSP)
                # Files of the app may be kept but are checked each time, so a new build is seen at once.
                fixed = scope["method"] in ("GET", "HEAD") and "etag" in h and not scope["path"].startswith("/v1/")
                h["Cache-Control"] = "private, no-cache" if fixed else "no-store"
                if public:
                    h["Strict-Transport-Security"] = "max-age=2592000"
            await send(msg)

        try:
            answer = await self._check(scope, receive, headers, public)
            await (answer or self.app)(scope, receive, send_safe)
        except Exception as e:  # noqa: BLE001  the server's own log would print the whole error, with what it holds
            log.error("request failed (%s)", type(e).__name__)
            if not started:
                await _error(500, "http_error", "Internal error.")(scope, receive, send_safe)

    def _public(self, headers: Headers) -> bool | None:
        """True for the public name, False for this computer, None for any other host."""
        hosts = headers.getlist("host")
        if len(hosts) != 1:
            return None
        host = hosts[0].lower()
        if host in (self.access.host, f"{self.access.host}:443"):
            return True
        name, _, port = host.partition(":")
        return False if name in LOCAL and (not port or re.fullmatch(r"[0-9]{1,5}", port)) else None

    async def _check(self, scope, receive, headers: Headers, public: bool | None):
        """An answer that ends the request here, or None to let it through."""
        if public is None:
            return _error(400, "http_error", "Unknown host.")
        method, path, now = scope["method"], scope["path"], self.clock()
        if method not in ("GET", "HEAD"):
            own = f"https://{self.access.host}" if public else f"http://{headers['host'].lower()}"
            if (headers.get("origin", own).lower() != own
                    or headers.get("sec-fetch-site", "same-origin") not in ("same-origin", "none")):
                await _read(receive, settings.MAX_BODY_BYTES, keep=False)
                return _error(403, "forbidden_origin", "Sent by a page of another site.")
        if path == "/login" and method == "POST":
            return await self._login(receive, now, public)
        session = self._session(headers, public, now)
        if session is None:
            await _read(receive, settings.MAX_BODY_BYTES, keep=False)
            page = method == "GET" and not path.startswith("/v1/") and "text/html" in headers.get("accept", "")
            return _login_page(401) if page else _error(401, "login_required", "Log in again: reload the page.")
        for window in (session.requests, *([session.analyses] if path == "/v1/analyses" and method == "POST" else [])):
            if wait := window.wait(now):
                await _read(receive, settings.MAX_BODY_BYTES, keep=False)
                return _error(429, "rate_limited", "Too many requests in a short time.", wait)
            window.add(now)
        size = headers.get("content-length", "0")
        if not size.isdecimal() or int(size) > settings.MAX_BODY_BYTES:  # the rest is counted by BodyLimit
            await _read(receive, 2 * settings.MAX_BODY_BYTES, keep=False)
            return _error(413, "too_large", "The photo is larger than 20 MB.")
        return RedirectResponse("/", 303) if path == "/login" else None

    @staticmethod
    def _cookie(public: bool) -> str:
        # The __Host- prefix needs https. On this computer there is only http, and Safari would drop a Secure cookie.
        return "__Host-ecg_session" if public else "ecg_session"

    def _session(self, headers: Headers, public: bool, now: float) -> Session | None:
        self._sessions = {k: s for k, s in self._sessions.items() if s.end > now}
        return self._sessions.get(cookie_parser(headers.get("cookie", "")).get(self._cookie(public), ""))

    async def _login(self, receive, now: float, public: bool):
        body = await _read(receive, MAX_LOGIN_BODY, keep=True)
        if body is None:
            return _error(413, "too_large", "The login form is too large.")
        # After the body, with no pause until the code is counted: parallel forms cannot pass the limit together.
        if wait := self._wrong.wait(now):
            return _login_page(429, "wait", wait)
        code = parse_qs(body.decode("utf-8", "replace")).get("code", [""])[0].strip()
        # Digests have one length, so the time says nothing about the code.
        if not hmac.compare_digest(hashlib.sha256(code.encode("utf-8", "replace")).digest(), self._digest):
            self._wrong.add(now)
            log.warning("test access: wrong code")
            return _login_page(401, "wrong")
        while len(self._sessions) >= MAX_SESSIONS:
            self._sessions.pop(next(iter(self._sessions)))
        token = secrets.token_urlsafe(32)
        self._sessions[token] = Session(now)
        log.info("test access: login")
        r = RedirectResponse("/", 303)
        r.set_cookie(self._cookie(public), token, max_age=SESSION_S, path="/", secure=public, httponly=True, samesite="lax")
        return r


def main() -> None:
    """Write a new code to the git-ignored file. It is not printed."""
    if CODE_FILE.exists():
        sys.exit(f"{CODE_FILE} exists. Delete it first to change the code.")
    CODE_FILE.parent.mkdir(exist_ok=True)
    CODE_FILE.write_text(new_code() + "\n", encoding="utf-8")
    print(f"New access code written to {CODE_FILE}. Open the file to read it; do not commit or e-mail it with the link.")


if __name__ == "__main__":
    main()
