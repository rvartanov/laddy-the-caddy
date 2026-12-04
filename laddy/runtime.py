"""Private state and the dedicated Caddy process. Never touches system Caddy."""
import difflib
import http.client
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import stat
import subprocess
import tempfile
import time

from . import model


def encoded(data):
    return (json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def private_directory(path):
    path.mkdir(parents=True, mode=0o700, exist_ok=True)
    st = path.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
        raise ValueError("De gegevensmap moet van deze gebruiker zijn en modus 0700 hebben.")


def private_read(path):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        st = os.fstat(f.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077 or st.st_size > 4_000_000:
            raise OSError("Untrusted state")
        return f.read(4_000_001)


def atomic_write(path, data):
    fd, temp = tempfile.mkstemp(prefix=".laddy-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp, path)
        fd = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


class UnixConnection(http.client.HTTPConnection):
    def __init__(self, path):
        super().__init__("laddy-admin", timeout=4)
        self.path = os.fspath(path)

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.path)


class Caddy:
    def __init__(self, directory, binary, port, management_port, public_https=None, public_http=None):
        self.directory, self.port = directory, port
        self.management_port, self.public_https, self.public_http = management_port, public_https, public_http
        self.binary = str(Path(shutil.which(binary) or binary).resolve())
        if not os.access(self.binary, os.X_OK):
            raise ValueError("Caddy is niet gevonden. Installeer Caddy of gebruik --caddy.")
        self.admin = directory / "admin.sock"
        if len(os.fsencode(self.admin)) > 95 or "|" in str(self.admin):
            raise ValueError("Kies een korter gegevenspad zonder | voor Caddy.")
        self.env = dict(os.environ, XDG_CONFIG_HOME=str(directory / "caddy-config"),
                        XDG_DATA_HOME=str(directory / "caddy-data"))
        self.env.pop("CADDY_ADMIN", None)
        self.process = None

    def config(self, state):
        if any(r["port"] in {2019, 2375, 2376} for r in state["routes"]):
            raise ValueError("Laddy publiceert geen beheerpoort van Caddy of Docker.")
        doc = model.render_caddy(state, self.port, self.management_port,
                                 public_http_port=self.public_http, public_https_port=self.public_https)
        doc["admin"] = {"listen": "unix/" + str(self.admin) + "|0600", "config": {"persist": False}}
        return doc

    def check(self, doc):
        fd, tmp = tempfile.mkstemp(prefix=".candidate-", suffix=".json", dir=self.directory)
        try:
            with os.fdopen(fd,"wb") as f:
                f.write(encoded(doc))
            with tempfile.TemporaryDirectory(prefix=".check-", dir=self.directory) as scratch:
                isolated = dict(self.env, XDG_CONFIG_HOME=scratch+"/config", XDG_DATA_HOME=scratch+"/data")
                out = subprocess.run([self.binary, "validate", "--config", tmp], env=isolated,
                                     stdin=subprocess.DEVNULL, capture_output=True, timeout=12)
            if out.returncode:
                raise ValueError("Caddy wijst deze configuratie af; niets is toegepast.")
        finally:
            os.unlink(tmp)

    def request(self, method, path, body=None):
        conn = UnixConnection(self.admin)
        try:
            conn.request(method, path, body=body, headers={"Content-Type": "application/json"})
            res = conn.getresponse()
            data = res.read(4_000_001)
            if res.status != 200 or len(data)>4_000_000:
                raise OSError("Caddy did not accept the configuration")
            return data
        finally:
            conn.close()

    def start(self, state):
        if self.admin.exists():
            try:
                self.request("GET", "/config/")
            except (OSError, http.client.HTTPException):
                if not stat.S_ISSOCK(self.admin.lstat().st_mode):
                    raise ValueError("Onverwacht bestand op het Caddy-beheerpad.")
                self.admin.unlink()
            else:
                raise ValueError("Er draait al een Laddy-Caddy in deze gegevensmap.")
        doc = self.config(state)
        self.check(doc)
        path = self.directory / "run.json"
        atomic_write(path, encoded(doc))
        fd = os.open(self.directory / "caddy.log", os.O_APPEND | os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        try:
            self.process = subprocess.Popen([self.binary, "run", "--config", str(path)], env=self.env,
                                            stdin=subprocess.DEVNULL, stdout=fd, stderr=fd)
        finally:
            os.close(fd)
        for _ in range(60):
            if self.process.poll() is not None:
                raise OSError("De eigen Caddy kon niet starten; controleer poortgebruik en het privél log.")
            try:
                self.request("GET", "/config/")
                return
            except (OSError, http.client.HTTPException):
                time.sleep(.1)
        raise OSError("De eigen Caddy werd niet beschikbaar.")

    def apply(self, doc):
        if self.process is None or self.process.poll() is not None:
            raise OSError("Managed Caddy is not available")
        self.request("POST", "/load", encoded(doc))

    def close(self):
        if self.process is not None and self.process.poll() is None:
            self.process.send_signal(signal.SIGTERM)
            try:
                self.process.wait(timeout=6)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()


def show_diff(old, new):
    # The model only holds user-input route descriptions, never credentials.
    return "".join(difflib.unified_diff(encoded(old).decode().splitlines(True),
                                       encoded(new).decode().splitlines(True),
                                       "Actief", "Voorstel"))[:28000]


def certificate_status(caddy, state, paused=False):
    """Read only public certs from this instance's Caddy storage (no issuance)."""
    from datetime import datetime, timezone
    import ssl

    certs=[]
    base=caddy.directory/"caddy-data/caddy/certificates"
    openssl=shutil.which("openssl")
    seen=set()
    for route in sorted(state["routes"],key=lambda r:(r["domain"],r["access"])):
        domain=route["domain"]
        tls=route.get("tls")
        kind=(domain,tls)
        if tls not in ("internal","automatic","tailscale") or kind in seen:
            continue
        seen.add(kind)
        agent={"internal":"Caddy · lokale CA","automatic":"Caddy · ACME","tailscale":"Tailscale"}[tls]
        out={"domain":domain,"issuer":agent,"state":"Beheer gepauzeerd" if paused else "Nog niet in Caddy-opslag","expires":""}
        certs.append(out)
        if paused: continue
        if tls=="tailscale":
            out["state"]="Door Tailscale beheerd; vervaldatum niet uitgelezen"
            continue
        if not openssl:
            out["state"]="Installeer openssl om de vervaldatum te zien"
            continue
        dates=[]
        try:
            folders=list(base.iterdir())[:35]
        except OSError:
            folders=[]
        for folder in folders:
            if (tls=="internal") != (folder.name=="local"): continue
            cert=folder/domain/(domain+".crt")
            try:
                if not cert.is_file() or cert.is_symlink() or base.resolve() not in cert.resolve().parents:
                    continue
                raw=subprocess.run([openssl,"x509","-noout","-enddate","-in",str(cert)],
                                   stdin=subprocess.DEVNULL,capture_output=True,timeout=1,check=True)
                date=ssl.cert_time_to_seconds(raw.stdout.decode("ascii").strip().removeprefix("notAfter="))
                dates.append(date)
            except (ValueError,OSError,subprocess.SubprocessError):
                continue
        if dates:
            deadline=datetime.fromtimestamp(max(dates),timezone.utc)
            remaining=(deadline-datetime.now(timezone.utc)).total_seconds()
            out["expires"]=deadline.strftime("%Y-%m-%d %H:%M UTC")
            out["state"]=("Verlopen" if remaining<=0 else "Verloopt binnen 30 dagen" if remaining<30*86400 else "Geldig in Caddy-opslag")
    return certs
