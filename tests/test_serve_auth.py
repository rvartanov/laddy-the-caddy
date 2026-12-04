import base64
import os
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
import tempfile
import subprocess
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

from laddy.web import Control, ServeTrust, respond_class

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
        class LiveAuth(SimpleNamespace):
            auth = Control.auth
        self.control = LiveAuth(
            password=self.password, csrf="csrf-fixture", state={"revision":0,"routes":[],"domains":[]},
            rollback=self.directory/"undo", caddy=SimpleNamespace(port=8300), frozen=False,
            lock=threading.RLock(), preview=lambda form:self.calls.append(form),
        )
        self.server = ThreadingHTTPServer(("127.0.0.1",0),BaseHTTPRequestHandler)
        port = self.server.server_port
        self.local_host = "127.0.0.1:"+str(port)
        self.server.RequestHandlerClass=respond_class(self.control,port,self.trust)
        self.mock_render=patch("laddy.web.ui.render",return_value="fixture")
        self.mock_render.start()
        self.addCleanup(self.mock_render.stop)
        t=threading.Thread(target=self.server.serve_forever,args=(0.01,),daemon=True)
        t.start()
        self.addCleanup(t.join,1)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def call(self,headers,method="GET",body=None,source="127.0.0.1"):
        sock=HTTPConnection("127.0.0.1",self.server.server_port,timeout=3,source_address=(source,0))
        url="/?page=domains" if method=="GET" else "/preview"
        try:
            sock.putrequest(method,url,skip_host=True)
            for k,v in headers:sock.putheader(k,v)
            if body is not None:
                sock.putheader("Content-Type","application/x-www-form-urlencoded")
                sock.putheader("Content-Length",str(len(body)))
            sock.endheaders(body)
            reply=sock.getresponse()
            reply.read()
            return reply.status
        finally:sock.close()

    def forwarded(self,addr=DEVICE4,basic=True):
        return [("Host",HOST),("X-Forwarded-Proto","https"),("X-Forwarded-Host",HOST),
                ("X-Forwarded-For",addr)]+([("Authorization",AUTH)] if basic else [])

    def body(self,csrf="csrf-fixture"):
        return urlencode({"csrf":csrf,"action":"save_domain","domain":"fixture.test"}).encode()

    def test_existing_localhost_with_basic_and_post_origin(self):
        headers=[("Host",self.local_host),("Authorization",AUTH)]
        self.assertEqual(self.call(headers),200)
        self.assertEqual(self.call(headers[:1]),401)
        self.assertEqual(self.call(headers+[("Origin","http://"+self.local_host)],"POST",self.body()),200)
        self.assertEqual(self.call(headers+[("Origin",ORIGIN)],"POST",self.body()),403)
        self.assertEqual(len(self.calls),1)
        self.assertEqual(self.call(headers+[("X-Forwarded-For",DEVICE4)]),403)

    def test_allowlisted_ipv4_and_ipv6_still_need_basic(self):
        self.assertEqual(self.call(self.forwarded()),200)
        self.assertEqual(self.call(self.forwarded(DEVICE6.upper())),200)
        self.assertEqual(self.call(self.forwarded(basic=False)),401)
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
            conn=HTTPConnection("127.0.0.1",self.server.server_port,timeout=3)
            try:
                conn.putrequest(method,path,skip_host=True)
                for k,v in self.forwarded()+[("Origin",v) for v in origins]:
                    conn.putheader(k,v)
                if body is not None:
                    conn.putheader("Content-Type","application/x-www-form-urlencoded")
                    conn.putheader("Content-Length",str(len(body)))
                conn.endheaders(body)
                response=conn.getresponse()
                response.read()
                return response.status,dict(response.getheaders())
            finally:conn.close()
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
        self.server.RequestHandlerClass=respond_class(self.control,self.server.server_port)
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
