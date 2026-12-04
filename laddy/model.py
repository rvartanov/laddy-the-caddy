"""Detached state, validation and native JSON for the separate managed Caddy."""
from copy import deepcopy
import ipaddress
import re
import secrets

_ACCESS = ('local', 'tailnet', 'funnel', 'public')
_TRANSPORT = ('http', 'https')
_DOMAIN_MODE = ('existing', 'new')
_RESERVED_PUBLIC = ('localhost', 'local', 'test', 'internal', 'invalid', 'example',
                    'onion', 'arpa', 'lan', 'example.com', 'example.net', 'example.org')
_FUNNEL_PORTS = (8443, 10000)  # 443 is intentionally outside this app's scope.
_EDGE_BACKEND_OFFSET = 20_000
_EDGE_MIN, _EDGE_MAX = 1024, 65_535 - _EDGE_BACKEND_OFFSET
_HOST_LABEL = re.compile(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z', re.ASCII)
_SEGMENT = re.compile(r'[A-Za-z0-9._~-]{1,120}\Z', re.ASCII)
_ROUTE_ID = re.compile(r'[0-9a-f]{32}\Z', re.ASCII)
_PORT_VALUE = re.compile(r'[1-9][0-9]{0,4}\Z', re.ASCII)


def empty_state():
    return {'revision': 0, 'routes': [], 'domains': []}


def _host(value):
    if not isinstance(value, str) or not value.isascii() or not 1 <= len(value) <= 253:
        raise ValueError('Gebruik een geldige hostnaam (voor IDN: punycode).')
    host = value.lower()
    if any(not _HOST_LABEL.fullmatch(label) for label in host.split('.')):
        raise ValueError('Gebruik een geldige hostnaam, zonder poort, pad of wildcard.')
    try:
        ipaddress.ip_address(host)
    except ValueError:
        if host.rsplit('.', 1)[-1].isdigit():
            raise ValueError('Gebruik een hostnaam, geen IP-adres.')
    else:
        raise ValueError('Gebruik een hostnaam, geen IP-adres.')
    return host


def _path(value):
    if value == '/':
        return value
    if not isinstance(value, str) or not value.startswith('/') or not 2 <= len(value) <= 255:
        raise ValueError('Gebruik een pad zoals / of /app.')
    if any(not _SEGMENT.fullmatch(s) or s in ('.', '..') for s in value[1:].split('/')):
        raise ValueError('Gebruik hele padsegmenten, zonder afsluitende slash, wildcard of codering.')
    return value


def _port(value, label, lo=1, hi=65_535):
    if isinstance(value, str) and _PORT_VALUE.fullmatch(value):
        value = int(value)
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError(f'{label} moet een heel getal van {lo} tot {hi} zijn.')
    return value


def _choice(value, options, label):
    if not isinstance(value, str) or value not in options:
        raise ValueError(f'Ongeldige {label}.')
    return value


def _id(value):
    if not isinstance(value, str) or not _ROUTE_ID.fullmatch(value):
        raise ValueError('Ongeldige route-ID.')
    return value


def _route_fields(values):
    domain = _host(values.get('domain'))
    path = _path(values.get('path'))
    port = _port(values.get('port'), 'Dienstpoort')
    transport = _choice(values.get('transport'), _TRANSPORT, 'verbinding naar de dienst')
    access = _choice(values.get('access'), _ACCESS, 'toegang')
    edge_port = values.get('edge_port')
    if access in ('local', 'public'):
        if edge_port not in (None, ''):
            raise ValueError('Een directe route heeft geen Tailscale-poort.')
        edge = None
    elif access == 'tailnet':
        edge = _port(edge_port, 'Tailnet-poort', _EDGE_MIN, _EDGE_MAX)
    else:
        edge = _port(edge_port, 'Funnel-poort')
        if edge not in _FUNNEL_PORTS:
            raise ValueError('Gebruik voor Funnel poort 8443 of 10000; 443 blijft onaangeroerd.')
    tls = values.get('tls')
    if access == 'local':
        if tls == 'automatic':
            raise ValueError('Publieke ACME is niet geconfigureerd. Kies intern HTTPS of gebruik Tailscale Funnel.')
        tls = _choice('off' if tls in (None, '') else tls, ('off', 'internal'), 'HTTPS-optie')
    elif access == 'public':
        if '.' not in domain or any(domain == name or domain.endswith('.'+name) for name in _RESERVED_PUBLIC):
            raise ValueError('Publieke HTTPS vereist een eigen publieke DNS-naam.')
        if tls not in (None, '', 'automatic'):
            raise ValueError('Een publieke route moet automatisch een ACME-certificaat beheren.')
        tls = 'automatic'
    else:
        if tls not in (None, '', 'tailscale'):
            raise ValueError('Tailscale regelt het HTTPS-certificaat voor deze route.')
        tls = 'tailscale'
    return dict(domain=domain, path=path, port=port, transport=transport,
                access=access, edge_port=edge, tls=tls)


def _domain_fields(values):
    mode = _choice(values.get('mode', values.get('domain_mode')), _DOMAIN_MODE, 'domeinoptie')
    if 'mode' in values and 'domain_mode' in values and values['mode'] != values['domain_mode']:
        raise ValueError('Er zijn twee verschillende domeinopties opgegeven.')
    return dict(domain=_host(values.get('domain')), mode=mode,
                status='existing' if mode=='existing' else 'registrar_needed')


def _valid_state(state):
    if not isinstance(state, dict) or type(state.get('revision')) is not int or state['revision'] < 0:
        raise ValueError('Ongeldige werkruimteversie.')
    if not isinstance(state.get('routes'), list) or not isinstance(state.get('domains'), list):
        raise ValueError('Ongeldige werkruimte.')
    ids, route_keys, edge_ports, domains = set(), set(), set(), set()
    for r in state['routes']:
        if not isinstance(r, dict):
            raise ValueError('Ongeldige route.')
        rid = _id(r.get('id'))
        if {'id': rid, **_route_fields(r)} != ({'tls': {'local':'off', 'public':'automatic'}.get(r.get('access'), 'tailscale')} | r):
            raise ValueError('De opgeslagen route bevat onverwachte waarden.')
        key = (r['access'], r['domain'], r['path'].casefold())
        if rid in ids or key in route_keys:
            raise ValueError('Voor deze toegang bestaat al een route met deze host en dit pad.')
        ids.add(rid)
        route_keys.add(key)
        if r['edge_port'] is not None:
            if r['edge_port'] in edge_ports:
                raise ValueError('Deze Tailscale-poort is al toegewezen aan een andere route.')
            edge_ports.add(r['edge_port'])
    # Caddy chooses a single certificate automation policy per SNI name.
    internal_hosts = {r['domain'] for r in state['routes'] if r.get('tls') == 'internal'}
    public_hosts = {r['domain'] for r in state['routes'] if r['access'] == 'public'}
    if internal_hosts & public_hosts:
        raise ValueError('Gebruik voor intern HTTPS en publieke ACME verschillende hostnamen.')
    # No protected 443, no recursion through the dedicated managed edge listeners.
    forwarded = {e + _EDGE_BACKEND_OFFSET for e in edge_ports}
    if any(r['port'] in forwarded for r in state['routes']):
        raise ValueError('Een dienstpoort botst met een gereserveerde luisterpoort van Laddy.')
    for d in state['domains']:
        if not isinstance(d, dict) or d != _domain_fields(d) or d['domain'] in domains:
            raise ValueError('Ongeldig of dubbel domein in de werkruimte.')
        domains.add(d['domain'])


def propose(state, form):
    """Return a detached, incremented state from an explicit route/domain action."""
    _valid_state(state)
    if not isinstance(form, dict):
        raise ValueError('Ongeldig formulier.')
    new = deepcopy(state)
    action = form.get('action')
    if action == 'save_route':
        rid = form.get('route_id') or ''
        params = _route_fields(form)
        if rid:
            rid = _id(rid)
            for i, current in enumerate(new['routes']):
                if current['id'] == rid:
                    new['routes'][i] = {'id': rid, **params}
                    break
            else:
                raise ValueError('Deze route bestaat niet.')
        else:
            if form.get('route_id') not in ('', None):
                raise ValueError('Ongeldige route-ID.')
            new['routes'].append({'id': secrets.token_hex(16), **params})
    elif action == 'remove_route':
        rid = _id(form.get('route_id'))
        if not any(r['id'] == rid for r in new['routes']):
            raise ValueError('Deze route bestaat niet.')
        new['routes'] = [r for r in new['routes'] if r['id'] != rid]
    elif action == 'save_domain':
        domain = _domain_fields(form)
        new['domains'] = [d for d in new['domains'] if d['domain'] != domain['domain']] + [domain]
        new['domains'].sort(key=lambda d: d['domain'])
    elif action == 'remove_domain':
        domain = _host(form.get('domain'))
        if not any(d['domain'] == domain for d in new['domains']):
            raise ValueError('Dit domein bestaat niet in de werkruimte.')
        if any(r['domain'] == domain for r in new['routes']):
            raise ValueError('Dit domein is nog in gebruik door een route.')
        new['domains'] = [d for d in new['domains'] if d['domain'] != domain]
    else:
        raise ValueError('Onbekende actie.')
    new['revision'] += 1
    _valid_state(new)
    return new


def ingress(state):
    """Informational edge-to-loopback mappings; never runs Tailscale or opens ports."""
    _valid_state(state)
    return [
        {'route_id': r['id'], 'access': r['access'], 'edge_port': r['edge_port'],
         'backend_port': r['edge_port'] + _EDGE_BACKEND_OFFSET,
         'path': r['path'], 'domain': r['domain']}
        for r in sorted(state['routes'], key=lambda x: x['edge_port'] or 0)
        if r['edge_port'] is not None
    ]


def _proxy_route(route, host=None):
    matcher = {}
    if host:
        matcher['host'] = [host]
    if route['path'] != '/':
        matcher['path'] = [route['path'], route['path'] + '/*']
    else:
        matcher['path'] = ['/*']
    proxy = {'handler': 'reverse_proxy', 'upstreams': [{'dial': f"127.0.0.1:{route['port']}"}]}
    if route['transport'] == 'https':
        # The upstream needs a certificate valid for 127.0.0.1; no insecure skip-verify.
        proxy['transport'] = {'protocol': 'http', 'tls': {}}
    return {'match': [matcher], 'handle': [proxy], 'terminal': True}


def _server(port, routes, *, bind='127.0.0.1'):
    # A rejected hostname/path must never fall back to another site's backend.
    routes = routes + [{'handle': [{'handler': 'static_response', 'status_code': '404'}],
                        'terminal': True}]
    return {'listen': [f'{bind}:{port}'], 'protocols': ['h1', 'h2'],
            'automatic_https': {'disable': True}, 'routes': routes}


def render_caddy(state, caddy_port, admin_port, *, public_http_port=None, public_https_port=None):
    """Create native JSON for the separate managed Caddy.

    No wildcard interface is used unless the installer gives both direct public
    listener ports and the state has explicit public routes. The installer must
    separately configure public TCP 80/443 delivery to those listeners.
    """
    _valid_state(state)
    local, admin = _port(caddy_port, 'Lokale Caddy-poort'), _port(admin_port, 'Beheerpoort')
    if min(local,admin) < 1024 or local == admin:
        raise ValueError('Gebruik twee verschillende niet-bevoorrechte Caddy- en beheerpoorten.')
    edges = ingress(state)
    internal_tls = [r for r in state['routes'] if r.get('tls') == 'internal']
    direct = sorted((r for r in state['routes'] if r['access'] == 'public'),
                    key=lambda r: (r['domain'], -len(r['path']), r['path']))
    listeners = {local, admin}
    if direct:
        if public_http_port is None or public_https_port is None:
            raise ValueError('Direct publiek HTTPS is niet door de installatie ingeschakeld.')
        pub_http = _port(public_http_port, 'Publieke HTTP-poort', 1024)
        pub_https = _port(public_https_port, 'Publieke HTTPS-poort', 1024)
        if pub_http == pub_https or {pub_http, pub_https} & listeners:
            raise ValueError('Publieke luisterpoorten mogen niet samenvallen met andere luisterpoorten.')
        listeners.update((pub_http, pub_https))
    if internal_tls:
        local_tls = _port(local+1, 'Interne HTTPS-poort')
        if local_tls in listeners:
            raise ValueError('De interne HTTPS-poort botst met de beheerpoort.')
        listeners.add(local_tls)
    for edge in edges:
        p = edge['backend_port']
        if p in listeners or edge['edge_port'] in listeners:
            raise ValueError('Een Tailscale-route botst met een Caddy-luisterpoort.')
        listeners.add(p)
    if any(r['port'] in listeners for r in state['routes']):
        raise ValueError('Een dienstpoort botst met een Caddy-luisterpoort.')
    local_routes = sorted((r for r in state['routes'] if r['access']=='local'),
                          key=lambda r: (r['domain'], -len(r['path']), r['path']))
    servers = {'local': _server(local, [_proxy_route(r, r['domain']) for r in local_routes
                                         if r.get('tls', 'off') == 'off'])}
    apps = {'http': {'servers': servers}}
    if internal_tls:
        https_routes = [_proxy_route(r, r['domain']) for r in local_routes if r.get('tls') == 'internal']
        servers['local_https'] = _server(local_tls, https_routes)
        servers['local_https'].update(automatic_https={'disable_redirects': True},
                                      tls_connection_policies=[{}], strict_sni_host=True)
        hosts = sorted({r['domain'] for r in internal_tls})
        apps['tls'] = {'automation': {'policies': [{
            'subjects': hosts, 'issuers': [{'module': 'internal'}],
        }]}}
        apps['pki'] = {'certificate_authorities': {'local': {'install_trust': False}}}
    by_id = {r['id']: r for r in state['routes']}
    if direct:
        http = apps['http']
        http.update(http_port=pub_http, https_port=pub_https)
        redirect = []
        for r in direct:
            redirect_match = _proxy_route(r, r['domain'])['match']
            redirect.append({'match': redirect_match, 'handle': [{
                'handler': 'static_response', 'status_code': '308',
                'headers': {'Location': [f"https://{r['domain']}" + '{http.request.uri}']},
            }], 'terminal': True})
        servers['public_http'] = _server(pub_http, redirect, bind='0.0.0.0')
        servers['public_https'] = _server(
            pub_https, [_proxy_route(r, r['domain']) for r in direct], bind='0.0.0.0')
        servers['public_https'].update(automatic_https={'disable_redirects': True},
                                        tls_connection_policies=[{}], strict_sni_host=True)
        tls = apps.setdefault('tls', {'automation': {'policies': []}})
        tls['automation']['policies'].append({
            'subjects': sorted({r['domain'] for r in direct}),
            'issuers': [{'module': 'acme', 'challenges': {
                'http': {'alternate_port': pub_http},
                'tls-alpn': {'alternate_port': pub_https},
            }}],
        })
    for edge in edges:
        servers[f"edge_{edge['edge_port']}"] = _server(
            edge['backend_port'], [_proxy_route(by_id[edge['route_id']])])
    return {'admin': {'listen': f'127.0.0.1:{admin}'}, 'apps': apps}
