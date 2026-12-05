import base64
import os
from http.client import HTTPResponse
from io import BytesIO
import re
from pathlib import Path
import sys
import tempfile
import subprocess
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

from laddy import browser_auth
from laddy.web import PrivateIngresses, ServeTrust, respond_class

HOST = "fixture-device.example.test:8450"
DEVICE4 = "100.64.7.23"
DEVICE6 = "fd7a:115c:a1e0:3::23"
ORIGINAL_PASSWORD = "simulated-original-generated-password"
def auth_header(password, username="laddy"):
    return "Basic " + base64.b64encode((username+":"+password).encode()).decode()
AUTH = auth_header(ORIGINAL_PASSWORD)
ORIGIN = "https://" + HOST


class ServeAuthTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.devices = self.directory/"devices"
        self.devices.write_text(f"# test only\n{DEVICE4}\n{DEVICE6} # fixture\n")
        self.devices.chmod(0o600)
        self.trust = ServeTrust(HOST,self.devices)
        self.calls=[]
        self.password = self.directory/"web-password"
        self.password.write_text(ORIGINAL_PASSWORD+"\n")
        self.password.chmod(0o600)
        self.control = SimpleNamespace(
            password=self.password, csrf="csrf-fixture", state={"revision":0,"routes":[],"domains":[]},
            rollback=self.directory/"undo", caddy=SimpleNamespace(port=8300), frozen=False,
            lock=threading.RLock(), preview=lambda form:self.calls.append(form),
        )
        self.port = 8877
        self.local_host = f"127.0.0.1:{self.port}"
        self.handler = respond_class(self.control, self.port, self.trust)
        self.discovery = patch("laddy.web.discovery.discover", return_value={}).start()
        self.addCleanup(patch.stopall)

    def send(self, method, path, headers, body=None, source="127.0.0.1"):
        """Exercise HTTP parsing and dispatch with memory streams, without a listener."""
        headers = list(headers)
        if body is not None:
            headers.extend([("Content-Type", "application/x-www-form-urlencoded"),
                            ("Content-Length", str(len(body)))])
        lines = [f"{method} {path} HTTP/1.0", *(f"{k}: {v}" for k, v in headers), "", ""]
        request = BytesIO("\r\n".join(lines).encode() + (body or b""))
        output = BytesIO()
        connection = SimpleNamespace(makefile=lambda *_: request, sendall=output.write,
                                     settimeout=lambda _: None)
        self.handler(connection, (source, 12345), None)
        output.seek(0)
        response = HTTPResponse(SimpleNamespace(makefile=lambda *_: output))
        response.begin()
        return response.status, response.headers, response.read().decode()

    def call(self, headers, method="GET", body=None, source="127.0.0.1"):
        path = "/?page=domains" if method == "GET" else "/preview"
        return self.send(method, path, headers, body, source)[0]

    def begin(self, extra=()):
        code, h, html = self.send("GET", "/?page=settings", self.forwarded(basic=False) + list(extra))
        self.assertEqual(code, 200)
        self.assertNotIn("WWW-Authenticate", h)
        self.assertEqual(h["Cache-Control"], "no-store")
        cookie = self.check_cookie(h, browser_auth.FORM_AGE)
        self.assertNotIn(cookie.split("=")[1], html)
        self.assertNotIn(ORIGINAL_PASSWORD, html)
        self.assertNotIn(self.control.csrf, html)
        self.assertNotIn('action="/language"', html)
        self.discovery.assert_not_called()
        return cookie, self.csrf(html)

    def check_cookie(self, headers, age):
        cookie, *attrs = headers["Set-Cookie"].split("; ")
        self.assertEqual(set(attrs), {"Path=/", "Secure", "HttpOnly", "SameSite=Strict" if age == browser_auth.FORM_AGE else "SameSite=Lax", f"Max-Age={age}"})
        self.assertRegex(cookie, r"^__Host-laddy=[a-zA-Z0-9_-]{43}$")
        return cookie

    def csrf(self, html):
        return re.search(r'name="csrf" value="([^"]+)"', html)[1]

    def submit(self, path, cookie, fields, origins=(ORIGIN,), extra=()):
        headers = self.forwarded(basic=False) + [("Cookie", cookie)] + [("Origin", o) for o in origins]
        return self.send("POST", path, headers + list(extra), urlencode(fields).encode())

    def credentials(self, csrf):
        return {"csrf": csrf, "username": "laddy", "password": ORIGINAL_PASSWORD}

    def login(self):
        old, csrf = self.begin()
        code, h, body = self.submit("/login", old, self.credentials(csrf))
        self.assertEqual((code, h["Location"], body), (303, "/", ""))
        session = self.check_cookie(h, browser_auth.SESSION_AGE)
        self.assertNotEqual(session, old)
        self.assertEqual(self.submit("/login", old, self.credentials(csrf))[0], 400)
        return session

    def settings(self, session, extra=()):
        headers = self.forwarded(basic=False) + [("Cookie", session)] + list(extra)
        return self.send("GET", "/?page=settings", headers)

    def test_browser_settings_and_logout(self):
        session = self.login()
        code, _, html = self.settings(session)
        self.assertEqual(code, 200)
        self.assertIn('action="/logout"', html)
        self.assertNotIn(session.split("=")[1], html)
        csrf = self.csrf(html)
        self.assertNotEqual(csrf, self.control.csrf)
        self.assertEqual(self.submit("/preview", session, {"csrf": csrf, "action": "save_domain"})[0], 200)
        self.assertEqual(self.calls, [{"action": "save_domain"}])
        fields = {"csrf": csrf, "lang": "nl"}
        self.assertEqual(self.submit("/language", session, fields, origins=())[0], 403)
        self.assertEqual(self.submit("/language", session, dict(fields, csrf=self.control.csrf))[0], 400)
        code, h, _ = self.submit("/language", session, fields)
        self.assertEqual((code, h["Location"]), (303, "/?page=settings"))
        lang = h["Set-Cookie"].partition(";")[0]
        self.assertIn("Uitloggen", self.settings(session + "; " + lang)[2])
        for bad in ([("Authorization", "invalid")], [("Authorization", AUTH)] * 2):
            self.assertEqual(self.settings(session, bad)[0], 401)
        self.assertEqual(self.settings(session, [("Tailscale-Funnel-Request", "?0")])[0], 403)
        self.assertEqual(self.submit("/logout", session, {"csrf": csrf}, origins=("null",))[0], 403)
        self.assertEqual(self.submit("/logout", session, {"csrf": "wrong"})[0], 400)
        self.assertIn('action="/logout"', self.settings(session)[2])
        code, h, _ = self.submit("/logout", session, {"csrf": csrf})
        self.assertEqual((code, h["Location"]), (303, "/"))
        self.assertIn("Max-Age=0", h["Set-Cookie"])
        self.assertIn('action="/login"', self.settings(session)[2])

    def test_signin_language_preference_and_expired_form(self):
        with patch("laddy.browser_auth.time.monotonic", return_value=100):
            for headers, lang in (([("Accept-Language", "nl-NL,en")], "nl"),
                                  ([("Cookie", "laddy_lang=en"), ("Accept-Language", "nl")], "en")):
                _, _, html = self.send("GET", "/", self.forwarded(basic=False) + headers)
                self.assertIn(f'<html lang="{lang}">', html)
            cookie, csrf = self.begin()
        with patch("laddy.browser_auth.time.monotonic", return_value=100 + browser_auth.FORM_AGE):
            code, h, html = self.submit("/login", cookie, self.credentials(csrf))
            self.assertEqual(code, 400)
            self.assertIn("expired", html)
            fresh = self.check_cookie(h, browser_auth.FORM_AGE)
            self.assertEqual(self.submit("/login", fresh, self.credentials(self.csrf(html)))[0], 303)

    def test_browser_state_bounds_with_small_fixture_limit(self):
        with patch.object(browser_auth, "CAPACITY", 2):
            devices = ["100.64.0.1", "100.64.0.2", "100.64.0.3"]
            store = browser_auth.BrowserAuth()
            sessions = []
            for device in devices:
                token, form = store.begin(ORIGIN)
                code, session = store.login(token, form, device, b"fixture", b"fixture", (1,))
                self.assertEqual(code, 303)
                sessions.append(session)
            self.assertIsNone(store.lookup(sessions[0], ORIGIN, (1,)))
            for device, status in zip(devices, (401, 401, 429)):
                token, form = store.begin(ORIGIN)
                self.assertEqual(store.login(token, form, device, b"wrong", b"fixture", (1,))[0], status)
            for table in (store.forms, store.sessions, store.failures):
                self.assertEqual(len(table), 2)

    def test_login_requires_both_origin_and_browser_csrf(self):
        cookie, csrf = self.begin()
        fields = self.credentials(csrf)
        for origins in ((), ("null",), (ORIGIN + "/",), (ORIGIN, ORIGIN)):
            self.assertEqual(self.submit("/login", cookie, fields, origins)[0], 403)
        self.assertEqual(self.submit("/login", cookie, dict(fields, csrf=self.control.csrf))[0], 400)
        other, _ = self.begin()
        self.assertEqual(self.submit("/login", other, fields)[0], 400)
        self.assertEqual(self.submit("/language", cookie, {"csrf": csrf, "lang": "nl"})[0], 401)
        self.assertEqual(self.submit("/login", cookie, fields)[0], 303)

    def test_session_origin_expiry_rotation_and_loopback(self):
        other = "fixture-device.example.test:8451"
        self.handler = respond_class(self.control, self.port, PrivateIngresses([HOST, other], self.devices))
        with patch("laddy.browser_auth.time.monotonic", return_value=100):
            session = self.login()
            csrf = self.csrf(self.settings(session)[2])
            code, h, _ = self.submit("/login", session, self.credentials(csrf))
            self.assertEqual(code, 303)
            rotated = self.check_cookie(h, browser_auth.SESSION_AGE)
            self.assertNotEqual(rotated, session)
            self.assertIn('action="/login"', self.settings(session)[2])
            other_headers = [(k, other if v == HOST else v) for k, v in self.forwarded(basic=False)]
            code, _, html = self.send("GET", "/", other_headers + [("Cookie", rotated)])
            self.assertEqual(code, 200)
            self.assertIn('action="/login"', html)
            code, h, _ = self.send("GET", "/", [("Host", self.local_host), ("Cookie", rotated)])
            self.assertEqual(code, 401)
            self.assertIn("Basic", h["WWW-Authenticate"])
        with patch("laddy.browser_auth.time.monotonic", return_value=100 + browser_auth.SESSION_AGE):
            self.assertIn('action="/login"', self.settings(rotated)[2])

    def test_session_revocation_on_credential_replacement(self):
        session = self.login()
        self.assertEqual(self._set_username("fixture-admin").returncode, 0)
        self.assertEqual(self._set_username("laddy").returncode, 0)
        self.assertIn('action="/login"', self.settings(session)[2])
        session = self.login()
        self.assertEqual(self._reset(self.directory).returncode, 0)
        self.assertIn('action="/login"', self.settings(session)[2])

    def test_failed_forms_rate_limited_across_fresh_cookies(self):
        with patch("laddy.browser_auth.time.monotonic", return_value=100):
            for _ in range(browser_auth.FAIL_LIMIT):
                cookie, csrf = self.begin()
                code, _, html = self.submit("/login", cookie, dict(self.credentials(csrf), password="fixture-bad"))
                self.assertEqual(code, 401)
                self.assertNotIn("fixture-bad", html)
            cookie, csrf = self.begin()
            self.assertEqual(self.submit("/login", cookie, self.credentials(csrf))[0], 429)
            self.assertEqual(self.call(self.forwarded()), 200)
        with patch("laddy.browser_auth.time.monotonic", return_value=100 + browser_auth.FAIL_WINDOW):
            self.assertEqual(self.submit("/login", cookie, self.credentials(csrf))[0], 303)

    def forwarded(self,addr=DEVICE4,basic=True):
        return [("Host",HOST),("X-Forwarded-Proto","https"),("X-Forwarded-Host",HOST),
                ("X-Forwarded-For",addr)]+([("Authorization",AUTH)] if basic else [])

    def body(self,csrf="csrf-fixture"):
        return urlencode({"csrf":csrf,"action":"save_domain","domain":"fixture.test"}).encode()

    def test_default_https_authority_serves_bare_browser_host(self):
        bare = "fixture-device.example.test"
        trust = ServeTrust(bare + ":443", self.devices)
        self.handler = respond_class(self.control, self.port, trust)
        headers = [("Host", bare), ("X-Forwarded-Proto", "https"),
                   ("X-Forwarded-Host", bare), ("X-Forwarded-For", DEVICE4)]
        code, h, html = self.send("GET", "/", headers)
        self.assertEqual(code, 200)
        cookie = self.check_cookie(h, browser_auth.FORM_AGE)
        code, _, _ = self.send("POST", "/login", headers + [("Cookie", cookie), ("Origin", "https://" + bare)],
                               urlencode(self.credentials(self.csrf(html))).encode())
        self.assertEqual(code, 303)
        with self.assertRaises(ValueError):
            PrivateIngresses([bare, bare + ":443"], self.devices)

    def test_existing_localhost_with_basic_and_post_origin(self):
        headers=[("Host",self.local_host),("Authorization",AUTH)]
        self.assertEqual(self.call(headers),200)
        self.assertEqual(self.call(headers[:1]),401)
        self.assertEqual(self.call(headers+[("Origin","http://"+self.local_host)],"POST",self.body()),200)
        self.assertEqual(self.call(headers+[("Origin",ORIGIN)],"POST",self.body()),403)
        self.assertEqual(len(self.calls),1)
        self.assertEqual(self.call(headers+[("X-Forwarded-For",DEVICE4)]),403)

    def test_allowlisted_ipv4_and_ipv6_accept_basic_or_show_signin(self):
        self.assertEqual(self.call(self.forwarded()),200)
        self.assertEqual(self.call(self.forwarded(DEVICE6.upper())),200)
        self.assertEqual(self.call(self.forwarded(basic=False)),200)
        self.assertEqual(self.call(self.forwarded()+[("Authorization",AUTH)]),401)
        self.assertEqual(self.call(self.forwarded(),source="127.0.0.2"),403)

    def test_wrong_device_missing_forwarding_and_funnel(self):
        self.assertEqual(self.call(self.forwarded("100.64.7.24")),403)
        self.assertEqual(self.call([("Host",HOST),("Authorization",AUTH)]),403)
        self.assertEqual(self.call(self.forwarded()+[("Tailscale-Funnel-Request","?1")]),403)
        self.assertEqual(self.call(self.forwarded()+[("Tailscale-Funnel-Request","?0")]),403)
        self.assertEqual(self.call([("Host",self.local_host),("Authorization",AUTH),
                                    ("Tailscale-Funnel-Request","?1")]),403)

    def test_malformed_wrong_and_duplicate_proxy_values(self):
        for addr in ("127.0.0.1","100.64.7.23:8080","["+DEVICE6+"]",
                     DEVICE6+"%eth0",DEVICE4+", 100.64.7.24"):
            with self.subTest(addr=addr):self.assertEqual(self.call(self.forwarded(addr)),403)
        for key,value in (("Host",HOST),("X-Forwarded-Proto","https"),("X-Forwarded-For",DEVICE4),
                          ("X-Forwarded-Host",HOST),("Forwarded","for="+DEVICE4)):
            with self.subTest(key=key):
                self.assertEqual(self.call(self.forwarded()+[(key,value)]),403)
        for key,value in (("Host","other.example.test:8450"),("X-Forwarded-Proto","http"),
                          ("X-Forwarded-Host","other.example.test:8450")):
            with self.subTest(key=key):
                headers=[(k,value if k==key else v) for k,v in self.forwarded()]
                self.assertEqual(self.call(headers),403)

    def test_post_pins_scheme_and_host_and_preserves_csrf(self):
        headers=self.forwarded()
        for origin in ("http://"+HOST,"http://"+self.local_host,"https://"+HOST+"/","https://evil.test"):
            with self.subTest(origin=origin):
                self.assertEqual(self.call(headers+[("Origin",origin)],"POST",self.body()),403)
        self.assertEqual(self.call(headers,"POST",self.body()),403)
        self.assertEqual(self.call(headers+[("Origin",ORIGIN)]*2,"POST",self.body()),403)
        self.assertEqual(self.call(headers+[("Origin",ORIGIN)],"POST",self.body("wrong")),400)
        self.assertEqual(self.calls,[])
        self.assertEqual(self.call(headers+[("Origin",ORIGIN)],"POST",self.body()),200)
        self.assertEqual(len(self.calls),1)

    def test_language_form_referrer_policy_and_origin_over_private_proxy(self):
        def send(method,path,origins=(),body=None):
            headers = self.forwarded() + [("Origin", v) for v in origins]
            return self.send(method, path, headers, body)[:2]
        status,h=send("GET","/?page=settings")
        self.assertEqual(status,200)
        self.assertEqual(h["Referrer-Policy"],"same-origin")
        body=urlencode({"csrf":"csrf-fixture","lang":"en"}).encode()
        for bad in ((),("null",),("https://other.example.test",),(ORIGIN,ORIGIN)):
            with self.subTest(origins=bad):
                self.assertEqual(send("POST","/language",bad,body)[0],403)
        status,h=send("POST","/language",(ORIGIN,),body)
        self.assertEqual(status,303)
        self.assertEqual(h["Location"],"/?page=settings")
        self.assertIn("laddy_lang=en",h["Set-Cookie"])
        self.assertIn("SameSite=Strict; Secure",h["Set-Cookie"])
        self.assertEqual(self.control.state,{"revision":0,"routes":[],"domains":[]})
        self.assertEqual(self.calls,[])

    def test_revocation_disallows_device_without_restart(self):
        self.devices.write_text(DEVICE6+"\n")
        self.assertEqual(self.call(self.forwarded()),403)
        self.assertEqual(self.call(self.forwarded(DEVICE6)),200)
        self.devices.chmod(0o644)
        self.assertEqual(self.call(self.forwarded(DEVICE6)),403)
        self.devices.unlink()
        self.assertEqual(self.call(self.forwarded(DEVICE6)),403)

    def test_unconfigured_proxy_route_fails_closed(self):
        self.handler=respond_class(self.control,self.port)
        self.assertEqual(self.call(self.forwarded()),403)
        self.assertEqual(self.call([("Host",self.local_host),("Authorization",AUTH)]),200)

    def test_device_file_no_symlink_no_nonregular_no_public_ip(self):
        alias=self.directory/"alias"
        alias.symlink_to(self.devices)
        with self.assertRaises(OSError):ServeTrust(HOST,alias)
        fifo=self.directory/"fifo"
        os.mkfifo(fifo,0o600)
        with self.assertRaises(ValueError):ServeTrust(HOST,fifo)
        self.devices.write_text("192.0.2.18\n")
        with self.assertRaises(ValueError):ServeTrust(HOST,self.devices)
        self.devices.write_bytes(b"\xff")
        with self.assertRaises(ValueError):ServeTrust(HOST,self.devices)

    def _reset(self, directory):
        return subprocess.run([sys.executable,"-m","laddy","reset-password","--data",str(directory)],
                              capture_output=True,text=True,timeout=5)

    def test_password_reset_revokes_old_login_without_restart(self):
        old = [("Host",self.local_host),("Authorization",AUTH)]
        self.assertEqual(self.call(old),200)
        self.assertEqual(self.call(self.forwarded()),200)
        run = self._reset(self.directory)
        self.assertEqual(run.returncode,0,run.stderr)
        new_key = self.password.read_text().strip()
        self.assertNotEqual(new_key,ORIGINAL_PASSWORD)
        self.assertRegex(new_key,r"^[A-Za-z0-9_-]{36}$")
        self.assertEqual(self.password.stat().st_mode & 0o777,0o600)
        self.assertIn(str(self.password),run.stdout)
        self.assertNotIn(new_key,run.stdout+run.stderr)
        self.assertNotIn(ORIGINAL_PASSWORD,run.stdout+run.stderr)
        self.assertEqual(self.call(old),401)
        self.assertEqual(self.call(self.forwarded()),401)
        new = [("Host",self.local_host),("Authorization",auth_header(new_key))]
        self.assertEqual(self.call(new),200)
        new_fwd = self.forwarded(basic=False)+[("Authorization",auth_header(new_key))]
        self.assertEqual(self.call(new_fwd),200)
        self.assertEqual(self.call(new_fwd+[("Origin",ORIGIN)],"POST",self.body()),200)

    def test_password_reset_rejects_bad_permissions_or_links_without_touching_target(self):
        missing = self.directory/"missing"
        self.assertNotEqual(self._reset(missing).returncode,0)
        self.assertFalse(missing.exists())
        alias = self.directory/"alias"
        alias.symlink_to(self.directory,target_is_directory=True)
        self.assertNotEqual(self._reset(alias).returncode,0)
        self.directory.chmod(0o750)
        self.assertNotEqual(self._reset(self.directory).returncode,0)
        self.directory.chmod(0o700)
        self.password.chmod(0o644)
        self.assertNotEqual(self._reset(self.directory).returncode,0)
        self.password.chmod(0o600)
        outside = self.directory/"outside"
        self.password.rename(outside)
        self.assertNotEqual(self._reset(self.directory).returncode,0)
        self.assertFalse(self.password.exists())
        self.password.symlink_to(outside)
        self.assertNotEqual(self._reset(self.directory).returncode,0)
        self.assertEqual(outside.read_text().strip(),ORIGINAL_PASSWORD)
        self.assertTrue(self.password.is_symlink())
        self.assertEqual(self.call(self.forwarded()),401)

    def _set_username(self,name):
        return subprocess.run([sys.executable,"-m","laddy","set-username",name,"--data",str(self.directory)],
                              capture_output=True,text=True,timeout=5)

    def test_set_username_is_hot_and_password_remains_unchanged(self):
        old = [("Host",self.local_host),("Authorization",AUTH)]
        username_file = self.directory/"web-username"
        self.assertFalse(username_file.exists())
        self.assertEqual(self.call(old),200)
        name = "Fixture.Admin_2"
        result = self._set_username(name)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn(name,result.stdout)
        self.assertNotIn(ORIGINAL_PASSWORD,result.stdout+result.stderr)
        self.assertEqual(self.password.read_text().strip(),ORIGINAL_PASSWORD)
        self.assertEqual(username_file.read_text(),name+"\n")
        self.assertEqual(username_file.stat().st_mode & 0o777,0o600)
        self.assertEqual(self.call(old),401)
        self.assertEqual(self.call(self.forwarded()),401)
        new = [("Host",self.local_host),("Authorization",auth_header(ORIGINAL_PASSWORD,name))]
        self.assertEqual(self.call(new),200)
        fwd = self.forwarded(basic=False)+[("Authorization",auth_header(ORIGINAL_PASSWORD,name))]
        self.assertEqual(self.call(fwd+[("Origin",ORIGIN)],"POST",self.body()),200)
        self.assertEqual(self._reset(self.directory).returncode,0)
        self.assertEqual(username_file.read_text().strip(),name)
        self.assertEqual(self.call(new),401)
        fresh = self.password.read_text().strip()
        self.assertEqual(self.call([("Host",self.local_host),("Authorization",auth_header(fresh,name))]),200)

    def test_set_username_rejects_invalid_name_modes_or_symlink(self):
        username_file = self.directory/"web-username"
        for name in ("","with space","wrong:colon","élan","a"*49,".leading","a\nzz"):
            with self.subTest(name=name):self.assertNotEqual(self._set_username(name).returncode,0)
        self.assertFalse(username_file.exists())
        outside = self.directory/"outside-user"
        outside.write_text("unchanged\n")
        outside.chmod(0o600)
        username_file.symlink_to(outside)
        self.assertNotEqual(self._set_username("allowed").returncode,0)
        self.assertTrue(username_file.is_symlink())
        self.assertEqual(outside.read_text(),"unchanged\n")
        self.assertEqual(self.call(self.forwarded()),401)
        username_file.unlink()
        username_file.write_text("allowed\n")
        username_file.chmod(0o644)
        self.assertNotEqual(self._set_username("other").returncode,0)
        self.assertEqual(username_file.read_text(),"allowed\n")

    def test_trust_config_uses_exact_dns_authority(self):
        for host in ("https://"+HOST,HOST+"/x","other.test:99999","127.0.0.1:8765",
                     "name.test:00443","UPPER.example.test","host.test@other.test","example.test\n"):
            with self.subTest(host=host),self.assertRaises(ValueError):ServeTrust(host,self.devices)
        self.assertEqual(ServeTrust("fixture-device.example.test:443",self.devices).origin,
                         "https://fixture-device.example.test")

if __name__=="__main__":
    unittest.main()
