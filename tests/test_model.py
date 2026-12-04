import copy
import unittest

from laddy.model import empty_state, ingress, propose, render_caddy


def route(**overrides):
    form = {'action':'save_route','domain':'office.lan','path':'/app','port':'3021',
            'transport':'http','access':'local','edge_port':'','route_id':''}
    return form | overrides


class ModelTests(unittest.TestCase):
    def test_detached_create_update_remove(self):
        old = empty_state()
        state = propose(old, route(domain='Office.LAN'))
        self.assertEqual(old, empty_state())
        self.assertEqual(state['revision'], 1)
        route_id = state['routes'][0]['id']
        self.assertEqual(state['routes'][0]['domain'], 'office.lan')
        before = copy.deepcopy(state)
        edited = propose(state, route(route_id=route_id, path='/new', port=4000))
        self.assertEqual(state, before)
        self.assertEqual(edited['routes'][0]['id'], route_id)
        self.assertEqual(edited['routes'][0]['port'], 4000)
        final = propose(edited, {'action':'remove_route','route_id':route_id})
        self.assertEqual(final['routes'], [])
        self.assertEqual(final['revision'], 3)
        with self.assertRaises(ValueError):
            propose(final, {'action':'remove_route','route_id':route_id})

    def test_domain_catalog_no_purchase_and_route_reference_protected(self):
        state = propose(empty_state(), {'action':'save_domain','domain':'office.lan','mode':'new'})
        self.assertEqual(state['domains'][0]['status'], 'registrar_needed')
        state = propose(state, {'action':'save_domain','domain':'office.lan','domain_mode':'existing'})
        self.assertEqual(state['domains'], [{'domain':'office.lan','mode':'existing','status':'existing'}])
        state = propose(state, route())
        with self.assertRaisesRegex(ValueError, 'in gebruik'):
            propose(state, {'action':'remove_domain','domain':'OFFICE.LAN'})
        with self.assertRaises(ValueError):
            propose(state, {'action':'purchase_domain','domain':'office.lan'})

    def test_injection_and_wildcards_rejected(self):
        attacks = {'domain': ('*.office.lan','site.lan\nother','x.lan:90','https://office.lan',
                              '127.0.0.1','[::1]','office...lan','site.lan.','{http.request.host}'),
                   'path': ('/api*','/a/%2f','/a/..','/a//b','/a/','/a?q=1','/a#x','/\na','/a/{x}','/a\\b'),
                   'port': ('0','65536','80\n','127.0.0.1:90','80;pwd',True),
                   'transport': ('https\n','https://test','ftp'),
                   'access': ('local;','internet'), 'route_id': ('../secret','{x}') }
        for field, values in attacks.items():
            for value in values:
                with self.subTest(field=field,value=value), self.assertRaises(ValueError):
                    propose(empty_state(), route(**{field:value}))

    def test_duplicate_local_paths_are_case_insensitive(self):
        state = propose(empty_state(), route(path='/a/B'))
        with self.assertRaisesRegex(ValueError, 'bestaat al'):
            propose(state, route(path='/A/b',port='4353'))
        self.assertEqual(len(propose(state, route(path='/a/Bee'))['routes']), 2)

    def test_local_order_and_exact_path(self):
        state = empty_state()
        for path in ('/','/api','/api/v2'):
            state = propose(state, route(path=path, transport='https'))
        cfg = render_caddy(state, 18421, 18425)
        srv = cfg['apps']['http']['servers']['local']
        self.assertEqual(cfg['admin']['listen'],'127.0.0.1:18425')
        self.assertEqual(srv['listen'],['127.0.0.1:18421'])
        paths = [r['match'][0]['path'] for r in srv['routes'][:-1]]
        self.assertEqual(paths, [['/api/v2','/api/v2/*'],['/api','/api/*'],['/*']])
        for r in srv['routes'][:-1]:
            self.assertEqual(r['match'][0]['host'], ['office.lan'])
            handle = r['handle'][0]
            self.assertEqual(handle['upstreams'],[{'dial':'127.0.0.1:3021'}])
            self.assertEqual(handle['transport'],{'protocol':'http','tls':{}})
        self.assertEqual(srv['routes'][-1]['handle'][0]['status_code'],'404')

    def test_tailnet_funnel_listeners_are_isolated(self):
        state = propose(empty_state(), route())
        state = propose(state, route(access='tailnet', edge_port='8445', path='/tail'))
        state = propose(state, route(access='funnel', edge_port='8443', path='/public'))
        edges = ingress(state)
        self.assertEqual([x['backend_port'] for x in edges], [28443,28445])
        self.assertEqual([x['edge_port'] for x in edges], [8443,8445])
        self.assertEqual([r['tls'] for r in state['routes']], ['off','tailscale','tailscale'])
        servers = render_caddy(state,18421,18425)['apps']['http']['servers']
        self.assertEqual(servers['edge_8443']['listen'],['127.0.0.1:28443'])
        self.assertEqual(servers['edge_8443']['routes'][0]['match'],[{'path':['/public','/public/*']}])
        self.assertEqual(servers['edge_8445']['routes'][0]['match'],[{'path':['/tail','/tail/*']}])
        self.assertEqual(servers['local']['routes'][0]['match'][0]['path'],['/app','/app/*'])
        self.assertNotIn('tls_connection_policies',servers['edge_8443'])
        with self.assertRaises(ValueError):
            propose(state, route(access='funnel',edge_port='443'))
        with self.assertRaisesRegex(ValueError,'toegewezen'):
            propose(state, route(access='tailnet',edge_port='8443',path='/clash'))
        with self.assertRaises(ValueError):
            propose(state, route(access='tailnet',edge_port='65535'))
        with self.assertRaises(ValueError):
            propose(state, route(access='local',edge_port='8444'))
        with self.assertRaises(ValueError):
            propose(state, route(access='tailnet',edge_port='8444',tls='internal'))

    def test_prevent_listener_self_loop_and_port_collision(self):
        state = propose(empty_state(), route(port='18421'))
        with self.assertRaises(ValueError):
            render_caddy(state,18421,18425)
        with self.assertRaises(ValueError):
            render_caddy(empty_state(),18421,18421)
        with self.assertRaises(ValueError):
            propose(empty_state(),route(port='28443',access='funnel',edge_port='8443'))
        state = propose(empty_state(),route(access='funnel',edge_port='8443'))
        with self.assertRaises(ValueError):
            render_caddy(state,28443,18425)

    def test_local_https_internal_only_no_trust_install(self):
        state = propose(empty_state(),route(tls='internal'))
        cfg = render_caddy(state,18421,18425)
        servers = cfg['apps']['http']['servers']
        self.assertNotIn('match',servers['local']['routes'][0])
        self.assertEqual(servers['local_https']['listen'],['127.0.0.1:18422'])
        self.assertEqual(servers['local_https']['routes'][0]['match'][0]['host'],['office.lan'])
        self.assertEqual(servers['local_https']['automatic_https'],{'disable_redirects':True})
        self.assertTrue(servers['local_https']['strict_sni_host'])
        self.assertEqual(cfg['apps']['tls']['automation']['policies'],
                         [{'subjects':['office.lan'],'issuers':[{'module':'internal'}]}])
        self.assertFalse(cfg['apps']['pki']['certificate_authorities']['local']['install_trust'])
        with self.assertRaises(ValueError):
            render_caddy(state,18421,18422)
        with self.assertRaises(ValueError):
            propose(state,route(tls='automatic'))

    def test_direct_https_requires_explicit_installer_ports(self):
        state = propose(empty_state(),route(domain='office.samplesite.nl',access='public'))
        with self.assertRaisesRegex(ValueError,'niet door de installatie'):
            render_caddy(state,18421,18425)
        with self.assertRaises(ValueError):
            render_caddy(state,18421,18425,public_http_port=80,public_https_port=443)
        cfg = render_caddy(state,18421,18425,public_http_port=18880,public_https_port=18843)
        servers = cfg['apps']['http']['servers']
        self.assertEqual(servers['local']['listen'],['127.0.0.1:18421'])
        self.assertEqual(servers['public_https']['listen'],['0.0.0.0:18843'])
        self.assertEqual(servers['public_http']['listen'],['0.0.0.0:18880'])
        self.assertEqual(servers['public_https']['routes'][0]['match'],
                         [{'host':['office.samplesite.nl'],'path':['/app','/app/*']}])
        self.assertEqual(servers['public_http']['routes'][0]['handle'][0]['headers']['Location'],
                         ['https://office.samplesite.nl{http.request.uri}'])
        self.assertEqual(cfg['apps']['tls']['automation']['policies'][0]['issuers'][0]['module'],'acme')
        self.assertEqual(ingress(state),[])
        for domain in ('local','office.test','office.example.org','127.0.0.1','office.home.arpa'):
            with self.subTest(domain=domain), self.assertRaises(ValueError):
                propose(empty_state(),route(domain=domain, access='public'))
        with self.assertRaisesRegex(ValueError,'verschillende hostnamen'):
            propose(state,route(domain='office.samplesite.nl',tls='internal'))

if __name__ == '__main__':
    unittest.main()
