"""Loopback management of Laddy's own HTTP/TLS routes, never system Caddy."""
import argparse
import base64
from contextlib import contextmanager
import fcntl
import hmac
from http.cookies import SimpleCookie
import ipaddress
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import signal
import stat
import sys
import subprocess
import threading
import time
from urllib.parse import parse_qs, urlsplit

from . import DISPLAY_VERSION, browser_auth, discovery, edge, model, runtime, ui
from .web_strings import EN as WEB_EN


_SERVE_HOSTNAME = re.compile(
    r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+"
)
_SERVE_PORT = re.compile(r"[1-9][0-9]{0,4}")
_TAILNET_IPS = tuple(ipaddress.ip_network(cidr) for cidr in ("100.64.0.0/10", "fd7a:115c:a1e0::/48"))
_DEVICE_FILE_MAX = 8_192
_FORWARDED_HEADERS = ("X-Forwarded-For", "X-Forwarded-Proto", "X-Forwarded-Host", "X-Forwarded-Port", "Forwarded")
_FUNNEL_HEADER = "Tailscale-Funnel-Request"


def _device_address(text):
    if "%" in text or not text.isascii():
        raise ValueError("Ongeldig Tailscale-apparaatadres.")
    address = ipaddress.ip_address(text)
    if not any(address in network for network in _TAILNET_IPS):
        raise ValueError("Gebruik een Tailscale-adres uit de gedeelde IP-ruimte.")
    return address


class ServeTrust:
    """Optional trust in a local Tailscale Serve proxy (never Funnel)."""

    def __init__(self, host, device_file):
        name, sep, port = host.partition(":")
        if (len(name) > 253 or not _SERVE_HOSTNAME.fullmatch(name)
                or name.rsplit(".", 1)[-1].isdigit()
                or sep and (not _SERVE_PORT.fullmatch(port) or not 1 <= int(port) <= 65535)):
            raise ValueError("Gebruik een kleine-letter DNS-hostnaam met eventueel :poort, zonder schema of pad.")
        self.host = name if port == "443" else host
        self.origin = "https://" + self.host
        self.device_file = Path(device_file)
        self.addresses()  # Fail on a misconfigured explicit opt-in before opening the server.

    def addresses(self):
        # Read through a single descriptor: no symlinks, owner/mode check on what
        # we actually open, bounded size, and nonblocking if replaced by a FIFO.
        fd = os.open(self.device_file, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as f:
            st = os.fstat(f.fileno())
            if (not stat.S_ISREG(st.st_mode) or st.st_uid != os.geteuid()
                    or stat.S_IMODE(st.st_mode) != 0o600 or st.st_size > _DEVICE_FILE_MAX):
                raise ValueError("Het apparaatbestand moet een privé-eigenaarbestand met modus 0600 zijn.")
            raw = f.read(_DEVICE_FILE_MAX + 1)
        if len(raw) > _DEVICE_FILE_MAX:
            raise ValueError("Het apparaatbestand is te groot.")
        addresses = set()
        for line in raw.decode("ascii").splitlines():
            text = line.partition("#")[0].strip()
            if text:
                addresses.add(_device_address(text))
        return addresses

    def request_origin(self, headers):
        if (headers.get_all("Host") != [self.host] or headers.get_all("X-Forwarded-Proto") != ["https"]
                or headers.get_all("X-Forwarded-Host") not in (None, [self.host])
                or headers.get_all("Forwarded") is not None
                or headers.get_all("X-Forwarded-Port") is not None):
            return None
        values = headers.get_all("X-Forwarded-For") or []
        if len(values) != 1:
            return None
        try:
            if _device_address(values[0]) in self.addresses():
                return self.origin
        except (ValueError, OSError):
            pass  # Don't disclose device allowlisting or state.
        return None


class PrivateIngresses:
    """A small exact set of loopback-facing trusted TLS ingress authorities."""

    def __init__(self, names, devices):
        allowed=list(names)
        if not 1<=len(allowed)<=8 or len(set(allowed))!=len(allowed):
            raise ValueError("Configure one to eight distinct private authorities.")
        self.entries=tuple(ServeTrust(name,devices) for name in allowed)
        if len({entry.host for entry in self.entries}) != len(self.entries):
            raise ValueError("Configureer elke privé-HTTPS-ingang één keer.")

    def request_origin(self,headers):
        for target in self.entries:
            origin=target.request_origin(headers)
            if origin:return origin
        return None


_PASSWORD_NAME = "web-password"
_USERNAME_NAME = "web-username"
_PASSWORD_VALUE = re.compile(rb"[A-Za-z0-9_-]{20,128}")
_USERNAME_VALUE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,47}")


def _new_password():
    return (secrets.token_urlsafe(27) + "\n").encode("ascii")


def _credential_snapshot(path, *, dir_fd=None):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dir_fd)
    with os.fdopen(fd,"rb") as f:
        st = os.fstat(f.fileno())
        if (not stat.S_ISREG(st.st_mode) or st.st_uid != os.geteuid()
                or stat.S_IMODE(st.st_mode) != 0o600 or st.st_size > 512):
            raise ValueError("Het aanmeldbestand moet een privé-eigenaarbestand met modus 0600 zijn.")
        value = f.read(513)
    if len(value) > 512:
        raise ValueError("Het aanmeldbestand is te groot.")
    return value, (st.st_dev, st.st_ino, st.st_ctime_ns)


def _credential_file(path, *, dir_fd=None):
    return _credential_snapshot(path, dir_fd=dir_fd)[0]


def _username_name(value):
    if not isinstance(value, str) or not _USERNAME_VALUE.fullmatch(value):
        raise ValueError("Gebruik 1–48 letters, cijfers, punt, streepje of underscore; begin met een letter of cijfer.")
    return value


def _username_snapshot(path):
    try:
        value, stamp = _credential_snapshot(path)
    except FileNotFoundError:
        return "laddy", None
    return _username_name(value.decode("ascii").removesuffix("\n")), stamp


def _read_username(path):
    return _username_snapshot(path)[0]


def _credentials(path):
    raw, password_stamp = _credential_snapshot(path)
    value = raw.strip()
    if not _PASSWORD_VALUE.fullmatch(value):
        raise ValueError("Ongeldig wachtwoordbestand.")
    username, username_stamp = _username_snapshot(path.with_name(_USERNAME_NAME))
    auth = b"Basic " + base64.b64encode(username.encode("ascii") + b":" + value)
    return auth, (password_stamp, username_stamp)


@contextmanager
def _credential_directory(directory):
    fd = os.open(directory,os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        st = os.fstat(fd)
        if st.st_uid != os.geteuid() or stat.S_IMODE(st.st_mode) != 0o700:
            raise ValueError("De bestaande gegevensmap moet van deze gebruiker zijn en modus 0700 hebben.")
        yield fd
    finally:
        os.close(fd)


def _replace_credential(dir_fd,name,data):
    temp = ".laddy-credential-" + secrets.token_hex(16)
    fd = os.open(temp,os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,0o600,dir_fd=dir_fd)
    try:
        with os.fdopen(fd,"wb") as file:
            os.fchmod(file.fileno(),0o600)
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp,name,src_dir_fd=dir_fd,dst_dir_fd=dir_fd)
        temp = None
        os.fsync(dir_fd)
    finally:
        if temp is not None:
            os.unlink(temp,dir_fd=dir_fd)


def reset_password(directory):
    """Atomically replace only an existing private management password."""
    directory = Path(directory)
    with _credential_directory(directory) as fd:
        _credential_file(_PASSWORD_NAME,dir_fd=fd)
        _replace_credential(fd,_PASSWORD_NAME,_new_password())
    return directory/_PASSWORD_NAME


def set_username(directory, username):
    """Atomically persist an explicit local web username, never the password."""
    username = _username_name(username)
    with _credential_directory(directory) as fd:
        _credential_file(_PASSWORD_NAME,dir_fd=fd)
        try:
            _credential_file(_USERNAME_NAME,dir_fd=fd)
        except FileNotFoundError:
            pass
        _replace_credential(fd,_USERNAME_NAME,(username+"\n").encode("ascii"))
    return username


def _credential_cli(command,argv):
    reset = command == "reset-password"
    description = "Vervang het lokale beheerwachtwoord." if reset else "Verander de lokale beheergebruikersnaam."
    parser = argparse.ArgumentParser(prog=f"laddy {command}",description=description)
    parser.add_argument("--data",type=Path,default=Path.home()/".local/state/laddy")
    if not reset:
        parser.add_argument("name")
    args = parser.parse_args(argv)
    try:
        if reset:
            path = reset_password(args.data.absolute())
            print(f"Beheerwachtwoord vernieuwd. Lees het privébestand: {path}")
        else:
            name = set_username(args.data.absolute(),args.name)
            print(f"Beheergebruikersnaam gewijzigd in {name}. Het wachtwoord is niet gewijzigd.")
    except (ValueError,OSError) as exc:
        parser.exit(1,f"Aanmeldgegevens niet gewijzigd: {exc}\n")


class Control:
    def __init__(self, directory, caddy, route_port, management_port, ts, public_https=None, public_http=None):
        self.directory=directory
        runtime.private_directory(directory)
        self.lockfile=os.fdopen(os.open(directory/"lock", os.O_CREAT|os.O_NOFOLLOW|os.O_RDWR,0o600),"r+")
        fcntl.flock(self.lockfile,fcntl.LOCK_EX|fcntl.LOCK_NB)
        self.lock=threading.RLock()
        self.state_file=directory/"state.json"
        if not self.state_file.exists():
            runtime.atomic_write(self.state_file,runtime.encoded(model.empty_state()))
        self.state=json.loads(runtime.private_read(self.state_file))
        self.journal=directory/"pending.json"
        self.rollback=directory/"previous.json"
        self.password=directory/_PASSWORD_NAME
        if not os.path.lexists(self.password):
            runtime.atomic_write(self.password,_new_password())
        _credentials(self.password)
        self.csrf=secrets.token_urlsafe(32)
        self.caddy=runtime.Caddy(directory,caddy,route_port,management_port,public_https,public_http)
        self.edge=edge.Edge(ts)
        self.plan=None
        self.frozen=self.journal.exists()
        if not self.frozen and model.ingress(self.state):
            try:
                self.edge.plan(self.state,self.state)
            except (ValueError,OSError,subprocess.SubprocessError):
                self.frozen=True
        try:
            self.caddy.start(model.empty_state() if self.frozen else self.state)
        except Exception:
            self.caddy.close()
            raise

    @property
    def auth(self):
        return _credentials(self.password)[0]

    def preview(self, form):
        if self.frozen:
            raise ValueError("Een eerdere wijziging is niet afgerond. Herstel via de lokale beheerhandleiding.")
        if form.get("revision")!=str(self.state["revision"]):
            raise ValueError("De configuratie is intussen gewijzigd. Vernieuw de pagina.")
        if form.get("action")=="rollback":
            try:
                new=json.loads(runtime.private_read(self.rollback))
            except FileNotFoundError:
                raise ValueError("Er is nog geen eerdere versie beschikbaar.") from None
            new["revision"]=self.state["revision"]+1
        else:
            new=model.propose(self.state,form)
        if all(new[key]==self.state[key] for key in ("routes","domains")):
            raise ValueError("Er is niets veranderd.")
        oldconf,newconf=self.caddy.config(self.state),self.caddy.config(new)
        self.caddy.check(newconf)
        self.edge.plan(self.state,new)
        before={r["id"]:r for r in self.state["routes"]}
        changed=[r for r in new["routes"] if before.get(r["id"])!=r]
        removed=len(set(before)-{r["id"] for r in new["routes"]})
        public=any(r["access"] in ("funnel","public") for r in changed)
        notes=["Caddy heeft dit voorstel gevalideerd. Er is nog niets toegepast.",
               "Bij toepassen wijzigt alleen de Caddy die door Laddy wordt beheerd."]
        if public: notes.append("Deze wijziging kan een dienst publiek bereikbaar maken. Controleer ook de toegang in de doelapp.")
        if any(r["access"] in ("tailnet","funnel") for r in changed):
            notes.append("Tailscale gebruikt de eigen .ts.net-naam. Dit registreert geen zelfgekozen domein.")
        if any(r.get("tls")=="internal" for r in changed):
            notes.append("Voor een intern certificaat moeten clients jouw eigen Caddy-CA vertrouwen.")
        if any(r.get("tls")=="automatic" for r in changed):
            notes.append("Publieke certificaten vereisen werkende DNS en routering naar de ingestelde poorten.")
        if new["domains"]!=self.state["domains"]:
            notes.append("Domeingegevens veranderen alleen in Laddy. DNS en registratie worden niet gekocht of aangepast.")
        public_plan={"token":secrets.token_urlsafe(26),"title":"Controleer wijziging",
                     "summary":[f"{len(changed)} route(s) nieuw of gewijzigd, {removed} verwijderd.",
                                f"{len(new['domains'])} domein(en) in het register."],
                     "notes":notes,"public":public,"diff":runtime.show_diff(self.state,new)}
        self.plan=(public_plan,new,newconf,oldconf,time.monotonic()+300)
        return public_plan

    def apply(self, token, acknowledge):
        if self.frozen or not self.plan or not hmac.compare_digest(token,self.plan[0]["token"]):
            raise ValueError("Dit voorstel is vervallen. Maak een nieuw voorstel.")
        plan,new,newconf,oldconf,deadline=self.plan
        if time.monotonic()>deadline or new["revision"]!=self.state["revision"]+1:
            self.plan=None
            raise ValueError("Dit voorstel is vervallen. Maak een nieuw voorstel.")
        if plan["public"] and not acknowledge:
            raise ValueError("Bevestig eerst expliciet dat de route publiek wordt.")
        take_out,put_in=self.edge.plan(self.state,new)
        runtime.atomic_write(self.journal,runtime.encoded({"old":self.state,"candidate":new}))
        self.plan=None
        try:
            for route in take_out:
                self.edge.change(route,False)
            self.caddy.apply(newconf)
            for route in put_in:
                self.edge.change(route,True)
            runtime.atomic_write(self.rollback,runtime.encoded(self.state))
            runtime.atomic_write(self.state_file,runtime.encoded(new))
        except Exception as exc:
            try:
                for route in reversed(put_in):
                    snapshot=self.edge.snapshot()
                    if edge.owned(snapshot,route):
                        self.edge.change(route,False)
                self.caddy.apply(oldconf)
                for route in reversed(take_out):
                    if not edge.owned(self.edge.snapshot(),route):
                        self.edge.change(route,True)
                runtime.atomic_write(self.state_file,runtime.encoded(self.state))
                self.journal.unlink()
            except Exception:
                self.frozen=True
                self.caddy.close()
                raise ValueError("Herstel kon niet worden bevestigd. Laddy heeft de eigen Caddy gestopt en bewaart de herstelgegevens.") from None
            raise ValueError("Wijziging niet toegepast; de vorige configuratie is hersteld.") from exc
        self.state=new
        self.journal.unlink()


def respond_class(control, port, serve_trust=None):
    host=f"127.0.0.1:{port}"
    localhost_origin="http://"+host

    browser = browser_auth.BrowserAuth()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass

        def setup(self):
            super().setup()
            self.connection.settimeout(8)

        def reply(self,code,body,kind="text/html; charset=utf-8",auth=False,headers=None):
            raw=body.encode() if isinstance(body,str) else body
            self.send_response(code)
            self.send_header("Content-Type",kind)
            self.send_header("Content-Length",str(len(raw)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            # A no-referrer document can cause a normal form navigation to
            # send Origin: null. Keep strict POST Origin checks, but allow
            # browsers to identify this origin, without cross-origin referrers.
            self.send_header("Referrer-Policy","same-origin")
            self.send_header("Content-Security-Policy","default-src 'none'; style-src 'unsafe-inline'; img-src 'self'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'")
            for k,v in (headers or {}).items():self.send_header(k,v)
            if auth: self.send_header("WWW-Authenticate",'Basic realm="Laddy beheer", charset="UTF-8"')
            self.end_headers()
            self.wfile.write(raw)

        def language(self):
            raw=self.headers.get("Cookie","")
            if len(raw)<2200:
                try:
                    jar=SimpleCookie(raw)
                    if "laddy_lang" in jar and jar["laddy_lang"].value in ("nl","en"):return jar["laddy_lang"].value
                except Exception:pass
            for field in self.headers.get("Accept-Language","").split(",")[:12]:
                base=field.split(";",1)[0].strip().lower().split("-",1)[0]
                if base in ("nl","en"):return base
            return "en"

        def tr(self,s,error=False):
            if self.language()=="nl":return s
            return WEB_EN.get(s,"The change was not accepted. Check the form and current setup." if error else s)

        def check_ingress(self):
            self.request_origin=None
            if (self.client_address[0]=="127.0.0.1" and self.headers.get_all(_FUNNEL_HEADER) is None):
                if (self.headers.get_all("Host")==[host] and
                        not any(self.headers.get_all(k) is not None for k in _FORWARDED_HEADERS)):
                    self.request_origin=localhost_origin
                elif serve_trust:
                    self.request_origin=serve_trust.request_origin(self.headers)
            if self.request_origin is None:
                self.reply(403,self.tr("Deze beheerinterface is niet beschikbaar vanaf deze verbinding."),"text/plain; charset=utf-8")
                return False
            return True

        def authenticate(self):
            self.ticket = None
            self.csrf = control.csrf
            private = self.request_origin != localhost_origin
            values = self.headers.get_all("Authorization")
            try:
                self.expected, self.generation = _credentials(control.password)
            except (ValueError, OSError):
                self.reply(401, self.tr("Laddy-beheerlogin vereist."), auth=not private)
                return False
            if values is not None or not private:
                if values and len(values) == 1 and hmac.compare_digest(values[0].encode(), self.expected):
                    return True
                self.reply(401, self.tr("Laddy-beheerlogin vereist."), auth=not private)
                return False
            self.token = browser_auth.cookie_token(self.headers)
            self.ticket = browser.lookup(self.token, self.request_origin, self.generation)
            if self.ticket:
                self.csrf = self.ticket.csrf
                if self.ticket.generation is not None or (self.path == "/login" and self.command == "POST"):
                    return True
            if self.command == "POST" and self.path == "/login":
                if self.headers.get_all("Origin") == [self.request_origin]:
                    self.signin(400)
                else:
                    self.reply(403, self.tr("Ongeldige herkomst."))
            elif self.command == "GET" and urlsplit(self.path).path in ("/", "/login"):
                self.signin()
            else:
                self.reply(401, self.tr("Laddy-beheerlogin vereist."))
            return False

        def signin(self, code=200):
            headers = {}
            if self.ticket is None:
                token, self.ticket = browser.begin(self.request_origin)
                headers["Set-Cookie"] = browser_auth.cookie_header(token, browser_auth.FORM_AGE)
            self.reply(code, ui.signin(self.language(), self.ticket.csrf, code), headers=headers)

        def page(self, name="overview", notice="", preview=None, code=200):
            try:
                items=discovery.discover() if name in ("overview","routes","discovery") else {}
            except Exception:
                items={}
            state=dict(control.state,rollback_available=control.rollback.exists(),
                       proxy_port=control.caddy.port,management_readonly=control.frozen)
            if name=="certificates":
                state["certificates"]=runtime.certificate_status(control.caddy,control.state,paused=control.frozen)
            if control.frozen:
                notice="Beheer is gepauzeerd: controleer herstelgegevens of afwijkende Tailscale-ingangen."
            lang=self.language()
            if preview and lang=="en":
                preview=dict(preview,title=self.tr(preview["title"]),
                                  notes=[self.tr(x) for x in preview["notes"]],
                                  summary=[x.replace('route(s) nieuw of gewijzigd,','route(s) added or changed,').replace('verwijderd.','removed.').replace('domein(en) in het register.','domain(s) in the registry.') for x in preview["summary"]],
                                  diff=preview["diff"].replace('--- Actief','--- Active').replace('+++ Voorstel','+++ Proposal'))
            self.reply(code,ui.render(state,items,self.csrf,notice=self.tr(notice,error=code>=400),preview=preview,page=name,lang=lang,has_session=self.ticket is not None))

        def do_GET(self):
            if not self.check_ingress() or not self.authenticate(): return
            u=urlsplit(self.path)
            if u.path == "/login" and self.ticket:
                return self.signin()
            if u.path=="/icon.png":
                path=Path(__file__).with_name("static")/"laddy-icon.png"
                try:
                    return self.reply(200,path.read_bytes(),"image/png")
                except FileNotFoundError:
                    return self.reply(404,self.tr("Geen icoon."),"text/plain; charset=utf-8")
            if u.path!="/":
                return self.reply(404,self.tr("Pagina niet gevonden."),"text/plain; charset=utf-8")
            p=parse_qs(u.query).get("page",["overview"])[0]
            if p not in ("overview","routes","domains","discovery","certificates","settings"): p="overview"
            self.page(p)

        def do_POST(self):
            if not self.check_ingress() or not self.authenticate(): return
            paths = ("/preview", "/apply", "/language")
            if self.ticket:
                paths += ("/login", "/logout")
            if self.path not in paths or self.headers.get_all("Origin")!=[self.request_origin]:
                return self.reply(403,self.tr("Ongeldige herkomst."),"text/plain; charset=utf-8")
            try:
                if self.headers.get("Transfer-Encoding") or self.headers.get_content_type()!="application/x-www-form-urlencoded":
                    raise ValueError()
                size=self.headers.get_all("Content-Length") or []
                if len(size)!=1 or not 0<int(size[0])<=6000: raise ValueError()
                raw=parse_qs(self.rfile.read(int(size[0])).decode("utf-8"),strict_parsing=True,
                             keep_blank_values=True,max_num_fields=16,errors="strict")
                if any(len(value)!=1 for value in raw.values()): raise ValueError()
                form={key:value[0] for key,value in raw.items()}
                if not hmac.compare_digest(form.pop("csrf","").encode(),self.csrf.encode()): raise ValueError()
            except (ValueError,OSError):
                return self.reply(400,self.tr("Ongeldig of verlopen formulier."),"text/plain; charset=utf-8")
            if self.path == "/login":
                if set(form) != {"username", "password"}:
                    return self.reply(400, self.tr("Ongeldig of verlopen formulier."))
                supplied = b"Basic " + base64.b64encode((form["username"] + ":" + form["password"]).encode())
                device = _device_address(self.headers["X-Forwarded-For"])
                code, token = browser.login(self.token, self.ticket, device, supplied, self.expected, self.generation)
                if code in (401, 429):
                    return self.signin(code)
                if code != 303:
                    return self.reply(code, self.tr("Ongeldig of verlopen formulier."))
                return self.reply(303, b"", headers={"Location": "/",
                    "Set-Cookie": browser_auth.cookie_header(token, browser_auth.SESSION_AGE)})
            if self.path == "/logout":
                if form:
                    return self.reply(400, self.tr("Ongeldig of verlopen formulier."))
                browser.logout(self.token)
                return self.reply(303, b"", headers={"Location": "/", "Set-Cookie": browser_auth.cookie_header("", 0)})
            if self.path=="/language":
                if set(form)!={"lang"} or form["lang"] not in ("nl","en"):
                    return self.reply(400,self.tr("Ongeldig of verlopen formulier."),"text/plain; charset=utf-8")
                secure="; Secure" if self.request_origin.startswith("https:") else ""
                return self.reply(303,b"","text/plain",headers={"Location":"/?page=settings",
                        "Set-Cookie":f"laddy_lang={form['lang']}; Path=/; Max-Age=31536000; SameSite=Strict"+secure})
            p="domains" if form.get("action","").endswith("domain") else "routes"
            with control.lock:
                try:
                    if self.path=="/preview":
                        data=control.preview(form)
                        return self.page(p,preview=data)
                    if set(form)-{"token","ack_public"}:
                        raise ValueError("Onbekende invoer.")
                    token=form.get("token","")
                    if not re.fullmatch(r"[A-Za-z0-9_-]{35}",token):
                        raise ValueError("Ongeldig voorstel.")
                    control.apply(token,form.get("ack_public")=="yes")
                    return self.page("overview","De gecontroleerde wijziging is toegepast.")
                except (ValueError,OSError,TimeoutError, subprocess.SubprocessError) as exc:
                    msg=str(exc) if isinstance(exc,ValueError) else "De controle of dienst is niet beschikbaar. Er is geen wijziging bevestigd."
                    return self.page(p,msg,code=409)
    return Handler


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    if argv and argv[0] in ("reset-password","set-username"):
        return _credential_cli(argv[0],argv[1:])
    parser=argparse.ArgumentParser(description="Laddy the Caddy, Linux routebeheer",
                                   epilog="Aanmeldgegevens: laddy reset-password [--data MAP] of laddy set-username NAAM [--data MAP].")
    parser.add_argument("--version",action="version",version=f"Laddy {DISPLAY_VERSION}")
    parser.add_argument("--data",type=Path,default=Path.home()/".local/state/laddy")
    parser.add_argument("--port",type=int,default=8877,help="Local administrative UI port")
    parser.add_argument("--proxy-port",type=int,default=8780,help="Local Caddy HTTP port; plus one for local HTTPS")
    parser.add_argument("--caddy",default="caddy")
    parser.add_argument("--tailscale",nargs="?",const="tailscale",help="Opt in to managed Tailscale publication")
    parser.add_argument("--public-https-port",type=int,help="Opt in to direct HTTPS on this port, all interfaces")
    parser.add_argument("--public-http-port",type=int,help="Matching HTTP port, all interfaces")
    parser.add_argument("--trusted-serve-host",action="append",help="Exact HTTPS Host of a verified private loopback-facing ingress (repeatable); never Funnel")
    parser.add_argument("--trusted-device-file",type=Path,help="Owner-only 0600 file of allowed Tailscale device addresses")
    a=parser.parse_args(argv)
    if (a.trusted_serve_host is None) != (a.trusted_device_file is None):
        parser.error("Stel --trusted-serve-host en --trusted-device-file samen in.")
    try:
        serve_trust=(PrivateIngresses(a.trusted_serve_host,a.trusted_device_file)
                     if a.trusted_serve_host is not None else None)
    except (ValueError,OSError) as exc:
        parser.error(f"Ongeldige Tailscale Serve-instellingen: {exc}")
    plist=[a.port,a.proxy_port,a.proxy_port+1]+[p for p in (a.public_https_port,a.public_http_port) if p is not None]
    if min(plist)<1024 or max(plist)>65535 or len(set(plist))!=len(plist) or bool(a.public_https_port)!=bool(a.public_http_port):
        parser.error("Poorten moeten uniek zijn, vanaf 1024, ook beide publieke poorten wanneer geactiveerd.")
    os.umask(0o077)
    def stop(signum, frame): raise KeyboardInterrupt
    signal.signal(signal.SIGTERM,stop)
    controller=None
    try:
        # Bind the management port before starting Caddy, to avoid side effects
        # on startup when another instance is already listening there.
        with ThreadingHTTPServer(("127.0.0.1",a.port),BaseHTTPRequestHandler) as server:
            controller=Control(a.data.absolute(),a.caddy,a.proxy_port,a.port,a.tailscale,a.public_https_port,a.public_http_port)
            server.RequestHandlerClass=respond_class(controller,a.port,serve_trust)
            username = _read_username(controller.password.with_name(_USERNAME_NAME))
            print(f"Laddy: http://127.0.0.1:{a.port} · gebruiker {username} · wachtwoordbestand {controller.password}",flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    except (ValueError,OSError) as exc:
        sys.exit(f"Laddy kon niet starten: {exc}")
    finally:
        if controller: controller.caddy.close()
