"""Laddy's bilingual, server-rendered console. No scripts or external resources."""
from datetime import datetime
from functools import partial
from html import escape
from . import DISPLAY_VERSION
from .ui_strings import CATALOGS, text

# Reusable MegaVibe house colour and component values; no app-specific source assets.
DARK_ROLES = """
  color-scheme:dark;--page:#101b22;--surface:#182932;--ink:#eff5f5;--secondary:#b5c8cd;--muted:#829094;
  --line:#607982;--subtle:#223c44;--action:#73d9bd;--on-action:#102c27;--focus:#8cbaff;
  --warning:#ffd087;--warning-bg:#3e321d;--error:#ffb2ba;--error-bg:#43272e;
  --ring:rgb(255 255 255 / .10);--wash:rgb(255 255 255 / .05);--shadow-1:none;--shadow-menu:0 6px 20px rgb(0 0 0 / .4)
"""
CSS = """
:root {
  color-scheme:light;--font-body:system-ui,-apple-system,"Segoe UI",sans-serif;
  --font-mono:ui-monospace,"IBM Plex Mono",monospace;
  --type-body:16px;--type-secondary:14px;--type-small:12px;--type-h1:28px;--type-h2:20px;--type-h3:16px;
  --leading-body:1.5;--leading-h1:1.25;--leading-h2:1.35;--leading-h3:1.4;
  --space-1:4px;--space-2:8px;--space-3:12px;--space-4:16px;--space-5:24px;--space-6:32px;--space-7:48px;
  --radius-s:6px;--radius-m:8px;--radius:12px;--control:44px;--content:1200px;--measure:75ch;
  --shadow-1:0 1px 2px rgb(0 0 0 / .06);--shadow-menu:0 6px 20px rgb(0 0 0 / .12);
  --page:#f4f6f5;--surface:#ffffff;--ink:#172b35;--secondary:#48606a;--muted:#5e737c;
  --line:#748b96;--subtle:#e9f0ee;--action:#006b5b;--on-action:#ffffff;--focus:#175bc4;
  --warning:#815400;--warning-bg:#fff4d9;--error:#a32632;--error-bg:#fff0f1;
  --ring:rgb(11 11 11 / .10);--wash:rgb(11 11 11 / .04);
}
:root[data-theme="dark"] {""" + DARK_ROLES + """}
@media (prefers-color-scheme:dark) { :root:not([data-theme="light"]) {""" + DARK_ROLES + """} }
*,*::before,*::after{box-sizing:border-box}
html{scroll-padding-top:5rem}
body{margin:0;min-height:100vh;background:var(--page);color:var(--ink);font:var(--type-body)/var(--leading-body) var(--font-body);overflow-wrap:anywhere}
a{color:var(--action);text-underline-offset:3px}
:focus-visible{outline:3px solid var(--focus);outline-offset:3px}
.ds-skip{position:fixed;left:var(--space-4);top:-5rem;padding:var(--space-2) var(--space-3);background:var(--surface);z-index:30}
.ds-skip:focus{top:var(--space-3)}
.ds-top{display:flex;align-items:center;gap:var(--space-4);padding:10px max(16px,calc((100vw - var(--content)) / 2));background:var(--surface);border-bottom:1px solid var(--ring);position:sticky;top:0;z-index:10}
.ds-brand{display:inline-flex;align-items:center;gap:var(--space-2);min-height:var(--control);font-size:17px;font-weight:650;color:var(--ink);text-decoration:none;flex:none}
.ds-gear{width:var(--control);height:var(--control);display:grid;place-items:center;flex:none;border:1px solid var(--ring);border-radius:var(--radius-m);color:var(--secondary)}
.ds-gear:hover,.ds-gear[aria-current="page"]{background:var(--wash);color:var(--ink)}
.ds-field{display:grid;gap:var(--space-1);max-width:22rem}
.ds-choice{border-color:var(--ring);min-height:var(--control)}
.ds-mark{flex:none;border-radius:var(--radius-s);display:block}
.ds-nav{display:flex;align-items:center;gap:var(--space-1);flex:1;min-width:0}
.ds-nav-mobile{display:none}
.ds-nav-section,.ds-nav-list>a{display:inline-flex;align-items:center;gap:6px;min-height:var(--control);padding:6px 10px;border-radius:var(--radius-m);font:inherit;color:var(--secondary);text-decoration:none;white-space:nowrap;cursor:pointer}
.ds-nav-section:hover,.ds-nav-list>a:hover,.ds-nav-section.ds-current,.ds-current>.ds-nav-section,.ds-nav-list>a[aria-current="page"]{background:var(--wash);color:var(--ink)}
.ds-nav-section.ds-current,.ds-current>.ds-nav-section,.ds-nav-list>a[aria-current="page"]{font-weight:600}
.ds-nav-menu{position:relative}
.ds-nav-menu>summary{list-style:none}
.ds-nav-menu>summary::-webkit-details-marker,.ds-nav-menu>summary::marker{display:none;content:none}
.ds-nav-list{display:none;position:absolute;top:calc(100% + 4px);left:0;min-width:170px;padding:var(--space-1);background:var(--surface);border:1px solid var(--ring);border-radius:var(--radius);box-shadow:var(--shadow-menu);z-index:20}
.ds-nav-menu[open]>.ds-nav-list{display:grid}
.ds-main{max-width:calc(var(--content) + 32px);width:100%;margin:auto;padding:20px 16px 40px;outline:none}
h1,h2,h3{font-weight:700}
h1{font-size:var(--type-h1);line-height:var(--leading-h1);margin:0 0 var(--space-2)}
h2{font-size:var(--type-h2);line-height:var(--leading-h2);margin:0 0 var(--space-2)}
h3{font-size:var(--type-h3);line-height:var(--leading-h3);margin:0}
p{margin:var(--space-2) 0 var(--space-3)}
.intro{max-width:var(--measure);color:var(--secondary);margin:0 0 var(--space-5)}
.muted,small{color:var(--secondary)}small{font-size:var(--type-secondary)}
.panel,.record{background:var(--surface);border:1px solid var(--subtle);border-radius:var(--radius);padding:var(--space-3) var(--space-4);margin-bottom:var(--space-4);box-shadow:var(--shadow-1)}
.section-title,.record-top,.flow,.actions{display:flex;align-items:center;gap:var(--space-2);flex-wrap:wrap}
.section-title,.record-top{justify-content:space-between}.section-title h2{margin:0}
.columns{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,18rem),1fr));gap:var(--space-4)}.columns .panel{margin:0}
ul.clean{list-style:none;padding:0;margin:var(--space-2) 0}ul.clean>li{border-bottom:1px solid var(--ring);padding:var(--space-3) 0}ul.clean>li:last-child{border-bottom:0}
.tag{display:inline-block;background:var(--subtle);color:var(--ink);padding:1px 7px;border-radius:999px;font-size:var(--type-small);font-weight:600}
.tag.public,.caution{color:var(--warning);background:var(--warning-bg)}.tag.local{color:var(--action)}
.notice,.caution{border-inline-start:4px solid var(--line);border-radius:var(--radius-m);padding:var(--space-3) var(--space-4)}
.notice{background:var(--subtle)}.caution{border-color:var(--warning)}.record{margin-block:var(--space-3)}
summary{cursor:pointer;min-height:var(--control);padding:var(--space-2) 0;font-weight:600}summary:hover{text-decoration:underline}
details[open]>.fold{padding-top:var(--space-3)}
form{margin:0}fieldset{margin:0;padding:0;border:0;min-width:0}legend{font-weight:700;margin-bottom:var(--space-2)}
label{display:grid;gap:var(--space-1);font-weight:600;min-width:0}
label small{font-weight:400}.fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,17rem),1fr));gap:var(--space-4)}.fields .wide{grid-column:1/-1}
input,select,button,.button{font:inherit;border:1px solid var(--line);border-radius:var(--radius-m);color:var(--ink);background:var(--surface);min-height:var(--control);padding:var(--space-2) var(--space-3);max-width:100%}
input,select{width:100%}
.button,button{display:inline-flex;align-items:center;justify-content:center;text-decoration:none;font-size:var(--type-secondary);font-weight:600;cursor:pointer;padding:0 var(--space-4)}
button:hover,.button:hover{background:var(--subtle)}
.primary,.primary:hover{background:var(--action);color:var(--on-action);border-color:var(--action)}
.primary:hover{text-decoration:underline}
.danger,.danger:hover{color:var(--error);background:var(--error-bg)}.danger:hover{text-decoration:underline}
.actions{margin-top:var(--space-4)}.divider{padding-top:var(--space-4);border-top:1px solid var(--ring);margin-top:var(--space-4)}
pre{margin:0;padding:var(--space-3);border:1px solid var(--ring);border-radius:var(--radius-m);background:var(--page);white-space:pre-wrap;overflow-wrap:anywhere;max-height:23rem;overflow:auto;font-size:var(--type-secondary)}
code{font:.875em var(--font-mono)}
.table-scroll{overflow:auto;background:var(--surface);border:1px solid var(--subtle);border-radius:var(--radius);box-shadow:var(--shadow-1)}
table{width:100%;border-collapse:collapse;font-size:var(--type-secondary)}th,td{padding:var(--space-3) var(--space-4);border-bottom:1px solid var(--subtle);text-align:left;vertical-align:top}
th{font-size:var(--type-small);font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:var(--secondary)}
tr:last-child td{border-bottom:0}
.ack{display:flex;align-items:center;gap:var(--space-2);min-height:var(--control);cursor:pointer}
.ack input{width:1.25rem;min-height:0;flex:none;margin:0}
@media(max-width:600px) {
  html{scroll-padding-top:min(61vh,24rem)}
  .ds-top{flex-wrap:wrap;gap:var(--space-2);padding-inline:var(--space-3)}
  .ds-nav{display:none}
  .ds-brand{flex:1}
  .ds-nav-mobile{order:3;display:block;flex-basis:100%;max-height:min(46vh,19rem);overflow:auto;padding:0 3px 4px}
  .ds-nav-mobile .ds-nav-section{display:flex;width:100%;white-space:normal}
  .ds-nav-caption{font-size:var(--type-small);text-transform:uppercase;letter-spacing:.04em;color:var(--muted);font-weight:600;margin:var(--space-1) 10px 0}
  .ds-main{padding:var(--space-4) var(--space-3) var(--space-6)}
  .fields{grid-template-columns:minmax(0,1fr)}
}
"""
PAGES = {key: key for key in ("overview", "routes", "domains", "discovery", "certificates", "settings")}
ACCESS = ("local", "tailnet", "funnel", "public")


def esc(value):
    return escape(str(value if value is not None else ""), quote=True)


def arr(value):
    return value if isinstance(value, (tuple, list)) else ()


def mapping(value):
    return value if isinstance(value, dict) else {}


def hidden(**fields):
    return "".join(f'<input type="hidden" name="{esc(k)}" value="{esc(v)}">' for k, v in fields.items())


def options(pairs, selected):
    return "".join(
        f'<option value="{esc(key)}"{" selected" if key == selected else ""}>{esc(label)}</option>'
        for key, label in pairs
    )


def heading(title, description):
    return f'<h1>{esc(title)}</h1><p class="intro">{esc(description)}</p>'


def panel(title, body):
    return f'<section class="panel"><h2>{esc(title)}</h2>{body}</section>'


def fold(title, body):
    return f'<details><summary>{esc(title)}</summary><div class="fold">{body}</div></details>'


def tag(label, style=""):
    return f'<span class="tag {esc(style)}">{esc(label)}</span>'


def action_form(csrf, revision, action, content, **fields):
    return f'<form method="post" action="/preview">{hidden(csrf=csrf, revision=revision, action=action, **fields)}{content}</form>'


def button(label, style=""):
    return f'<button type="submit" class="{esc(style)}">{esc(label)}</button>'


def access_tag(access, t):
    name = t(access if access in ACCESS else "unknown")
    return tag(name, "public" if access in {"funnel","public"} else "local" if access == "local" else "")


def service_options(discovery):
    items = {}
    for entry in arr(discovery.get("listeners")):
        try:
            if entry.get("protocol", "tcp") != "tcp":
                continue
            p = int(entry.get("port"))
        except (AttributeError, TypeError, ValueError):
            continue
        if not 1 <= p <= 65535:
            continue
        hint = ", ".join(str(entry[key]) for key in ("process", "bind") if entry.get(key))
        items.setdefault(p, hint)
    if not items:
        return ""
    return '<datalist id="detected-ports">' + "".join(f'<option value="{port}">{esc(hint)}</option>' for port,hint in sorted(items.items())) + '</datalist>'


def route_form(route, state, discovery, csrf, t):
    r = mapping(route)
    access = r.get("access", "local")
    tls = "internal" if r.get("tls") == "internal" else ""
    port_options = ' list="detected-ports"' if service_options(discovery) else ''
    e = lambda key: esc(t(key))
    body = f"""<fieldset><legend>{e('edit_route' if route else 'new_route')}</legend>
    <div class="fields">
    <label>{e('hostname')}<input name="domain" value="{esc(r.get('domain'))}" type="text" autocapitalize="off" spellcheck="false" placeholder="app.example.org" required>
    <small>{e('hostname_help')} <a href="/?page=domains">{e('manage_other_domains')}</a>.</small></label>
    <label>{e('path')}<input name="path" value="{esc(r.get('path', '/'))}" type="text" autocapitalize="off" spellcheck="false" required>
    <small>{e('path_help')}</small></label>
    <label>{e('service_port')}<input name="port" inputmode="numeric" min="1" max="65535" step="1"{port_options} value="{esc(r.get('port'))}" type="number" placeholder="8080" required>
    <small>{e('service_port_help')} <a href="/?page=discovery#listeners">{e('detected_services')}</a></small></label>
    <label>{e('transport')}<select name="transport">{options((('http', 'HTTP'), ('https', 'HTTPS')),r.get('transport','http'))}</select>
    <small>{e('transport_help')}</small></label>
    <label>{e('access')}<select name="access">{options(((k, t(k)) for k in ACCESS),access)}</select>
    <small>{e('access_help')}</small></label>
    <label>{e('tailscale_port')}<input name="edge_port" type="number" inputmode="numeric" min="1" max="65535" step="1" value="{esc(r.get('edge_port'))}">
    <small>{e('tailscale_port_help')}</small></label>
    <label>{e('client_https')}<select name="tls">{options((("", t("access_default")),("internal", t("local_ca"))),tls)}</select>
    <small>{e('client_https_help')}</small></label>
    </div><ul class="clean">{''.join(f'<li><strong>{e(key)}</strong> · {e(key+"_help")}</li>' for key in ACCESS)}</ul>
    <div class="actions">{button(t('check_route'), 'primary')}</div></fieldset>"""
    return action_form(csrf, state.get("revision", 0), "save_route", body, route_id=r.get("id",""))


def route_label(route):
    return f"{route.get('domain','')}{route.get('path','/')}"


def routes_page(state, discovery, csrf, t):
    routes = arr(state.get("routes"))
    top = heading(t("routes"), t("routes_intro"))
    editable = not state.get("management_readonly")
    if editable:
        create = route_form(None,state,discovery,csrf,t)
        top += panel(t("add_route"), fold(t("setup_route"),create) if routes else create)
    if not routes:
        return top+paragraph(t("no_routes"),"muted")+service_options(discovery)
    out = [top, f'<section><h2>{esc(t("managed_routes"))}</h2>']
    for route in routes:
        remove = action_form(csrf,state.get("revision",0),"remove_route",button(t("review_deletion"),"danger"),route_id=route.get("id",""))
        detail = fold(t("edit_remove"),route_form(route,state,discovery,csrf,t)+f'<div class="divider">{remove}</div>') if editable else ""
        edge = f' · {esc(t("tailscale_port"))} {esc(route.get("edge_port"))}' if route.get("edge_port") else ''
        fallback = "tailscale_tls" if route.get("access") in {"tailnet","funnel"} else "http_ingress"
        tls = t({"internal":"local_ca","tailscale":"tailscale_tls","automatic":"auto_tls","off":"http_ingress"}.get(route.get("tls"),fallback))
        out.append(f'<article class="record"><div class="record-top"><h3>{esc(route_label(route))}</h3>{access_tag(route.get("access"),t)}</div><p class="muted"><code>{esc(route.get("transport","http"))}://127.0.0.1:{esc(route.get("port"))}</code>{edge} · {esc(tls)}</p>{detail}</article>')
    return ''.join(out)+'</section>'+service_options(discovery)


def paragraph(value, cls=""):
    return f'<p class="{esc(cls)}">{esc(value)}</p>'


def domain_form(domain, mode, state, csrf, t):
    kind = "existing_domain" if mode == "existing" else "new_domain"
    body = f"""<fieldset><legend>{esc(t(kind+"_title"))}</legend>{paragraph(t(kind+"_help"),"muted")}
    <label>{esc(t('hostname'))}<input required name="domain" type="text" inputmode="url" autocapitalize="off" spellcheck="false" placeholder="example.org" value="{esc(domain)}"></label>
    <div class="actions">{button(t('check_domain'), 'primary')}</div></fieldset>"""
    return action_form(csrf, state.get("revision",0),"save_domain",body,mode=mode)


def domains_page(state, csrf, t):
    top=heading(t("domains"),t("domains_intro"))
    editable = not state.get("management_readonly")
    if editable:
        top += '<div class="columns">'+panel(t("existing_domain"),domain_form("","existing",state,csrf,t))+panel(t("new_domain"),domain_form("","new",state,csrf,t))+'</div>'
    rows=arr(state.get("domains"))
    if not rows:
        return top+paragraph(t("no_domains"),"muted")
    out=[top,f'<section class="divider"><h2>{esc(t("saved_domains"))}</h2>']
    statuses={"linked":"domain_linked","registrar_needed":"domain_needed","planned":"domain_planned","pending":"pending","existing":"existing_domain","unverified":"unverified"}
    for d in rows:
        name=d.get("domain",d.get("name","")); existing=d.get("mode")=="existing"
        status=d.get("status","")
        status_label=t(statuses.get(status,"unknown")) if status else ""
        remove=action_form(csrf,state.get("revision",0),"remove_domain",button(t("review_deletion"),"danger"),domain=name)
        next_step = (
            f'<p>{esc(t("registrar_check"))} <a href="https://www.transip.nl/domeinnaam-checken/" rel="noreferrer">{esc(t("transip_check"))}</a>. {esc(t("registrar_finish"))}</p>'
            if not existing else paragraph(t("dns_add"))
        )
        out.append(f'<article class="record"><div class="record-top"><h3>{esc(name)}</h3>{tag(t("existing" if existing else "registration_plan"))}</div>{paragraph(status_label) if status_label else ""}{next_step}{fold(t("remove_domain"),remove) if editable else ""}</article>')
    return "".join(out)+'</section>'


def table(headers, rows, label):
    head = "".join(f'<th scope="col">{esc(col)}</th>' for col in headers)
    body = "".join("<tr>"+"".join(f"<td>{esc(value)}</td>" for value in row)+"</tr>" for row in rows)
    return f'<div class="table-scroll" tabindex="0" role="region" aria-label="{esc(label)}"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


SOURCE = {
    "ok": "source_ok", "available": "available", "ready": "available", "active": "active",
    "installed": "installed", "not_installed": "not_installed", "missing": "not_installed",
    "unavailable": "unavailable", "unknown": "unknown", "unsupported": "unsupported",
    "permission_denied": "permission_denied", "error": "source_failed", "failed": "source_failed",
    "timeout": "timeout", "not_running": "inactive", "disabled": "disabled",
    "empty": "empty", "not_configured": "unconfigured", "no_config": "unconfigured",
    "configured": "configured", "unconfigured": "unconfigured", "inactive": "inactive",
    "activating": "activating", "inaccessible": "inaccessible", "not_logged_in": "not_logged_in", "needs_auth": "needs_auth",
}


def source_details(value, t, fallback="unknown"):
    return t(SOURCE.get(str(value).lower().replace("-", "_").replace(" ", "_"), fallback))


def ts_table(ts, key, label, t):
    rows = arr(ts.get(key))
    state = source_details(ts.get(key+"_state"),t,"status_unknown")
    if not rows:
        return panel(label, paragraph(state+" · "+t("nothing_from_source"),"muted"))
    if key == "services":
        lis = []
        for svc in rows:
            if not isinstance(svc, dict):
                continue
            advertised = svc.get("advertised")
            subtitle = t("advertised" if advertised is True else "not_advertised" if advertised is False else "advertisement_unknown")
            endpoints = [(r.get("protocol"),r.get("port"),r.get("target")) for r in arr(svc.get("endpoints")) if isinstance(r,dict)]
            body = table((t("protocol"),t("port"),t("target")),endpoints,t("endpoints")) if endpoints else ""
            lis.append(f'<section><h3>{esc(svc.get("name"))}</h3>{paragraph(subtitle,"muted")}{body}</section>')
        body = "".join(lis)
    else:
        body = table(("Host",t("port"),t("path"),t("target")),[(r.get("host"),r.get("port"),r.get("path"),r.get("target")) for r in rows if isinstance(r,dict)],label)
    return panel(label,paragraph(state,"muted")+body)


def discovery_page(discovery, t):
    top = heading(t("discovery"),t("discovery_intro"))
    tools = [(name, source_details(record.get("state"),t,"available" if record.get("available") is True else "undetermined"),
              record.get("version") or "—") if isinstance(record,dict) else
             (name,t("present" if record is True else "undetermined"),"—") for name,record in sorted(mapping(discovery.get("tools")).items())]
    top += panel(t("proxy_software"),table((t("tool"),t("status"),t("version")),tools,t("proxy_software")) if tools else paragraph(t("no_tool_data"),"muted"))
    listeners = [(x.get("port"),x.get("protocol","tcp").upper(),x.get("bind"),x.get("process") or t("unknown")) for x in arr(discovery.get("listeners")) if isinstance(x,dict)]
    listener_state = source_details(discovery.get("listeners_state"),t,"source_unknown")
    body = paragraph(t("listener_help"),"muted")
    body += table((t("port"),t("protocol"),t("listens_on"),t("process")),listeners,t("listeners")) if listeners else paragraph(listener_state+" · "+t("no_listeners"),"muted")
    top += f'<div id="listeners">{panel(t("listeners"),body)}</div>'
    ts = mapping(discovery.get("tailscale"))
    top += '<div class="section-title"><h2>Tailscale</h2>'+tag(source_details(ts.get("state"),t,"available" if ts.get("available") is True else "status_unknown"))+'</div>'
    top += ts_table(ts,"serve",t("serve_private"),t)+ts_table(ts,"funnel",t("funnel_public"),t)+ts_table(ts,"services","Tailscale Services",t)
    return top


CERT_MESSAGES = {
    "Caddy · lokale CA": "issuer_local",
    "Beheer gepauzeerd": "cert_paused",
    "Nog niet in Caddy-opslag": "cert_missing",
    "Door Tailscale beheerd; vervaldatum niet uitgelezen": "cert_tailscale",
    "Installeer openssl om de vervaldatum te zien": "cert_no_openssl",
    "Verlopen": "cert_expired",
    "Verloopt binnen 30 dagen": "cert_soon",
    "Geldig in Caddy-opslag": "cert_valid",
}


def certificates_page(state, t):
    def describe(value, fallback):
        if value in ("Caddy · ACME", "Tailscale"):
            return value
        return t(CERT_MESSAGES.get(value, fallback))
    def expiry(value):
        if not value:
            return "—"
        try:
            date = datetime.strptime(value, "%Y-%m-%d %H:%M UTC")
        except (ValueError,TypeError):
            return "—"
        return f"{date.day}-{date.month}-{date.year} {date:%H:%M} UTC"
    top = heading(t("certificates"), t("certificates_intro"))
    rows = [(r.get("domain"),describe(r.get("issuer"),"unknown"),describe(r.get("state"),"status_unknown"),expiry(r.get("expires")))
            for r in arr(state.get("certificates"))]
    body = table((t("domain"),t("issuer"),t("status"),t("expires")),rows,t("https_certificates")) if rows else paragraph(t("no_https"))
    return top + panel(t("client_https"),body) + panel(t("what_to_know"),paragraph(t("cert_help")))


def overview_page(state, discovery, csrf, t):
    rev = state.get("revision",0)
    rs=arr(state.get("routes")); ds=arr(state.get("domains")); ls=arr(discovery.get("listeners"))
    top = heading(t("overview"),t("overview_intro"))
    cards = []
    for key, blurb, label in [
        ("routes",t("routes_blurb",count=len(rs)),"manage_routes"),
        ("domains",t("domains_blurb",count=len(ds)),"manage_domains"),
        ("discovery",t("discovery_blurb",count=len(ls)),"view_services"),
        ("certificates",t("certificates_blurb"),"view_https")
    ]:
        cards.append(panel(t(key),paragraph(blurb)+f'<a class="button" href="/?page={key}">{esc(t(label))}</a>'))
    top += '<div class="columns">'+''.join(cards)+'</div>'
    public=[r for r in rs if r.get("access") in {"funnel","public"}]
    if public:
        links="".join(f'<li><strong>{esc(route_label(r))}</strong> · {access_tag(r.get("access"),t)}</li>' for r in public)
        top += '<div class="divider">'+panel(t("public_routes"),paragraph(t("public_routes_help"),"caution")+'<ul class="clean">'+links+'</ul>')+'</div>'
    revision_body=f'<p>{esc(t("revision"))}: <strong>{esc(rev)}</strong>.</p>'
    if state.get("proxy_port"):
        revision_body+=f'<p>{esc(t("local_http"))}: <code>127.0.0.1:{esc(state["proxy_port"])}</code>.</p>'
    if state.get("management_readonly"):
        revision_body+=paragraph(t("management_paused"))
    elif state.get("rollback_available", True):
        revision_body+=paragraph(t("rollback_help"))+action_form(csrf,rev,"rollback",button(t("check_rollback")))
    else:
        revision_body+=paragraph(t("no_rollback"))
    top += '<div class="divider">'+panel(t("rollback"),revision_body)+'</div>'
    return top


def settings_page(csrf, lang, t):
    language_options=options((("nl","Nederlands"),("en","English")),lang)
    form=f"""<form method="post" action="/language">{hidden(csrf=csrf)}
    <label class="ds-field">{esc(t('language'))}<select class="ds-choice" name="lang">{language_options}</select></label>
    <div class="actions">{button(t('save_language'),'primary')}</div></form>"""
    return heading(t("settings"),t("appearance_help"))+panel(t("appearance"),form)


def review_page(preview, csrf, page, t):
    title = preview.get("title") or t("review_title")
    top = heading(title,t("review_intro"))
    changes=arr(preview.get("summary"))
    notes=arr(preview.get("notes"))
    if changes:
        top += panel(t("review_changes"),'<ul>'+''.join(f'<li>{esc(note)}</li>' for note in changes)+'</ul>')
    if notes:
        top += panel(t("review_notes"),'<ul>'+''.join(f'<li>{esc(note)}</li>' for note in notes)+'</ul>')
    diff = preview.get("diff")
    if diff:
        top += panel(t("config_diff"),fold(t("show_diff"),f'<pre tabindex="0">{esc(diff)}</pre>'))
    token = preview.get("token")
    if not token:
        return top+f'<a class="button" href="/?page={page}">{esc(t("back_no_change"))}</a>'
    ack = (f'<div class="caution"><label class="ack"><input type="checkbox" name="ack_public" value="yes" required>{esc(t("confirm_public"))}</label></div>' if preview.get("public") else '')
    return top + f'<form class="panel" method="post" action="/apply"><h2>{esc(t("apply"))}</h2>{hidden(csrf=csrf,token=token)}{ack}<div class="actions">{button(t("apply_change"),"primary")}<a class="button" href="/?page={page}">{esc(t("cancel"))}</a></div></form>'


def navigation(page, t):
    """Same destinations exposed once per viewport; disclosure needs no script."""
    sections = (("configuration", ("routes", "domains")), ("verification", ("discovery", "certificates")))
    chevron = ('<svg viewBox="0 0 10 6" width="10" height="6" aria-hidden="true">'
               '<path d="M1 1l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.5"/></svg>')
    def item(key, section_link=False):
        current = ' aria-current="page"' if key == page else ''
        cls = f' class="ds-nav-section{" ds-current" if current else ""}"' if section_link else ''
        return f'<a href="/?page={key}"{cls}{current}>{esc(t(key))}</a>'
    desktop = [item("overview", True)]
    mobile = [item("overview", True)]
    for title, keys in sections:
        active = " ds-current" if page in keys else ""
        desktop.append(f'<details class="ds-nav-menu{active}" name="laddy-menu"><summary class="ds-nav-section">{esc(t(title))}{chevron}</summary><div class="ds-nav-list">{"".join(item(k) for k in keys)}</div></details>')
        mobile.append(f'<div class="ds-nav-caption">{esc(t(title))}</div>{"".join(item(k, True) for k in keys)}')
    return (f'<nav class="ds-nav" aria-label="{esc(t("navigation"))}">{"".join(desktop)}</nav>'
            f'<nav class="ds-nav-mobile" aria-label="{esc(t("navigation"))}">{"".join(mobile)}</nav>')


def signin(lang, csrf, code):
    t = partial(text, lang)
    error = {400: "signin_expired", 401: "signin_failed", 429: "signin_limited"}.get(code)
    message = f'<p role="alert">{esc(t(error))}</p>' if error else ""
    return f"""<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(t("signin_title"))}</title><style>
:root {{color-scheme:light dark;font:100%/1.5 system-ui,sans-serif}}
main {{max-width:24rem;margin:8vh auto;padding:0 1rem}}
form,label {{display:grid;gap:.4rem}} form {{gap:1rem}}
input,button {{font:inherit;padding:.65rem;min-width:0}} :focus-visible {{outline:3px solid Highlight}}
</style></head><body><main>{heading(t("signin_title"), t("signin_help"))}{message}
<form method="post" action="/login">{hidden(csrf=csrf)}
<label>{esc(t("username"))}<input type="text" name="username" autocomplete="username" enterkeyhint="next" autocapitalize="none" spellcheck="false" required></label>
<label>{esc(t("password"))}<input type="password" name="password" autocomplete="current-password" enterkeyhint="go" required></label>
{button(t("signin"))}</form></main></body></html>"""


def render(state, discovery, csrf, notice="", preview=None, page="overview", *, theme="system", lang="nl", has_session=False):
    """Build the whole document for GET/preview/apply. I/O and mutations stay in server."""
    state = mapping(state)
    discovery = mapping(discovery)
    page = page if page in PAGES else "overview"
    theme_attr = f' data-theme="{theme}"' if theme in ("light", "dark") else ""
    lang = lang if lang in CATALOGS else "nl"
    t = partial(text,lang)
    nav = navigation(page,t)
    if preview is not None:
        content = review_page(mapping(preview),csrf,page,t)
    elif page == "routes":
        content = routes_page(state,discovery,csrf,t)
    elif page == "domains":
        content = domains_page(state,csrf,t)
    elif page == "discovery":
        content = discovery_page(discovery,t)
    elif page == "certificates":
        content = certificates_page(state,t)
    elif page == "settings":
        content = settings_page(csrf,lang,t)
        if has_session:
            content += f'<form method="post" action="/logout">{hidden(csrf=csrf)}{button(t("signout"))}</form>'
    else:
        content = overview_page(state,discovery,csrf,t)
    gear_current = ' aria-current="page"' if page == "settings" and preview is None else ''
    gear = (f'<a class="ds-gear" href="/?page=settings" aria-label="{esc(t("settings"))}"{gear_current}>'
            '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true">'
            '<path d="M10 2h4l.6 3.2 2 .9 2.8-1.6 2 3.5-2.4 2.2v2.2l2.4 2.1-2 3.5-2.8-1.5-2 .9-.6 3.1h-4l-.6-3.1-2-.9-2.8 1.5-2-3.5 2.4-2.1v-2.2L2.6 8l2-3.5 2.8 1.6 2-.9z"/><circle cx="12" cy="11.5" r="3"/></svg></a>')
    message = f'<p class="notice" role="status">{esc(notice)}</p>' if notice else ""
    return f'''<!doctype html>
<html lang="{lang}"{theme_attr}><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="icon" type="image/png" href="/icon.png"><title>{esc(t("review_title" if preview is not None else page))} · Laddy</title><style>{CSS}</style></head>
<body><a class="ds-skip" href="#main">{esc(t("skip"))}</a><header class="ds-top">
<a class="ds-brand" href="/?page=overview"><img src="/icon.png" alt="" width="32" height="32" class="ds-mark">Laddy <small>{DISPLAY_VERSION}</small></a>{nav}{gear}</header>
<main id="main" class="ds-main" tabindex="-1">{message}{content}</main></body></html>'''
