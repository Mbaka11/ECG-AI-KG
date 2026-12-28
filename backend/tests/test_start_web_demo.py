"""scripts/start-web-demo.ps1 with a fake cloudflared and a fake `uv`: no tunnel, no network, no model. Windows only."""

import ctypes
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest
from ecg_server.access import BUILD_MARK

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/start-web-demo.ps1"
HOST = "calm-fake-river.trycloudflare.com"
MAILS = ["first.person@example.com", "second@example.org"]
CODE = "k7mq2vxt9bhw4rzp"

windows = pytest.mark.skipif(sys.platform != "win32", reason="Windows PowerShell")

# Both fakes write their own PID and arguments to a file, then live until they are killed.
CLOUDFLARED = r'''
import os, sys, time
mode, a = os.environ.get("FAKE_TUNNEL", ""), sys.argv[1:]
if "--help" in a:
    print("   --url value" if mode == "old" else "   --url value\n   --allowed-mail value [ --allowed-mail value ]")
    sys.exit()
open("tunnel.txt", "w").write(f"{os.getpid()} {' '.join(a)} {[k for k in os.environ if k.startswith('TUNNEL_') or k == 'ECG_ACCESS_CODE']}")
mails = [a[i + 1] for i, x in enumerate(a) if x == "--allowed-mail"]
def say(*lines, level="INF"):
    for s in lines:
        print(f"2026-12-26T10:00:00Z {level} {s}", file=sys.stderr, flush=True)
say("Requesting new quick Tunnel on trycloudflare.com...")
if mode == "refused":
    say(f'Post "https://api.trycloudflare.com/tunnel": refused for {mails[0]}', level="ERR")
    sys.exit(1)
protected = bool(mails) and mode != "open"
say("|  Your %squick Tunnel has been created! Visit it at (it may take some time to be reachable):  |" % ("protected " * protected),
    "|  https://calm-fake-river.trycloudflare.com      |")
if protected:
    n = len(mails) + (mode == "count")
    say("|  Authentication: One-Time PIN (using Cloudflare Access)   |",
        f"|  Allowed recipients: {n} address{'es' * (n != 1)}   |",
        f"|  Local origin: {'configured ingress' if mode == 'config' else a[a.index('--url') + 1]}   |")
if mode == "config":
    sys.exit(1)
if mode == "dies":
    while not os.path.exists("server.txt"): time.sleep(.1)
    time.sleep(4)
    sys.exit(1)
time.sleep(120)
'''
UV = r'''
import http.server, os, pathlib, sys, time
mode, a = os.environ.get("FAKE_SERVER", ""), sys.argv[1:]
if "ecg_server.access" in a:
    pathlib.Path("secrets").mkdir()
    pathlib.Path("secrets/access-code.txt").write_text("k7mq2vxt9bhw4rzp")
    sys.exit()
open("server.txt", "w").write(f"{os.getpid()} {' '.join(a)} code={os.environ.get('ECG_ACCESS_CODE')} wait={os.environ.get('ECG_START_TIMEOUT')}")
def say(s): print("ecg_server INFO " + s, file=sys.stderr, flush=True)
if mode == "crash":
    say("the access code is too weak"); sys.exit(2)
if mode == "no-model":
    say("network not available: weights missing"); time.sleep(120)
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        say("asked for " + self.headers["Host"])
        self.send_response(200 if mode == "no-login" else 401); self.send_header("Content-Length", "0"); self.end_headers()
    def log_message(self, *a): pass
s = http.server.HTTPServer(("127.0.0.1", int(os.environ["ECG_SERVER_PORT"])), H)
if mode == "slow":
    time.sleep(120)
say("network ready on fake")
s.serve_forever()
'''


def test_script_is_ascii_and_knows_the_build_mark():
    text = SCRIPT.read_bytes()
    text.decode("ascii")  # Windows PowerShell reads a file without BOM in the code page of the computer
    assert b"'" + BUILD_MARK + b"'" in text


@pytest.fixture
def demo(tmp_path, monkeypatch):
    """A small copy of the repository; paths with a space, as on many computers."""
    repo = tmp_path / "my repo"
    web, tools = repo / "mobile/build/web", repo / "tools"
    for d in (repo / "scripts", repo / "backend", repo / "mobile/lib", web, tools):
        d.mkdir(parents=True)
    shutil.copy(SCRIPT, repo / "scripts")
    (web / "index.html").write_text("x")
    (web / "main.dart.js").write_bytes(b"x='" + BUILD_MARK + b"'")
    # The .cmd starts Python as a child: killing only the first process would leave the real one alive.
    for name, source in (("cloudflared", CLOUDFLARED), ("uv", UV)):
        (tools / f"{name}.py").write_text(source)
        (tools / f"{name}.cmd").write_text(f'@"{sys.executable}" "%~dp0{name}.py" %*\n')
    monkeypatch.setenv("PATH", f"{tools};{os.environ['SystemRoot']}\\System32")
    monkeypatch.setenv("TUNNEL_LOGFILE", "x.log")
    monkeypatch.setenv("ECG_ACCESS_CODE", CODE)
    started = []

    class Demo:
        path, port = repo, free_port()

        def start(self, mails=",".join(MAILS), ask=True, **fake):
            for k, v in fake.items():
                monkeypatch.setenv(f"FAKE_{k.upper()}", v)
            # "Ignore Ctrl+C" is inherited, and a test run in the background has it.
            ctypes.windll.kernel32.SetConsoleCtrlHandler(None, False)
            hidden = subprocess.STARTUPINFO(dwFlags=subprocess.STARTF_USESHOWWINDOW, wShowWindow=0)
            self.typed = mails
            p = subprocess.Popen(
                [f"{os.environ['SystemRoot']}\\System32\\WindowsPowerShell\\v1.0\\powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
                 "-File", str(repo / "scripts/start-web-demo.ps1"), "-Port", str(self.port), "-TimeoutSeconds", "15",
                 *["-AskMails"] * ask],
                stdin=subprocess.PIPE, stdout=(repo / "out.txt").open("wb"), stderr=subprocess.STDOUT, cwd=tmp_path,
                creationflags=subprocess.CREATE_NEW_CONSOLE, startupinfo=hidden)
            started.append(p)
            p.stdin.write((mails + "\n").encode())
            p.stdin.close()
            return p

        def run(self, *a, **k):
            p = self.start(*a, **k)
            assert p.wait(60) == 1
            return self.out()

        def out(self):
            # Windows PowerShell repeats what comes from a pipe, like a console shows what is typed.
            return (repo / "out.txt").read_text(errors="replace").replace(self.typed + "\n", "", 1)

        def pid(self, name):
            f = repo / f"{name}.txt"
            return int(f.read_text().split()[0]) if f.exists() else None

        def all_closed(self):
            """Nothing runs any more, and no address or code was shown or written."""
            for name in ("tunnel", "server"):
                assert not self.pid(name) or gone(self.pid(name)), name
            out = self.out()
            assert CODE not in out and not any(m in out for m in MAILS)
            for f in repo.rglob("*"):
                if f.is_file() and f.name not in ("tunnel.txt", "out.txt"):
                    assert not any(m.encode() in f.read_bytes() for m in MAILS), f
            return True

    yield Demo()
    for p in started:
        p.kill()


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def gone(pid, seconds=5):
    end = time.time() + seconds
    while time.time() < end:
        if str(pid) not in subprocess.run(["tasklist", "/fi", f"PID eq {pid}", "/nh"], capture_output=True, text=True).stdout:
            return True
        time.sleep(0.2)
    return False


def until(condition, seconds=40):
    end = time.time() + seconds
    while time.time() < end:
        if condition():
            return
        time.sleep(0.2)
    raise AssertionError("timeout")


def ctrl_c(pid):
    """Like the key in that console window. From another process, because a process has only one console."""
    code = ("import ctypes,sys,time;k=ctypes.windll.kernel32;k.FreeConsole();assert k.AttachConsole(int(sys.argv[1]));"
            "k.SetConsoleCtrlHandler(None,True);assert k.GenerateConsoleCtrlEvent(0,0);time.sleep(.5)")
    subprocess.run([sys.executable, "-c", code, str(pid)], check=True)


@windows
@pytest.mark.parametrize("end", ["ctrl_c", "window_closed"])
def test_session_and_its_end(demo, end):
    p = demo.start()
    until(lambda: "Ctrl+C closes" in demo.out() or p.poll() is not None)
    out = demo.out()
    assert f"https://{HOST}/" in out and "PRINTED TEST PAGES ONLY" in out and str(demo.path / "secrets/access-code.txt") in out
    tunnel, server = (demo.path / "tunnel.txt").read_text(), (demo.path / "server.txt").read_text()
    assert f"--url http://127.0.0.1:{demo.port} --allowed-mail {MAILS[0]} --allowed-mail {MAILS[1]}" in tunnel
    assert tunnel.endswith(" []"), "no TUNNEL_* setting and no access code reaches cloudflared"
    assert f"ecg-server --public-host {HOST} code=None wait=15" in server
    assert f"asked for {HOST}" in out, "the login was checked under the public name"
    if end == "ctrl_c":
        ctrl_c(p.pid)
        p.wait(20)
        assert re.search(r"Closed: tunnel\s+Closed: server", demo.out())
    else:
        p.kill()
    assert demo.all_closed()


@windows
@pytest.mark.parametrize("tunnel_kind", ["open", "old"])
def test_without_mails_the_access_code_is_the_only_lock(demo, monkeypatch, tunnel_kind):
    monkeypatch.setenv("USERPROFILE", str(demo.path))
    p = demo.start("", ask=False, tunnel=tunnel_kind)
    until(lambda: "Ctrl+C closes" in demo.out() or p.poll() is not None)
    out = demo.out()
    assert f"https://{HOST}/" in out and "everybody who has the link AND the access code" in out
    assert "--allowed-mail" not in (demo.path / "tunnel.txt").read_text()
    assert f"asked for {HOST}" in out, "the login was checked under the public name"
    ctrl_c(p.pid)
    p.wait(20)
    assert re.search(r"Closed: tunnel\s+Closed: server", demo.out()) and demo.all_closed()


@windows
def test_without_mails_a_server_without_login_closes_the_tunnel(demo, monkeypatch):
    monkeypatch.setenv("USERPROFILE", str(demo.path))
    out = demo.run("", ask=False, tunnel="open", server="no-login")
    assert "answered 200" in out and "Link:" not in out and demo.all_closed()


@windows
def test_without_mails_a_cloudflared_configuration_is_refused(demo, monkeypatch):
    monkeypatch.setenv("USERPROFILE", str(demo.path))
    (demo.path / ".cloudflared").mkdir()
    (demo.path / ".cloudflared/config.yml").write_text("ingress: []")
    assert "config.yml" in demo.run("", ask=False, tunnel="open") and demo.pid("tunnel") is None


@windows
@pytest.mark.parametrize("mode, message", [
    ("open", "WITHOUT the e-mail check"), ("count", "did not confirm"), ("config", "did not confirm"), ("refused", "did not start")])
def test_a_tunnel_that_is_not_surely_limited_is_closed(demo, mode, message):
    out = demo.run(tunnel=mode)
    assert message in out and "Closed: tunnel" in out and "Link:" not in out
    assert demo.pid("server") is None, "the server is not even started"
    assert demo.all_closed()


@windows
@pytest.mark.parametrize("mode, message", [
    ("crash", "The server stopped"), ("no-model", "could not load its network"), ("no-login", "answered 200"), ("slow", "not ready after 15 s")])
def test_a_server_that_fails_closes_the_tunnel(demo, mode, message):
    out = demo.run(server=mode)
    assert message in out and "Link:" not in out
    assert re.search(r"Closed: tunnel\s+Closed: server", out)
    assert demo.all_closed()


@windows
def test_a_tunnel_lost_during_the_session(demo):
    out = demo.run(tunnel="dies")
    assert "Link:" in out and "The tunnel stopped" in out and demo.all_closed()


@windows
@pytest.mark.parametrize("mails, message", [
    ("", "No address given"), (" , ;", "No address given"), ("*@example.com", "not a plain"), ("a@b.com,nobody", "not a plain"),
    ('a@b.com" --url x', "not a plain"), ("--help@example.com", "not a plain")])
def test_no_tunnel_without_plain_addresses(demo, mails, message):
    assert message in demo.run(mails)
    assert demo.pid("tunnel") is None and demo.pid("server") is None


@windows
def test_nothing_starts_when_something_is_missing(demo, monkeypatch):
    assert "--allowed-mail" in demo.run(tunnel="old") and demo.pid("tunnel") is None
    monkeypatch.setenv("FAKE_TUNNEL", "")
    with socket.socket() as s:
        s.bind(("127.0.0.1", demo.port))
        s.listen()
        assert f"(PID {os.getpid()})" in demo.run()
        assert s.getsockname()[1] == demo.port
    js = demo.path / "mobile/build/web/main.dart.js"
    js.write_text("another build")
    assert "--dart-define=ECG_TEST_ACCESS=same-origin" in demo.run()
    js.unlink()
    assert "no web build" in demo.run()
    monkeypatch.setenv("ProgramFiles", str(demo.path))
    monkeypatch.setenv("ProgramFiles(x86)", str(demo.path))
    (demo.path / "tools/cloudflared.cmd").unlink()
    assert "cloudflared was not found" in demo.run()
    assert demo.pid("tunnel") is None and demo.pid("server") is None
