"""Read-only local ingress discovery; never probes discovered destinations."""
import ipaddress
import json
import re
import shutil
import subprocess
from urllib.parse import urlsplit

SYSTEM_PATH = "/usr/local/bin:/usr/local/sbin:/usr/bin:/usr/sbin:/bin:/sbin"
MAX_OUTPUT = 2_000_000
TIMEOUT = 2.5
PROXIES = {
    "caddy": ("caddy",), "tailscale": ("tailscale", "tailscaled"),
    "nginx": ("nginx",), "apache": ("apache2", "httpd"),
    "traefik": ("traefik",), "haproxy": ("haproxy",),
    "envoy": ("envoy",), "lighttpd": ("lighttpd",),
    "cloudflared": ("cloudflared",),
}
HOSTNAME = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?\Z")
SERVICE_NAME = re.compile(r"svc:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z")
COMMON_PATH_SEGMENTS = frozenset({"api", "app", "auth", "callback", "docs", "garmin", "health",
                                  "healthz", "mcp", "oauth", "oauth2", "status", "webhook", "ws"})


def _mapping(value):
    return value if isinstance(value, dict) else {}


def _get(doc, *keys):
    for k in keys:
        if k in doc:
            return doc[k]
    return None


def _binary(name):
    return shutil.which(name, path=SYSTEM_PATH)


def _run(executable, *args):
    """Call only absolute binaries with caller-owned fixed read arguments."""
    if not executable:
        return "unavailable", ""
    try:
        p = subprocess.run([executable, *args], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=TIMEOUT, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return "inaccessible", ""
    if p.returncode:
        # Distinguish CLI support from reachability/permissions; never display stderr.
        err = p.stderr[:3000].lower()
        unsupported = (b"unknown subcommand", b"no such subcommand", b"unknown command",
                       b"unknown flag", b"flag provided but not defined",
                       b"invalid subcommand")
        return ("unsupported" if any(mark in err for mark in unsupported) else "inaccessible"), ""
    if len(p.stdout) > MAX_OUTPUT:
        return "inaccessible", ""
    return "available", p.stdout.decode("utf-8", "replace")


def _json_command(executable, *args):
    state, data = _run(executable, *args)
    if state != "available":
        return state, {}
    try:
        doc = json.loads(data)
    except (ValueError, RecursionError):
        return "inaccessible", {}
    if doc is None:  # no Serve configuration is expressed as null by some releases
        return "available", {}
    return ("available", doc) if isinstance(doc, dict) else ("inaccessible", {})


def _port(raw):
    if not isinstance(raw, (str, int)) or not re.fullmatch(r"[0-9]{1,5}", str(raw)):
        return None
    n = int(raw)
    return n if 1 <= n <= 65535 else None


def _address(raw, *, listener=False):
    if not isinstance(raw, str) or not raw or len(raw) > 90:
        return None
    # Some ss versions print %interface next to the bound address.
    ip, sep, zone = raw.partition("%")
    if sep and (not listener or not re.fullmatch(r"[A-Za-z0-9_.-]{1,20}", zone)):
        return None
    if ip == "*" and listener and not sep:
        return "*"
    try:
        parsed = str(ipaddress.ip_address(ip))
        return parsed + (sep + zone if sep else "")
    except ValueError:
        return None if listener or sep or not HOSTNAME.fullmatch(ip) else ip.lower().rstrip(".")


def _endpoint(raw, *, listener=False):
    if not isinstance(raw, str) or len(raw) > 280 or ":" not in raw:
        return None
    if raw.startswith("["):
        m = re.fullmatch(r"\[([^]]+)\]:(\d{1,5})", raw)
        if not m:
            return None
        host, port = m.groups()
    else:
        host, port = raw.rsplit(":", 1)
    addr, port = _address(host, listener=listener), _port(port)
    return (addr, port) if addr and port else None


def _display_host(addr):
    return f"[{addr}]" if ":" in addr else addr


def parse_listeners(output):
    """Project ss output to typed socket data. Never retain PID or arguments."""
    rows = []
    for line in output.splitlines()[:4096]:
        parts = line.split(maxsplit=6)
        if len(parts) < 6 or (parts[0],parts[1]) not in {("tcp","LISTEN"),("udp","UNCONN")}:
            continue
        endpoint = _endpoint(parts[4], listener=True)
        if not endpoint:
            continue
        addr, port = endpoint
        owners = re.findall(r'\("([A-Za-z0-9_.-]{1,32})",pid=', parts[6] if len(parts) > 6 else "")
        rows.append({"bind": addr, "port": port, "protocol": parts[0],
                     "process": ", ".join(sorted(set(owners))) or None})
    return sorted({tuple(r.values()):r for r in rows}.values(),
                  key=lambda r:(r["port"],r["protocol"],r["bind"],r["process"] or ""))


def _unit_states(output):
    states = {}
    weight = {"failed":5,"active":4,"activating":3,"deactivating":2,"inactive":1}
    for line in output.splitlines()[:1024]:
        tokens = line.strip().lstrip("●").split()
        if len(tokens) < 4:
            continue
        unit, _, state = tokens[:3]
        if state not in weight:
            continue
        for key, names in PROXIES.items():
            if any(re.fullmatch(re.escape(n)+r"(?:[-@][A-Za-z0-9_.@-]+)?\.service",unit) for n in names):
                previous = states.get(key)
                if weight[state] > weight.get(previous, 0):
                    states[key] = state
    return states


def _tool_inventory(listeners):
    patterns = [f"{n}*.service" for aliases in PROXIES.values() for n in aliases]
    unit_state, data = _run(_binary("systemctl"), "list-units", "--type=service", "--all", "--plain",
                            "--no-legend", "--no-pager", *patterns)
    states = _unit_states(data) if unit_state == "available" else {}
    processes = {n for r in listeners for n in (r["process"] or "").split(", ")}
    out = {}
    for key, names in PROXIES.items():
        binary = any(_binary(n) for n in names)
        running = bool(processes.intersection(names))
        state = states.get(key)
        out[key] = {"available": binary or bool(state) or running,
                    "state": state or ("listening" if running else "installed" if binary else "unavailable"),
                    "unit_source": unit_state}
    return out


def _path(raw):
    """Keep structural routing scope, not possible bearer values in paths."""
    if raw == "/":
        return "/"
    if not isinstance(raw, str) or not raw.startswith("/") or len(raw) > 512:
        return "[redacted]"
    return "/".join(segment if segment in ("","*") or segment in COMMON_PATH_SEGMENTS
                    else "[redacted]" for segment in raw.split("/"))


def _target(raw):
    if not isinstance(raw, str) or not raw or len(raw) > 4096 or any(c in raw for c in "\r\n\t"):
        return "[redacted]"
    if raw == "TUN":
        return "TUN"
    if raw.startswith("unix:"):
        return "unix:[redacted]"
    if "://" not in raw:
        endpoint = _endpoint(raw)
        return f"{_display_host(endpoint[0])}:{endpoint[1]}" if endpoint else "[redacted]"
    try:
        parsed = urlsplit(raw)
        if parsed.scheme not in {"http","https","https+insecure","tcp","tls","tls-terminated-tcp"}:
            return "[redacted]"
        host = _address(parsed.hostname)
        if not host or (parsed.port is not None and not _port(parsed.port)):
            return "[redacted]"
        dest = f"{parsed.scheme}://{_display_host(host)}"
        return dest + (f":{parsed.port}" if parsed.port else "") + (_path(parsed.path) if parsed.path else "")
    except (ValueError, TypeError):
        return "[redacted]"


def _handler(handler):
    if "Proxy" in handler:
        return "proxy", _target(handler["Proxy"])
    if "Path" in handler:
        return "file", "[local path redacted]"
    if "Text" in handler:
        return "text", "[response content redacted]"
    return "unknown", "[redacted]"


def _routing_rows(doc, extra_funnel=None, *, include_foreground=True):
    raw_funnel = {**_mapping(doc.get("AllowFunnel")), **(extra_funnel or {})}
    public = {e for k,v in raw_funnel.items() if v is True and (e:=_endpoint(k))}
    tcp = _mapping(doc.get("TCP"))
    rows = []
    for key, route in _mapping(doc.get("Web")).items():
        endpoint = _endpoint(key)
        if not endpoint:
            continue
        host, port = endpoint
        proto = "https" if _mapping(tcp.get(str(port))).get("HTTPS") is True else "http" if _mapping(tcp.get(str(port))).get("HTTP") is True else "web"
        for path, h in _mapping(_mapping(route).get("Handlers")).items():
            kind, target = _handler(_mapping(h))
            rows.append({"host":host,"port":port,"protocol":proto,"path":_path(path),
                         "target":target,"kind":kind,"scope":"public" if endpoint in public else "tailnet"})
    for key, listener in tcp.items():
        n = _port(key)
        listener = _mapping(listener)
        if not n or "TCPForward" not in listener:
            continue
        public_hosts = [host for host, p in public if p == n]
        tls_host = _address(listener.get("TerminateTLS"))
        for host in sorted(public_hosts) or [tls_host]:
            rows.append({"host":host or "", "port":n,"protocol":"tls-terminated-tcp" if tls_host else "tcp",
                         "path":"","target":_target(listener["TCPForward"]),"kind":"forward",
                         "scope":"public" if public_hosts else "tailnet"})
    # Preserve exposure enabled with no handler in the local response, rather than invent a route.
    for host,n in public:
        if not any(r["host"]==host and r["port"]==n and r["scope"]=="public" for r in rows):
            rows.append({"host":host,"port":n,"protocol":"unknown","path":"","target":"",
                         "kind":"unresolved","scope":"public"})
    if include_foreground:
        # A foreground Serve session nests a ServeConfig under an opaque session ID.
        # Project its routes without exposing that session ID or descending arbitrary trees.
        for child in list(_mapping(doc.get("Foreground")).values())[:128]:
            rows.extend(_routing_rows(_mapping(child),include_foreground=False))
    present = {(r["host"],r["port"]) for r in rows if r["kind"]!="unresolved" and r["scope"]=="public"}
    rows = [r for r in rows if r["kind"]!="unresolved" or (r["host"],r["port"]) not in present]
    unique = {tuple(r.values()):r for r in rows}
    return sorted(unique.values(),key=lambda r:(r["port"],r["host"],r["path"],r["target"]))


def _advertised(status_doc):
    self_node = _mapping(status_doc.get("Self"))
    cap = _get(_mapping(self_node.get("CapMap")), "service-host", "https://tailscale.com/cap/service-host")
    cap = cap if isinstance(cap,list) else [cap]
    return {name for doc in cap for name in _mapping(doc) if SERVICE_NAME.fullmatch(name)}


def _service_rows(cfg, node_cfg, status_doc):
    native = _mapping(_get(cfg,"services","Services"))
    fallback = _mapping(_get(node_cfg,"Services","services"))
    got_advertised = _advertised(status_doc)
    out = []
    for name in sorted(set(native) | set(fallback) | got_advertised):
        if not SERVICE_NAME.fullmatch(name):
            continue
        detail = _mapping(native.get(name))
        endpoints = []
        for source,target in _mapping(_get(detail,"endpoints","Endpoints")).items():
            if source == "*" and target == "TUN":
                endpoints.append({"protocol":"tun","port":None,"target":"TUN","kind":"tunnel"})
                continue
            m = re.fullmatch(r"(tcp|udp):(\d{1,5})(?:-(\d{1,5}))?", source)
            if not m or not (port := _port(m[2])):
                continue
            finish = _port(m[3]) if m[3] else None
            if m[3] and (not finish or finish < port):
                continue
            ep = {"protocol":m[1], "port":port, "target":_target(target), "kind":"forward"}
            if finish:
                ep["port_end"] = finish
            endpoints.append(ep)
        if not endpoints:
            endpoints = _routing_rows(_mapping(fallback.get(name)))
        flag = _get(detail,"advertised","Advertised")
        if not isinstance(flag,bool):
            flag = True if name in native or name in got_advertised else None
        out.append({"name":name,"advertised":flag,"endpoints":endpoints})
    return out


def _discovery_tailscale(path):
    if not path:
        return {"available":False,"state":"unavailable","serve_state":"unavailable","funnel_state":"unavailable",
                "services_state":"unavailable","serve":[],"funnel":[],"services":[]}
    node_state, node = _json_command(path,"status","--json","--peers=false")
    raw_state, raw = _json_command(path,"serve","status","--json")
    public_state, public = _json_command(path,"funnel","status","--json")
    config_state, services = _json_command(path,"serve","get-config","--all")
    # Both local status views are projections of the same ServeConfig on supported versions.
    effective = raw if raw_state == "available" else public
    rows = _routing_rows(effective, _mapping(public.get("AllowFunnel"))) if "available" in (raw_state,public_state) else []
    serve_rows = [r for r in rows if r["scope"]=="tailnet"]
    funnel_rows = [r for r in rows if r["scope"]=="public"]
    service_rows = _service_rows(services,effective,node)
    states = {"Running":"active","Stopped":"inactive","NeedsLogin":"not_logged_in","NeedsMachineAuth":"needs_auth",
              "Starting":"activating","NoState":"unconfigured"}
    version = node.get("Version")
    version = version if isinstance(version,str) and re.fullmatch(r"[A-Za-z0-9.+-]{1,80}",version) else None
    def availability(source, entries, fallback=None):
        if entries:
            return "configured"
        if source == "available":
            return "unconfigured"
        return fallback or source
    result = {"available":True,
              "state":states.get(node.get("BackendState"),"unknown") if node_state == "available" else node_state,
              "serve_state":availability(raw_state,serve_rows),
              "funnel_state":availability(public_state,funnel_rows),
              "services_state":availability(config_state,service_rows),
              "serve":serve_rows,"funnel":funnel_rows,"services":service_rows}
    if version:
        result["version"] = version
    return result


def discover():
    """Return sanitized, current local observations; empty lists are not error states."""
    listener_state, raw = _run(_binary("ss"),"-H","-ltnup")
    listeners = parse_listeners(raw) if listener_state == "available" else []
    tools = _tool_inventory(listeners)
    ts = _discovery_tailscale(_binary("tailscale"))
    if ts["available"]:
        tools["tailscale"].update({k:ts[k] for k in ("state","version") if k in ts})
    return {"tools":tools,"listeners":listeners,"listeners_state":listener_state,"tailscale":ts}
