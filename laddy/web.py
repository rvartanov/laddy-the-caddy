"""Loopback management of Laddy's own HTTP/TLS routes, never system Caddy."""
import argparse
import base64
import fcntl
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import signal
import sys
import subprocess
import threading
import time
from urllib.parse import parse_qs, urlsplit

from . import discovery, edge, model, runtime, ui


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
        self.password=directory/"web-password"
        if not self.password.exists():
            runtime.atomic_write(self.password,(secrets.token_urlsafe(27)+"\n").encode())
        self.auth=b"Basic "+base64.b64encode(b"laddy:"+runtime.private_read(self.password).strip())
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


def respond_class(control, port):
    host=f"127.0.0.1:{port}"
    origin="http://"+host

    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass

        def setup(self):
            super().setup()
            self.connection.settimeout(8)

        def reply(self,code,body,kind="text/html; charset=utf-8",auth=False):
            raw=body.encode() if isinstance(body,str) else body
            self.send_response(code)
            self.send_header("Content-Type",kind)
            self.send_header("Content-Length",str(len(raw)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("Content-Security-Policy","default-src 'none'; style-src 'unsafe-inline'; img-src 'self'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'")
            if auth: self.send_header("WWW-Authenticate",'Basic realm="Laddy beheer", charset="UTF-8"')
            self.end_headers()
            self.wfile.write(raw)

        def authorized(self):
            if self.headers.get_all("Host")!=[host] or self.client_address[0]!="127.0.0.1":
                self.reply(403,"Gebruik http://"+host+" vanaf deze machine.","text/plain; charset=utf-8")
                return False
            values=self.headers.get_all("Authorization") or []
            if len(values)!=1 or not hmac.compare_digest(values[0].encode(),control.auth):
                self.reply(401,"Laddy-beheerlogin vereist.","text/plain; charset=utf-8",auth=True)
                return False
            return True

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
            self.reply(code,ui.render(state,items,control.csrf,notice=notice,preview=preview,page=name))

        def do_GET(self):
            if not self.authorized(): return
            u=urlsplit(self.path)
            if u.path=="/icon.png":
                path=Path(__file__).with_name("static")/"laddy-icon.png"
                try:
                    return self.reply(200,path.read_bytes(),"image/png")
                except FileNotFoundError:
                    return self.reply(404,"Geen icoon.","text/plain; charset=utf-8")
            if u.path!="/":
                return self.reply(404,"Pagina niet gevonden.","text/plain; charset=utf-8")
            p=parse_qs(u.query).get("page",["overview"])[0]
            if p not in ("overview","routes","domains","discovery","certificates"): p="overview"
            self.page(p)

        def do_POST(self):
            if not self.authorized(): return
            if self.path not in ("/preview","/apply") or self.headers.get_all("Origin")!=[origin]:
                return self.reply(403,"Ongeldige herkomst.","text/plain; charset=utf-8")
            try:
                if self.headers.get("Transfer-Encoding") or self.headers.get_content_type()!="application/x-www-form-urlencoded":
                    raise ValueError()
                size=self.headers.get_all("Content-Length") or []
                if len(size)!=1 or not 0<int(size[0])<=6000: raise ValueError()
                raw=parse_qs(self.rfile.read(int(size[0])).decode("utf-8"),strict_parsing=True,
                             keep_blank_values=True,max_num_fields=16,errors="strict")
                if any(len(value)!=1 for value in raw.values()): raise ValueError()
                form={key:value[0] for key,value in raw.items()}
                if not hmac.compare_digest(form.pop("csrf","").encode(),control.csrf.encode()): raise ValueError()
            except (ValueError,OSError):
                return self.reply(400,"Ongeldig of verlopen formulier.","text/plain; charset=utf-8")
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


def main():
    parser=argparse.ArgumentParser(description="Laddy the Caddy, Linux routebeheer")
    parser.add_argument("--data",type=Path,default=Path.home()/".local/state/laddy")
    parser.add_argument("--port",type=int,default=8877,help="Local administrative UI port")
    parser.add_argument("--proxy-port",type=int,default=8780,help="Local Caddy HTTP port; plus one for local HTTPS")
    parser.add_argument("--caddy",default="caddy")
    parser.add_argument("--tailscale",nargs="?",const="tailscale",help="Opt in to managed Tailscale publication")
    parser.add_argument("--public-https-port",type=int,help="Opt in to direct HTTPS on this port, all interfaces")
    parser.add_argument("--public-http-port",type=int,help="Matching HTTP port, all interfaces")
    a=parser.parse_args()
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
            server.RequestHandlerClass=respond_class(controller,a.port)
            print(f"Laddy: http://127.0.0.1:{a.port} · gebruiker laddy · wachtwoordbestand {controller.password}",flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    except (ValueError,OSError) as exc:
        sys.exit(f"Laddy kon niet starten: {exc}")
    finally:
        if controller: controller.caddy.close()
