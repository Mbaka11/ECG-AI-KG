"""Test-access mode (contract section 5): host, login, origin, limits, headers, logs. Fake network, no tunnel."""

import logging
import mimetypes

import pytest
from ecg_server import access as A
from ecg_server import settings
from ecg_server.__main__ import main
from ecg_server.app import create_app
from fastapi.testclient import TestClient

from conftest import FakeNetwork, FixedQuality

HOST = "pc.example.ts.net"
ORIGIN = f"https://{HOST}"
CODE = "k7mq2vxt9bhw4rzp"
HTML = {"Accept": "text/html,application/xhtml+xml"}
PAGE = "<!doctype html><title>app</title><script src=main.dart.js></script>"


class Clock:
    now = 1000.0

    def __call__(self):
        return self.now


@pytest.fixture(autouse=True)
def no_code(monkeypatch, tmp_path):
    """Never the real code of this computer."""
    monkeypatch.delenv(A.CODE_VARIABLE, raising=False)
    monkeypatch.setattr(A, "CODE_FILE", tmp_path / "none/access-code.txt")


@pytest.fixture
def web(tmp_path):
    folder = tmp_path / "web"
    folder.mkdir()
    (folder / "index.html").write_text(PAGE)
    (folder / "main.dart.js").write_bytes(b"x='" + A.BUILD_MARK + b"'")
    (tmp_path / "private.txt").write_text("private")
    return folder


@pytest.fixture
def clock(monkeypatch):
    c = Clock()
    monkeypatch.setattr(A.time, "monotonic", c)
    monkeypatch.setattr(A.Gate.__init__, "__defaults__", (c,))
    return c


@pytest.fixture
def make(web, clock):
    def f(network=None, base=ORIGIN):
        app = create_app(network or FakeNetwork(), FixedQuality(), A.Access(HOST, CODE, web))
        return TestClient(app, base_url=base, follow_redirects=False)
    return f


def login(c, code=CODE, **kw):
    return c.post("/login", data={"code": code}, **kw)


def analyse(c, photo, **kw):
    return c.post("/v1/analyses", files={"photo": ("Ivan_Petrov.jpg", photo, "image/jpeg")}, **kw)


def code_of(r):
    return r.status_code, r.json()["error"]["code"]


@pytest.mark.parametrize("base", [ORIGIN, "http://127.0.0.1:8011", "http://localhost"])
def test_login_opens_the_app_and_the_api(make, photo, base):
    c = make(base=base)
    r = login(c, headers={"Origin": base, "Sec-Fetch-Site": "same-origin"})
    assert (r.status_code, r.headers["location"]) == (303, "/")
    cookie = r.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie and "Domain" not in cookie and CODE not in cookie
    assert ("Secure" in cookie and cookie.startswith("__Host-")) == (base == ORIGIN)
    assert c.get("/").text == PAGE and c.get("/main.dart.js").status_code == 200
    assert c.get("/v1/health").json()["status"] == "ready"
    r = analyse(c, photo, headers={"Origin": base})
    assert r.status_code == 200 and r.json()["urgency"] == "green"
    assert c.get("/login").headers["location"] == "/"


@pytest.mark.parametrize("host", ["example.com", "evil.ts.net", f"x.{HOST}", f"{HOST}.evil.com", f"{HOST}:8000", "10.0.2.2",
                                  "192.168.1.4", "127.0.0.1.evil.com", f"{HOST}@evil.com", "127.0.0.1:x", ""])
def test_any_other_host_is_refused_even_with_a_session(make, host):
    c = make()
    login(c)
    cookie = c.cookies["__Host-ecg_session"]
    for name in ("__Host-ecg_session", "ecg_session"):
        r = c.get("/v1/health", headers={"Host": host, "Cookie": f"{name}={cookie}"})
        assert code_of(r) == (400, "http_error")
    assert login(c, headers={"Host": host}).status_code == 400


def test_nothing_without_login(make, photo):
    net = FakeNetwork()
    c = make(net)
    for path in ("/v1/health", "/main.dart.js", "/index.html", "/openapi.json", "/dev/flatten", "/x"):
        assert code_of(c.get(path)) == (401, "login_required"), path
    assert code_of(analyse(c, photo)) == (401, "login_required") and net.calls == 0
    for path in ("/", "/x", "/login"):
        r = c.get(path, headers=HTML)
        assert r.status_code == 401 and 'action="/login"' in r.text and PAGE not in r.text
        for lang in ("распечатанные", "Басып чыгарылган", "Printed test pages only"):
            assert lang in r.text
    for forged in ("", "x", "null"):
        assert c.get("/v1/health", headers={"Cookie": f"__Host-ecg_session={forged}"}).status_code == 401
    # On the public name, only the cookie with the protected prefix counts.
    login(c)
    token = c.cookies["__Host-ecg_session"]
    c.cookies.clear()
    assert c.get("/v1/health", headers={"Cookie": f"ecg_session={token}"}).status_code == 401


def test_wrong_code_then_a_pause_for_logins_only(make, clock):
    inside, c = make(), None
    login(inside)
    c = TestClient(inside.app, base_url=ORIGIN, follow_redirects=False)
    for wrong in ["", "x", CODE[:-1], CODE.upper(), CODE + "a", "é" * 9, " ", "k" * 300, "%00", CODE * 2]:
        r = login(c, wrong)
        assert r.status_code == 401 and "set-cookie" not in r.headers and "Wrong code" in r.text
    r = login(c)  # the right code, after ten wrong ones
    assert r.status_code == 429 and int(r.headers["retry-after"]) > 0 and "set-cookie" not in r.headers
    assert inside.get("/v1/health").status_code == 200, "a session that is open goes on"
    clock.now += A.WRONG_CODES[1]
    assert login(c, f" {CODE} ").status_code == 303


def test_a_session_ends(make, clock):
    c = make()
    login(c)
    token = c.cookies["__Host-ecg_session"]
    clock.now += A.SESSION_S + 1
    assert c.get("/v1/health", headers={"Cookie": f"__Host-ecg_session={token}"}).status_code == 401
    assert make().get("/v1/health", headers={"Cookie": f"__Host-ecg_session={token}"}).status_code == 401, "server restarted"


def test_another_site_cannot_send_a_photo_or_a_login(make, photo):
    net = FakeNetwork()
    c = make(net)
    login(c)
    for h in ({"Origin": "https://evil.com"}, {"Origin": "null"}, {"Origin": f"http://{HOST}"}, {"Origin": "http://127.0.0.1"},
              {"Sec-Fetch-Site": "cross-site"}, {"Sec-Fetch-Site": "same-site"}):
        assert code_of(analyse(c, photo, headers=h)) == (403, "forbidden_origin")
        assert code_of(login(c, headers=h)) == (403, "forbidden_origin")
    assert net.calls == 0
    assert not [k for k in c.get("/v1/health", headers={"Origin": "http://localhost:5"}).headers if k.startswith("access-control")]


def test_size_limits(make, photo):
    c = make()
    assert code_of(login(c, "x" * (A.MAX_LOGIN_BODY + 1))) == (413, "too_large")
    login(c)
    assert code_of(analyse(c, b"0" * (settings.MAX_BODY_BYTES + 1))) == (413, "too_large")


def test_rate_limits_are_per_session(make, photo, clock):
    a = make()
    b = TestClient(a.app, base_url=ORIGIN, follow_redirects=False)
    login(a), login(b)
    assert [analyse(a, photo).status_code for _ in range(A.ANALYSES[0])] == [200] * A.ANALYSES[0]
    r = analyse(a, photo)
    assert code_of(r) == (429, "rate_limited") and 0 < int(r.headers["retry-after"]) <= 61
    assert a.get("/v1/health").status_code == 200 and analyse(b, photo).status_code == 200
    clock.now += A.ANALYSES[1]
    assert analyse(a, photo).status_code == 200
    codes = [b.get("/v1/health").status_code for _ in range(A.REQUESTS[0] + 1)]
    assert codes[0] == 200 and codes[-1] == 429


def test_developer_parts_are_hidden(make, photo):
    c = make()
    login(c)
    for path in ("/openapi.json", "/docs", "/redoc", "/dev/flatten", "/dev.html"):
        assert c.get(path).status_code == 404, path
    assert c.post("/dev/flatten", files={"photo": photo}, data={"corners": "[]"}).status_code == 405
    assert "developer page" not in c.get("/").text
    for path in ("/../private.txt", "/%2e%2e/private.txt", "/..%5cprivate.txt", "//private.txt"):
        assert "private" not in c.get(path).text


def test_types_do_not_depend_on_the_windows_registry(make):
    mimetypes.add_type("text/plain", ".js")  # seen on the PC of the project: the browser then refuses the app
    c = make()
    login(c)
    assert c.get("/main.dart.js").headers["content-type"].startswith("text/javascript")


def test_headers(make):
    c = make()
    before = c.get("/", headers=HTML)
    login(c)
    for r in (before, c.get("/"), c.get("/v1/health"), c.get("/none")):
        assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
        assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
        assert r.headers["referrer-policy"] == "same-origin" and "strict-transport-security" in r.headers
        assert "server" not in r.headers
    assert before.headers["cache-control"] == c.get("/v1/health").headers["cache-control"] == "no-store"
    assert "script-src" not in before.headers["content-security-policy"] and "<script" not in before.text
    assert "strict-transport-security" not in make(base="http://127.0.0.1").get("/").headers


def test_login_page_keeps_its_origin_behind_a_protected_quick_tunnel(make):
    """cloudflared replaces our Referrer-Policy header with no-referrer: the page must say it too, before the form."""
    page = make().get("/", headers=HTML).text
    assert 0 < page.index('<meta name="referrer" content="same-origin">') < page.index("</head>") < page.index("<form")


def test_nothing_personal_in_the_log(make, photo, caplog):
    caplog.set_level(logging.DEBUG)
    c = make(FakeNetwork(ValueError("content of the photo")))
    login(c, "wrong-code-value")
    login(c)
    r = analyse(c, photo, headers={"X-Forwarded-For": "203.0.113.9", "Tailscale-User-Login": "ivan@example.com",
                                   "Cf-Access-Authenticated-User-Email": "ivan@example.com"})
    assert r.status_code == 200 and r.json()["urgency"] == "grey"
    text = "\n".join(r.getMessage() for r in caplog.records if not r.name.startswith("httpx"))
    assert "test access: login" in text and "test access: wrong code" in text
    for secret in ("Ivan", "content of the photo", "203.0.113.9", "ivan@", CODE, "wrong-code-value", c.cookies["__Host-ecg_session"]):
        assert secret not in text


def test_a_crash_is_logged_by_its_type_only(make, caplog):
    c = make()
    login(c)
    gate = c.app.middleware_stack
    while not isinstance(gate, A.Gate):
        gate = gate.app

    async def broken(*_):
        raise RuntimeError("content of the photo")
    gate.app = broken
    r = c.get("/v1/health")
    assert code_of(r) == (500, "http_error") and "content" not in r.text + caplog.text
    assert "request failed (RuntimeError)" in caplog.text


@pytest.mark.parametrize("name", ["", "*", "*.ts.net", "ts", "localhost", "127.0.0.1", "https://pc.ts.net", "pc.ts.net:443",
                                  "pc.ts.net/", "PC.ts.net", "a b.ts.net", ".ts.net", "pc.ts.net\n", "pc.local", "192.168.1.4"])
def test_host_name_must_be_one_exact_name(name):
    with pytest.raises(A.AccessError):
        A.check_host(name)


@pytest.mark.parametrize("code", ["", "short1", "aaaaaaaaaaaaaaa1", "abcdefghijklmnop1", "1234567890123456", "k7mq2vxt9bhw4rz",
                                  "Password-7mq2vxt9", "kqmwtvxtabhwerzp", "k7mq2vxt 9bhw4rzp", "k7mq2vxt9bhwжrzp", "qwerty7mq2vxt9b"])
def test_weak_codes(code):
    with pytest.raises(A.AccessError) as e:
        A.check_code(code)
    assert not code or code not in str(e.value)


def test_new_codes_are_strong_and_not_printed(capsys):
    assert len({A.check_code(A.new_code()) for _ in range(200)}) == 200
    A.main()
    code = A.CODE_FILE.read_text().strip()
    assert A.load_code() == code and code not in "".join(capsys.readouterr())
    with pytest.raises(SystemExit):
        A.main()
    assert A.CODE_FILE.read_text().strip() == code


@pytest.fixture
def started(monkeypatch):
    runs = []
    monkeypatch.setattr("ecg_server.__main__.uvicorn.run", lambda app, **kw: runs.append(kw))
    monkeypatch.setattr("ecg_server.__main__.create_app", lambda net, access=None: runs.append(access))
    return runs


def test_normal_start_is_unchanged(started, monkeypatch):
    monkeypatch.setenv(A.CODE_VARIABLE, CODE)
    monkeypatch.setenv("ECG_PUBLIC_HOST", HOST)
    main([])
    assert started == [None, {"host": "127.0.0.1", "port": settings.PORT, "server_header": False}]


def test_start_of_the_mode(started, web, monkeypatch, capsys, tmp_path):
    import os
    on = ["--public-host", HOST, "--web", str(web)]
    refused = [on, ["--web", str(web)], ["--public", HOST], ["--public-host", "*", "--web", str(web)]]
    for argv in refused:  # no code, or a wrong option
        with pytest.raises(SystemExit):
            main(argv)
    monkeypatch.setenv(A.CODE_VARIABLE, "tooweak-tooweak1")
    with pytest.raises(SystemExit):
        main(on)
    monkeypatch.setenv(A.CODE_VARIABLE, CODE)
    main(on)
    assert A.CODE_VARIABLE not in os.environ, "the network process must not inherit it"
    access, kw = started
    assert (access.host, access.code) == (HOST, CODE) and CODE not in repr(access)
    assert (kw["host"], kw["access_log"], kw["proxy_headers"]) == ("127.0.0.1", False, False)
    file = tmp_path / "code.txt"
    file.write_text(CODE + "\n")
    main([*on, "--access-code-file", str(file)])
    (web / "main.dart.js").write_bytes(b"a usual build")
    with pytest.raises(SystemExit):
        main([*on, "--access-code-file", str(file)])
    assert len(started) == 4
    out = "".join(capsys.readouterr())
    assert CODE not in out and "tooweak-tooweak1" not in out and "not made for the test-access mode" in out


def test_without_the_mode_there_is_no_login():
    c = TestClient(create_app(FakeNetwork(), FixedQuality()), base_url="http://127.0.0.1")
    assert c.get("/v1/health").status_code == 200 and "developer page" in c.get("/").text
    assert c.get("/v1/health", headers={"Host": HOST}).status_code == 400
    assert c.post("/login", data={"code": CODE}).status_code in (404, 405)
    assert not {"content-security-policy", "set-cookie", "cache-control"} & set(c.get("/v1/health").headers)


