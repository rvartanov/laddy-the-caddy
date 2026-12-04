"""Opt-in publication to free or previously owned Tailscale device ports."""
import json
from pathlib import Path
import re
import shutil
import subprocess

from . import model


def target(route):
    return f"http://127.0.0.1:{route['backend_port']}"


def ports(node):
    """Report engaged listener ports without printing raw or arbitrary values."""
    out=set()
    if not isinstance(node, dict):
        return out
    for key in ("TCP","Web","AllowFunnel"):
        inner = node.get(key)
        if isinstance(inner,dict):
            for name in inner:
                value=name if key=="TCP" else name.rsplit(":",1)[-1]
                if re.fullmatch(r"[0-9]{1,5}",value):
                    out.add(int(value))
    for key in ("Foreground","Services"):
        scopes=node.get(key,{})
        if isinstance(scopes,dict):
            for scope in scopes.values():
                out.update(ports(scope))
    return out


def owned(doc, route):
    key = str(route["edge_port"])
    tcp = doc.get("TCP", {}).get(key)
    matches = [(host, web) for host,web in doc.get("Web",{}).items() if host.endswith(":"+key)]
    if not isinstance(tcp,dict) or tcp.get("HTTPS") is not True or len(matches)!=1:
        return False
    host, web = matches[0]
    handlers = web.get("Handlers") if isinstance(web,dict) else None
    if not isinstance(handlers,dict) or list(handlers)!=["/"] or handlers["/"] != {"Proxy":target(route)}:
        return False
    return (doc.get("AllowFunnel",{}).get(host) is True) == (route["access"]=="funnel")


class Edge:
    def __init__(self, binary=None):
        self.binary = str(Path(shutil.which(binary) or binary).resolve()) if binary else None

    def run(self, args):
        if not self.binary:
            raise ValueError("Tailscale publiceren staat uit. Start Laddy met --tailscale nadat je dit hebt ingericht.")
        result=subprocess.run([self.binary,*args],stdin=subprocess.DEVNULL,
                              capture_output=True,timeout=12)
        if result.returncode or len(result.stdout)>1_000_000:
            raise OSError("Tailscale heeft het voorstel niet bevestigd. Controleer aanmelding en bevoegdheden.")
        return result.stdout

    def snapshot(self):
        doc=json.loads(self.run(["serve","status","--json"]))
        if doc is None: return {}
        if not isinstance(doc,dict) or any(
            key in doc and doc[key] is not None and not isinstance(doc[key],dict)
            for key in ("TCP","Web","AllowFunnel","Foreground","Services")
        ):
            raise ValueError("Tailscale-status heeft een onbekende vorm.")
        return {key: value for key,value in doc.items() if value is not None}

    def hostname(self):
        info=json.loads(self.run(["status","--json","--peers=false"]))
        if not isinstance(info,dict) or info.get("BackendState")!="Running":
            raise ValueError("Tailscale draait niet of is nog niet aangemeld.")
        me=info.get("Self")
        name=me.get("DNSName") if isinstance(me,dict) else None
        if not isinstance(name,str) or not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,253}\.ts\.net\.?",name.lower()):
            raise ValueError("De .ts.net-hostnaam van deze machine kon niet worden vastgesteld.")
        return name.rstrip(".").lower()

    def plan(self, old, new):
        a={r["edge_port"]:r for r in model.ingress(old)}
        b={r["edge_port"]:r for r in model.ingress(new)}
        remove=[a[n] for n in a if n not in b or a[n]["access"]!=b[n]["access"]]
        add=[b[n] for n in b if n not in a or a[n]["access"]!=b[n]["access"]]
        if a or b:
            hostname=self.hostname() if b else None
            if b and any(r["domain"]!=hostname for r in b.values()):
                raise ValueError("Gebruik bij Serve of Funnel de eigen .ts.net-hostnaam van deze machine.")
            current=self.snapshot()
            if any(not owned(current,r) for r in a.values()):
                raise ValueError("Een Tailscale-ingang is buiten Laddy gewijzigd. Er wordt niets overschreven.")
            if any(r["edge_port"] not in a and r["edge_port"] in ports(current) for r in add):
                raise ValueError("Tailscale gebruikt een gekozen poort al. Laddy neemt die niet over.")
        return remove,add

    def change(self, route, on):
        mode="funnel" if route["access"]=="funnel" else "serve"
        flag=f"--https={route['edge_port']}"
        current=self.snapshot()
        seen=route["edge_port"] in ports(current)
        if on:
            if seen:
                raise ValueError("Tailscale-poort werd intussen in gebruik genomen.")
            self.run([mode,"--bg",flag,target(route)])
            if not owned(self.snapshot(),route):
                raise OSError("De nieuwe Tailscale-ingang kon niet worden bevestigd.")
        else:
            if not seen:
                return
            if not owned(current,route):
                raise ValueError("Onbekende ingang wordt niet verwijderd.")
            self.run([mode,flag,"off"])
            if route["edge_port"] in ports(self.snapshot()):
                raise OSError("Tailscale rapporteert de poort nog als actief.")
