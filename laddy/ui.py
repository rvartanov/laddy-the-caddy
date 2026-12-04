"""Laddy's Dutch, server-rendered console. No scripts or external resources."""
from html import escape
from . import DISPLAY_VERSION

CSS = """
:root{color-scheme:light dark;--page:#f4f6f5;--surface:#fff;--ink:#172b35;--muted:#48606a;--line:#748b96;--ring:#d5e0dc;--subtle:#e9f0ee;--action:#006b5b;--on:#fff;--focus:#175bc4;--warn:#815400;--wash:#fff4d9;--bad:#a32632;--danger:#fff0f1;--r:12px}
@media(prefers-color-scheme:dark){:root{--page:#101b22;--surface:#182932;--ink:#eff5f5;--muted:#b5c8cd;--line:#80979f;--ring:#364b54;--subtle:#223c44;--action:#73d9bd;--on:#102c27;--focus:#8cbaff;--warn:#ffd087;--wash:#3e321d;--bad:#ffb2ba;--danger:#43272e}}
*,*:before,*:after{box-sizing:border-box}body{margin:0;background:var(--page);color:var(--ink);font:1rem/1.5 system-ui,sans-serif;overflow-wrap:anywhere}
a{color:var(--action);text-underline-offset:.2em}a:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible,summary:focus-visible{outline:3px solid var(--focus);outline-offset:3px}
.skip{position:absolute;top:-9rem;left:1rem;padding:.65rem;background:var(--surface);z-index:3}.skip:focus{top:1rem}
header{background:var(--surface);border-bottom:1px solid var(--ring)}.shell{width:min(72rem,100%);margin:auto;padding-inline:clamp(.85rem,3vw,2.1rem)}
.head{display:flex;align-items:center;gap:clamp(.6rem,2vw,2rem);flex-wrap:wrap;padding-block:.65rem}.brand{display:inline-flex;align-items:center;gap:.55rem;color:var(--ink);font-weight:760;text-decoration:none;min-height:44px}
.mark{background:var(--action);color:var(--on);border-radius:8px;display:grid;place-items:center;width:30px;height:30px}
nav{display:flex;gap:.25rem;flex-wrap:wrap}nav a{min-height:44px;display:inline-flex;align-items:center;padding:.3rem .6rem;color:var(--ink);text-decoration:none;border-radius:8px}
nav a:hover,nav a[aria-current=page]{background:var(--subtle)}nav a[aria-current=page]{color:var(--action);font-weight:680;box-shadow:inset 0 -2px var(--action)}
main{padding-block:clamp(1.25rem,4vw,2.6rem) 4rem}h1{font-size:clamp(1.9rem,5vw,2.8rem);letter-spacing:-.043em;line-height:1.13;margin:0 0 .4rem}h2{font-size:1.22rem;letter-spacing:-.015em;margin:0 0 .45rem}h3{font-size:1rem;margin:0}
p{margin:.45rem 0 .8rem}.intro{max-width:65ch;color:var(--muted);margin:0 0 1.3rem}.muted,small{color:var(--muted)}small{font-size:.875rem}
.panel,.record{background:var(--surface);border:1px solid var(--ring);border-radius:var(--r);padding:clamp(.85rem,2vw,1.3rem);margin-bottom:1rem}
.section-title,.record-top,.flow,.actions{display:flex;align-items:center;gap:.65rem;flex-wrap:wrap}.section-title,.record-top{justify-content:space-between}.section-title h2{margin:0}
.columns{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,18rem),1fr));gap:1rem}.columns .panel{margin:0}
ul.clean{list-style:none;padding:0;margin:.5rem 0}ul.clean>li{border-bottom:1px solid var(--ring);padding:.65rem 0}ul.clean>li:last-child{border-bottom:0}
.tag{display:inline-block;background:var(--subtle);color:var(--muted);padding:.15rem .5rem;border-radius:6px;font-size:.81rem;font-weight:650}
.tag.public,.caution{color:var(--warn);background:var(--wash)}.tag.local{color:var(--action)}.notice,.caution{border-inline-start:4px solid var(--line);border-radius:7px;padding:.68rem .85rem}
.notice{background:var(--subtle)}.caution{border-color:var(--warn)}.record{margin-block:.65rem}
summary{cursor:pointer;min-height:44px;padding:.55rem 0;font-weight:650}summary:hover{text-decoration:underline}details[open]>.fold{padding-top:.75rem}
form{margin:0}fieldset{margin:0;padding:0;border:0;min-width:0}legend{font-weight:700;margin-bottom:.6rem}label{display:grid;gap:.2rem;font-weight:650;min-width:0}label small{font-weight:400}
.fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,17rem),1fr));gap:1rem}.fields .wide{grid-column:1/-1}
input,select,button,.button{font:inherit;border:1px solid var(--line);border-radius:8px;color:var(--ink);background:var(--surface);min-height:44px;padding:.45rem .7rem;max-width:100%}
input,select{width:100%;margin-top:.15rem}.button,button{display:inline-flex;align-items:center;justify-content:center;text-decoration:none;font-weight:660;cursor:pointer}
button:hover,.button:hover{background:var(--subtle)}.primary{background:var(--action);color:var(--on);border-color:var(--action)}.primary:hover{color:var(--on);background:var(--action);filter:brightness(.92)}
.danger{color:var(--bad);background:var(--danger)}.actions{margin-top:1rem}.divider{padding-top:1rem;border-top:1px solid var(--ring);margin-top:1rem}
pre{margin:0;padding:.8rem;border:1px solid var(--ring);border-radius:8px;background:var(--page);white-space:pre-wrap;overflow-wrap:anywhere;max-height:23rem;overflow:auto;font-size:.875rem}
code{font: .875em ui-monospace,monospace}.table-scroll{overflow:auto}table{width:100%;border-collapse:collapse;text-align:left}th,td{padding:.55rem .65rem;border-bottom:1px solid var(--ring)}
@media(max-width:570px){.head{gap:.15rem 1rem;align-items:start}.head nav{width:100%;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:.15rem}.head nav a{justify-content:center;padding:.25rem;font-size:.83rem}.shell{padding-inline:.75rem}th,td{padding:.45rem .35rem}}
"""
PAGES = {"overview": "Overzicht", "routes": "Routes", "domains": "Domeinen", "discovery": "Ontdekken", "certificates": "Certificaten"}
ACCESS = {
    "local": ("Lokaal", "Alleen op deze machine bereikbaar. Gebruik HTTP of een certificaat van de lokale Caddy-CA."),
    "tailnet": ("Tailnet", "Privé via Tailscale, voor toegestane apparaten en gebruikers. Tailscale beheert HTTPS voor de eigen .ts.net-hostnaam."),
    "funnel": ("Funnel", "Publiek via internet, met HTTPS via de eigen .ts.net-hostnaam. Iedereen met het adres kan de dienst bereiken, tenzij de dienst zelf toegang beperkt."),
    "public": ("Publiek via Caddy", "Je eigen domein met automatisch HTTPS door Caddy. Dit werkt alleen als publieke toegang is ingeschakeld, publieke DNS klopt en de vereiste poorten bereikbaar zijn."),
}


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


def access_tag(access):
    name = ACCESS.get(access, ("Onbekend", ""))[0]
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


def route_form(route, state, discovery, csrf):
    r = mapping(route)
    access = r.get("access", "local")
    tls = "internal" if r.get("tls") == "internal" else ""
    port_options = ' list="detected-ports"' if service_options(discovery) else ''
    body = f"""<fieldset><legend>{'Route wijzigen' if route else 'Nieuwe route'}</legend>
    <div class="fields">
    <label>Domeinnaam<input name="domain" value="{esc(r.get('domain'))}" type="text" autocapitalize="off" spellcheck="false" placeholder="app.voorbeeld.nl" required>
    <small>De hostnaam van de route. Gebruik voor Tailnet en Funnel de eigen .ts.net-hostnaam van deze machine. <a href="/?page=domains">Andere domeinen beheren</a>.</small></label>
    <label>Pad<input name="path" value="{esc(r.get('path', '/'))}" type="text" autocapitalize="off" spellcheck="false" required>
    <small>Gebruik / voor de hele host of bijvoorbeeld /app voor een deel.</small></label>
    <label>Poort van de dienst<input name="port" inputmode="numeric" min="1" max="65535" step="1"{port_options} value="{esc(r.get('port'))}" type="number" placeholder="8080" required>
    <small>De poort waarop de app zelf al luistert. Bekijk de <a href="/?page=discovery#listeners">gedetecteerde diensten</a>.</small></label>
    <label>Verbinding met de dienst<select name="transport">{options((('http', 'HTTP'), ('https', 'HTTPS')),r.get('transport','http'))}</select>
    <small>Het protocol van de app zelf, niet het HTTPS-certificaat bij de ingang.</small></label>
    <label>Bereik<select name="access">{options(((k, v[0]) for k,v in ACCESS.items()), access)}</select>
    <small>Wie deze route kan openen. De opties staan hieronder.</small></label>
    <label>Tailscale-poort<input name="edge_port" type="number" inputmode="numeric" min="1" max="65535" step="1" value="{esc(r.get('edge_port'))}">
    <small>Vul alleen in voor Tailnet of Funnel. Voor Funnel: 8443 of 10000. Poort 443 blijft onaangeroerd.</small></label>
    <label>HTTPS bij de ingang<select name="tls">{options((("", "Standaard voor gekozen bereik"),("internal", "HTTPS via lokale Caddy-CA")),tls)}</select>
    <small>Standaard: lokaal HTTP, bij Tailnet/Funnel HTTPS door Tailscale en bij Publiek via Caddy automatisch HTTPS. Kies de lokale Caddy-CA alleen voor lokaal; clients moeten die CA eerst vertrouwen.</small></label>
    </div><ul class="clean">{''.join(f'<li><strong>{esc(title)}</strong> · {esc(hint)}</li>' for title,hint in ACCESS.values())}</ul>
    <div class="actions">{button('Controleer route', 'primary')}</div></fieldset>"""
    return action_form(csrf, state.get("revision", 0), "save_route", body, route_id=r.get("id",""))


def route_label(route):
    return f"{route.get('domain','')}{route.get('path','/')}"


def routes_page(state, discovery, csrf):
    routes = arr(state.get("routes"))
    top = heading("Routes", "Stuur verkeer van een domein en pad naar een lokale dienst. Controleer altijd de gevolgen voordat je een wijziging toepast.")
    editable = not state.get("management_readonly")
    if editable:
        top += panel("Route toevoegen", route_form(None, state, discovery, csrf)) if not routes else panel("Route toevoegen", fold("Nieuwe route instellen", route_form(None,state,discovery,csrf)))
    if not routes:
        return top+'<p class="muted">Er zijn nog geen routes in Laddy.</p>'+service_options(discovery)
    out = [top, '<section><h2>Ingerichte routes</h2>']
    for route in routes:
        remove = action_form(csrf,state.get("revision",0),"remove_route",button("Verwijdering controleren","danger"),route_id=route.get("id",""))
        detail = fold("Wijzigen of verwijderen", route_form(route,state,discovery,csrf)+f'<div class="divider">{remove}</div>') if editable else ""
        edge = f' · Tailscale-poort {esc(route.get("edge_port"))}' if route.get("edge_port") else ''
        tls = {"internal":"HTTPS via lokale Caddy-CA","tailscale":"HTTPS via Tailscale","automatic":"Automatisch HTTPS via Caddy","off":"Ingang via HTTP"}.get(route.get("tls"), "HTTPS via Tailscale" if route.get("access") in {"tailnet","funnel"} else "Ingang via HTTP")
        out.append(f'<article class="record"><div class="record-top"><h3>{esc(route_label(route))}</h3>{access_tag(route.get("access"))}</div><p class="muted"><code>{esc(route.get("transport","http"))}://127.0.0.1:{esc(route.get("port"))}</code>{edge} · {esc(tls)}</p>{detail}</article>')
    return ''.join(out)+'</section>'+service_options(discovery)


def domain_form(domain, mode, state, csrf):
    hints = {
        "existing": ("Koppel een domein dat je beheert", "Dit voegt het domein toe aan Laddy. Wijzig daarna zo nodig de DNS bij je eigen provider. Laddy wijzigt geen DNS voor je."),
        "new": ("Bereid een nieuwe registratie voor", "Dit zet de gewenste domeinnaam op je lijst. Je controleert beschikbaarheid en prijs en registreert zelf bij een registrar. Laddy doet geen aankoop."),
    }
    title, hint = hints[mode]
    body = f"""<fieldset><legend>{title}</legend><p class="muted">{hint}</p>
    <label>Domeinnaam<input required name="domain" type="text" inputmode="url" autocapitalize="off" spellcheck="false" placeholder="voorbeeld.nl" value="{esc(domain)}"></label>
    <div class="actions">{button('Controleer domein', 'primary')}</div></fieldset>"""
    return action_form(csrf, state.get("revision",0),"save_domain",body,mode=mode)


def domains_page(state, csrf):
    top=heading("Domeinen","Houd bij welke namen je beheert of wilt registreren. Een domein zet nog geen route live.")
    editable = not state.get("management_readonly")
    if editable:
        top += '<div class="columns">'+panel("Bestaand domein",domain_form("","existing",state,csrf))+panel("Nieuw domein",domain_form("","new",state,csrf))+'</div>'
    rows=arr(state.get("domains"))
    if not rows:
        return top+'<p class="muted">Je hebt nog geen domeinen toegevoegd.</p>'
    out=[top,'<section class="divider"><h2>Opgeslagen domeinen</h2>']
    statuses={"linked":"Gekoppeld in Laddy","registrar_needed":"Registratie bij een registrar nodig","planned":"Registratie gepland","pending":"In afwachting","existing":"Bestaand domein","unverified":"Niet geverifieerd"}
    for d in rows:
        name=d.get("domain",d.get("name","")); existing=d.get("mode")=="existing"
        status=d.get("status","")
        status_label=statuses.get(status,status)
        remove=action_form(csrf,state.get("revision",0),"remove_domain",button("Verwijdering controleren","danger"),domain=name)
        next_step = (
            '<p>Controleer beschikbaarheid en actuele kosten bij een registrar. '
            '<a href="https://www.transip.nl/domeinnaam-checken/" rel="noreferrer">Open de domeinchecker van TransIP</a>. '
            'Rond de registratie daar zelf af.</p>' if not existing else
            '<p>Voeg zo nodig DNS toe bij je eigen provider; Laddy verandert geen DNS.</p>'
        )
        out.append(f'<article class="record"><div class="record-top"><h3>{esc(name)}</h3>{tag("Bestaand" if existing else "Registratieplan")}</div>{f"<p>{esc(status_label)}</p>" if status_label else ""}{next_step}{fold("Verwijderen uit Laddy",remove) if editable else ""}</article>')
    return "".join(out)+'</section>'


def table(headers, rows, label):
    head = "".join(f'<th scope="col">{esc(col)}</th>' for col in headers)
    body = "".join("<tr>"+"".join(f"<td>{esc(value)}</td>" for value in row)+"</tr>" for row in rows)
    return f'<div class="table-scroll" tabindex="0" role="region" aria-label="{esc(label)}"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


SOURCE = {
    "ok": "Uitgelezen", "available": "Beschikbaar", "ready": "Beschikbaar", "active": "Actief",
    "installed": "Geïnstalleerd", "not_installed": "Niet geïnstalleerd", "missing": "Niet geïnstalleerd",
    "unavailable": "Niet beschikbaar", "unknown": "Onbekend", "unsupported": "Niet ondersteund",
    "permission_denied": "Geen toegang", "error": "Kon niet uitlezen", "failed": "Kon niet uitlezen",
    "timeout": "Duurde te lang", "not_running": "Niet actief", "disabled": "Uitgeschakeld",
    "empty": "Geen vermeldingen", "not_configured": "Niet ingericht", "no_config": "Niet ingericht",
    "configured": "Ingericht", "unconfigured": "Niet ingericht", "inactive": "Niet actief",
    "activating": "Wordt gestart", "inaccessible": "Kan bron niet uitlezen",
    "not_logged_in": "Niet aangemeld", "needs_auth": "Apparaat wacht op autorisatie",
}


def source_details(value, unknown="Onbekend"):
    return SOURCE.get(str(value).lower().replace("-", "_").replace(" ", "_"), unknown)


def ts_table(ts, key, label):
    rows = arr(ts.get(key))
    state = source_details(ts.get(key+"_state"), "Status onbekend")
    if not rows:
        return panel(label, f'<p class="muted">{esc(state)} · Geen items uit de bron.</p>')
    if key == "services":
        lis = []
        for svc in rows:
            if not isinstance(svc, dict):
                continue
            advertised = svc.get("advertised")
            subtitle = "Aangekondigd" if advertised is True else "Niet aangekondigd" if advertised is False else "Aankondiging onbekend"
            endpoints = [(r.get("protocol"),r.get("port"),r.get("target")) for r in arr(svc.get("endpoints")) if isinstance(r,dict)]
            lis.append(f'<section><h3>{esc(svc.get("name"))}</h3><p class="muted">{subtitle}</p>{table(("Protocol","Poort","Doel"),endpoints,"Tailscale-eindpunten") if endpoints else ""}</section>')
        body = "".join(lis)
    else:
        body = table(("Host","Poort","Pad","Doel"),[(r.get("host"),r.get("port"),r.get("path"),r.get("target")) for r in rows if isinstance(r,dict)],label)
    return panel(label,f'<p class="muted">{esc(state)}</p>'+body)


def discovery_page(discovery):
    top = heading("Ontdekken","Welke proxies, lokale poorten en Tailscale-ingangen kan Laddy nu uitlezen? Dit overzicht wijzigt niets en voegt niets automatisch toe.")
    tools = [(name, source_details(record.get("state"),"Beschikbaar" if record.get("available") is True else "Niet vastgesteld"), record.get("version") or "—") if isinstance(record,dict) else (name,"Aanwezig" if record is True else "Niet vastgesteld","—") for name,record in sorted(mapping(discovery.get("tools")).items())]
    top += panel("Proxysoftware", table(("Tool","Status","Versie"),tools,"Proxysoftware") if tools else '<p class="muted">Geen toolinformatie ontvangen.</p>')
    listeners = [(x.get("port"),x.get("protocol","tcp").upper(),x.get("bind"),x.get("process") or "Onbekend") for x in arr(discovery.get("listeners")) if isinstance(x,dict)]
    listener_state = source_details(discovery.get("listeners_state"),"Bronstatus onbekend")
    body = '<p class="muted">Gebruik voor een route de poort van een luisterende TCP-dienst. Controleer zelf of je die dienst wilt openstellen.</p>'
    body += table(("Poort","Protocol","Luistert op","Proces"),listeners,"Luisterende poorten") if listeners else f'<p class="muted">{esc(listener_state)} · Geen poorten uit de bron. Dit sluit niet uit dat er diensten draaien.</p>'
    top += f'<div id="listeners">{panel("Luisterende poorten",body)}</div>'
    ts = mapping(discovery.get("tailscale"))
    top += '<div class="section-title"><h2>Tailscale</h2>'+tag(source_details(ts.get("state"),"Beschikbaar" if ts.get("available") is True else "Status onbekend"))+'</div>'
    top += ts_table(ts,"serve","Serve · Privé binnen Tailnet")+ts_table(ts,"funnel","Funnel · Publiek")+ts_table(ts,"services","Tailscale Services")
    return top


def certificates_page(state):
    top = heading("Certificaten", "Zie welk onderdeel HTTPS regelt en of Caddy al een certificaat heeft geladen.")
    rows = [(r.get("domain"),r.get("issuer"),r.get("state"),r.get("expires") or "—")
            for r in arr(state.get("certificates"))]
    body = table(("Domein","Beheer","Status","Geldig tot"),rows,"HTTPS-certificaten") if rows else '<p>Er zijn nog geen HTTPS-routes ingesteld.</p>'
    return top + panel("HTTPS bij de ingang",body) + panel("Goed om te weten",
        "<p>Lokale certificaten komen van de eigen Caddy-CA. Direct publieke routes gebruiken ACME; controleer DNS en poorten als het certificaat uitblijft. Voor Serve en Funnel regelt Tailscale het certificaat. Laddy vraagt geen Tailscale-sleutel of certificaat op.</p>")


def overview_page(state, discovery, csrf):
    rev = state.get("revision",0)
    rs=arr(state.get("routes")); ds=arr(state.get("domains")); ls=arr(discovery.get("listeners"))
    top = heading("Overzicht","Beheer routes naar je diensten. Laddy wijzigt niets totdat je een gecontroleerd voorstel toepast.")
    cards = []
    for title, text, page, label in [
        ("Routes",f"{len(rs)} beheerde routes. Bekijk het domein, pad en bereik.","routes","Routes beheren"),
        ("Domeinen",f"{len(ds)} domeinen in Laddy. Koppel een eigen domein of bereid registratie voor.","domains","Domeinen beheren"),
        ("Ontdekken",f"{len(ls)} luisterende poorten gevonden. Bekijk lokale diensten en Tailscale.","discovery","Diensten bekijken"),
        ("Certificaten","Controleer wie HTTPS regelt en wanneer je Caddy-certificaat verloopt.","certificates","HTTPS bekijken")
    ]:
        cards.append(panel(title,f'<p>{esc(text)}</p><a class="button" href="/?page={page}">{esc(label)}</a>'))
    top += '<div class="columns">'+''.join(cards)+'</div>'
    public=[r for r in rs if r.get("access") in {"funnel","public"}]
    if public:
        links="".join(f'<li><strong>{esc(route_label(r))}</strong> · {access_tag(r.get("access"))}</li>' for r in public)
        top += '<div class="divider">'+panel("Publieke routes",'<p class="caution">Deze routes staan ingesteld voor toegang via internet.</p><ul class="clean">'+links+'</ul>')+'</div>'
    revision_body=f'<p>Actieve revisie: <strong>{esc(rev)}</strong>.</p>'
    if state.get("proxy_port"):
        revision_body+=f'<p>Lokale HTTP-ingang: <code>127.0.0.1:{esc(state["proxy_port"])}</code>.</p>'
    if state.get("management_readonly"):
        revision_body+='<p>Beheer is gepauzeerd. Hervat beheer lokaal voordat je wijzigingen aanbrengt.</p>'
    elif state.get("rollback_available", True):
        revision_body+='<p>Bekijk eerst wat terugzetten verandert. De eerdere revisie wordt pas teruggezet nadat je het voorstel toepast.</p>'+action_form(csrf,rev,"rollback",button("Terugzetten controleren"))
    else:
        revision_body+='<p>Nog geen eerdere revisie om terug te zetten.</p>'
    top += '<div class="divider">'+panel("Revisie en rollback",revision_body)+'</div>'
    return top


def review_page(preview, csrf, page):
    title = preview.get("title") or "Wijziging controleren"
    top = heading(title,"Controleer het voorstel en het bereik. Deze stap past de productieconfiguratie nog niet aan.")
    changes=arr(preview.get("summary"))
    notes=arr(preview.get("notes"))
    if changes:
        top += panel("Wat verandert",'<ul>'+''.join(f'<li>{esc(note)}</li>' for note in changes)+'</ul>')
    if notes:
        top += panel("Waar je op moet letten",'<ul>'+''.join(f'<li>{esc(note)}</li>' for note in notes)+'</ul>')
    diff = preview.get("diff")
    if diff:
        top += panel("Configuratieverschil",fold("Bekijk het verschil",f'<pre tabindex="0">{esc(diff)}</pre>'))
    token = preview.get("token")
    if not token:
        return top+f'<a class="button" href="/?page={page}">Terug zonder wijzigingen</a>'
    ack = ('<div class="caution"><label style="display:flex;align-items:flex-start"><input type="checkbox" name="ack_public" value="yes" required style="width:1.2rem;min-height:auto;flex:none">Ik bevestig dat deze wijziging een dienst publiek bereikbaar kan maken.</label></div>' if preview.get("public") else '')
    return top + f'<form class="panel" method="post" action="/apply"><h2>Toepassen</h2>{hidden(csrf=csrf,token=token)}{ack}<div class="actions">{button("Wijziging toepassen","primary")}<a class="button" href="/?page={page}">Annuleren</a></div></form>'


def render(state, discovery, csrf, notice="", preview=None, page="overview"):
    """Build the whole document for GET/preview/apply. I/O and mutations stay in server."""
    state = mapping(state)
    discovery = mapping(discovery)
    page = page if page in PAGES else "overview"
    current = ' aria-current="page"'
    nav = "".join(f'<a href="/?page={key}"{current if page==key else ""}>{name}</a>' for key,name in PAGES.items())
    if preview is not None:
        content = review_page(mapping(preview),csrf,page)
    elif page == "routes":
        content = routes_page(state,discovery,csrf)
    elif page == "domains":
        content = domains_page(state,csrf)
    elif page == "discovery":
        content = discovery_page(discovery)
    elif page == "certificates":
        content = certificates_page(state)
    else:
        content = overview_page(state,discovery,csrf)
    message = f'<p class="notice" role="status">{esc(notice)}</p>' if notice else ""
    return f'''<!doctype html>
<html lang="nl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="icon" type="image/png" href="/icon.png"><title>{esc("Wijziging controleren" if preview is not None else PAGES[page])} · Laddy</title><style>{CSS}</style></head>
<body><a class="skip" href="#main">Naar inhoud</a><header><div class="shell head">
<a class="brand" href="/?page=overview"><img src="/icon.png" alt="" width="34" height="34" class="mark">Laddy <small>{DISPLAY_VERSION}</small></a>
<nav aria-label="Hoofdnavigatie">{nav}</nav></div></header>
<main id="main" class="shell" tabindex="-1">{message}{content}</main></body></html>'''
