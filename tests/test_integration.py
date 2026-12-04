"""One real Caddy/backend in a private temporary directory; no shared listeners."""
import base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import re
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request


class Backend(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def do_GET(self):
        raw=b"laddy-test-backend"
        self.send_response(200)
        self.send_header("Content-Length",str(len(raw)))
        self.end_headers(); self.wfile.write(raw)


def free_port(with_next=False):
    for _ in range(25):
        with socket.socket() as a,socket.socket() as b:
            a.bind(("127.0.0.1",0)); port=a.getsockname()[1]
            if not with_next: return port
            try: b.bind(("127.0.0.1",port+1))
            except OSError: continue
            return port
    raise RuntimeError("no open port pair")


def req(url, values=None, headers=None, context=None):
    data=None if values is None else urllib.parse.urlencode(values).encode()
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPSHandler(context=context))
    try:
        with opener.open(urllib.request.Request(url, data=data, headers={"Accept-Language":"nl", **(headers or {})}),timeout=4) as r:
            return r.status,r.read().decode()
    except urllib.error.HTTPError as e:
        with e:
            return e.code,e.read().decode()


@unittest.skipUnless(shutil.which("caddy"),"Caddy not installed")
class ManagedCaddyTest(unittest.TestCase):
    def test_create_edit_tls_and_rollback_through_real_ui_endpoints(self):
        with tempfile.TemporaryDirectory(prefix="laddy-test-") as raw, \
             ThreadingHTTPServer(("127.0.0.1",0),Backend) as backend:
            d=Path(raw)
            port=free_port()
            proxy=free_port(with_next=True)
            server=threading.Thread(target=backend.serve_forever,daemon=True); server.start()
            run=subprocess.Popen([sys.executable,"-m","laddy","--data",raw,"--port",str(port),
                                  "--proxy-port",str(proxy)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            origin=f"http://127.0.0.1:{port}"
            try:
                status=None
                for _ in range(100):
                    if run.poll() is not None:
                        self.fail(run.stdout.read().decode())
                    try:
                        status,_=req(origin)
                        break
                    except OSError:
                        time.sleep(.1)
                self.assertEqual(status,401)
                self.assertEqual(req(origin,headers={"Host":"example.invalid"})[0],403)
                key=(d/"web-password").read_text().strip()
                headers={"Authorization":"Basic "+base64.b64encode(("laddy:"+key).encode()).decode()}
                self.assertEqual(0o600,(d/"web-password").stat().st_mode & 0o777)
                self.assertEqual(0o600,(d/"admin.sock").stat().st_mode & 0o777)
                code,page=req(origin+"/?page=routes",headers=headers)
                self.assertEqual(code,200)
                self.assertIn("Nieuwe route",page)
                csrf=re.search(r'name="csrf" value="([^"]+)',page)[1]
                auth={**headers,"Origin":origin}
                def preview(form):
                    code,page=req(origin+"/preview",{**form,"csrf":csrf},auth)
                    self.assertEqual(code,200,page)
                    return re.search(r'name="token" value="([^"]+)',page)[1]
                def apply(token):
                    code,page=req(origin+"/apply",{"token":token,"csrf":csrf},auth)
                    self.assertEqual(code,200,page)
                    self.assertIn("wijziging is toegepast",page)
                domain="laddy-test.invalid"
                route={"action":"save_route","route_id":"","domain":domain,"path":"/app",
                       "port":str(backend.server_port),"transport":"http","access":"local","edge_port":"","tls":""}
                token=preview({**route,"revision":0})
                url=f"http://127.0.0.1:{proxy}/app"
                h={"Host":domain}
                self.assertEqual(req(url,headers=h)[0],404)
                self.assertEqual(req(origin+"/apply",{"token":token,"csrf":csrf},headers)[0],403)
                apply(token)
                self.assertEqual(req(url,headers=h),(200,"laddy-test-backend"))
                self.assertEqual(req(url+"/nested",headers=h)[0],200)
                self.assertEqual(req(url+"name",headers=h)[0],404)
                self.assertEqual(req(url,headers={"Host":"wrong.test"})[0],404)
                self.assertEqual(req(origin+"/apply",{"token":token,"csrf":csrf},auth)[0],409)
                import json
                rid=json.loads((d/"state.json").read_text())["routes"][0]["id"]
                apply(preview({**route,"revision":1,"route_id":rid,"tls":"internal"}))
                ca=d/"caddy-data/caddy/pki/authorities/local/root.crt"
                for _ in range(40):
                    if ca.exists(): break
                    time.sleep(.1)
                self.assertTrue(ca.exists())
                ctx=ssl.create_default_context(cafile=str(ca))
                for attempt in range(30):
                    try:
                        with socket.create_connection(("127.0.0.1",proxy+1),timeout=2) as raw:
                            with ctx.wrap_socket(raw,server_hostname=domain) as stream:
                                stream.sendall(f"GET /app HTTP/1.1\r\nHost: {domain}\r\nConnection: close\r\n\r\n".encode())
                                data=stream.makefile("rb").read()
                        break
                    except (TimeoutError,ssl.SSLError):
                        if attempt==29: raise
                        time.sleep(.1)
                self.assertIn(b"200 OK",data)
                self.assertIn(b"laddy-test-backend",data)
                cert_page=req(origin+"/?page=certificates",headers=headers)[1]
                self.assertIn("Caddy · lokale CA",cert_page)
                if shutil.which("openssl"):
                    self.assertRegex(cert_page,r"(Geldig in Caddy-opslag|Verloopt binnen 30 dagen)")
                self.assertEqual(req(url,headers=h)[0],404)
                apply(preview({"action":"rollback","revision":2}))
                self.assertEqual(req(url,headers=h),(200,"laddy-test-backend"))
                apply(preview({"action":"save_domain","domain":"example.test","mode":"new","revision":3}))
                self.assertIn("example.test",req(origin+"/?page=domains",headers=headers)[1])
                with urllib.request.urlopen(urllib.request.Request(origin+"/icon.png",headers=headers),timeout=4) as ico:
                    self.assertEqual(ico.headers["Content-Type"],"image/png")
                    self.assertEqual(ico.read(8),b"\x89PNG\r\n\x1a\n")
            finally:
                run.terminate()
                try: run.communicate(timeout=10)
                except subprocess.TimeoutExpired: run.kill(); run.communicate()
                backend.shutdown()
