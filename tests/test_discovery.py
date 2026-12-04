from unittest import TestCase
from unittest.mock import patch

from laddy import discovery as d


class ListenersTest(TestCase):
    def test_ss_rows_no_process_args_or_pids(self):
        rows = d.parse_listeners(
            'tcp LISTEN 0 64 127.0.0.1:8080 0.0.0.0:* users:(("caddy",pid=12345,fd=8))\n'
            'tcp LISTEN 0 128 [fd11::2%testdial]:8443 [::]:* owners tagged weird\n'
            'udp UNCONN 0 0 *:5353 *:*\n'
            'tcp ESTAB 0 12 127.0.0.1:8000 127.0.0.1:5675\n'
            'udp UNCONN 0 0 file:88 *:*\n'
            'tcp LISTEN 0 64 127.0.0.1:99999 0.0.0.0:*\n'
        )
        self.assertEqual(len(rows),3)
        self.assertEqual(rows[1],{"bind":"127.0.0.1","port":8080,"protocol":"tcp","process":"caddy"})
        self.assertEqual(rows[2]["bind"],"fd11::2%testdial")
        self.assertIsNone(rows[2]["process"])
        self.assertNotIn("12345",str(rows))
        self.assertNotIn("tagged",str(rows))

    def test_unit_state_not_private_unit_names(self):
        raw = 'caddy-example.service loaded active running ignored\nhttpd.service loaded inactive dead ignored\n'
        self.assertEqual(d._unit_states(raw),{"caddy":"active","apache":"inactive"})


class TailscaleTest(TestCase):
    def test_scope_and_redaction(self):
        cfg={
            "TCP":{"443":{"TCPForward":"127.0.0.1:18083"},
                   "8443":{"HTTPS":True}},
            "Web":{"server.test:8443":{"Handlers":{
                "/garmin/the-secret":{"Proxy":"https://user:password@localhost:18084/api/secret-part?secret=value"},
                "/file":{"Path":"/private/path"},
                "/text":{"Text":"secret response"}}}},
            "AllowFunnel":{"server.test:443":True, "server.test:8443":False},
            "Foreground":{"opaque-token":{"TCP":{"8080":{"HTTP":True}},
                "Web":{"server.test:8080":{"Handlers":{"/":{"Proxy":"http://localhost:18085"}}}}}},
        }
        rows=d._routing_rows(cfg)
        self.assertEqual(len(rows),5)
        self.assertEqual(rows[0],{"host":"server.test","port":443,"protocol":"tcp","path":"",
                                  "target":"127.0.0.1:18083","kind":"forward","scope":"public"})
        self.assertEqual(rows[1]["protocol"],"http")
        match=next(r for r in rows if r["path"].startswith("/garmin"))
        self.assertEqual(match["scope"],"tailnet")
        self.assertEqual(match["path"],"/garmin/[redacted]")
        self.assertEqual(match["target"],"https://localhost:18084/api/[redacted]")
        for secret in ("the-secret","password","secret-part","secret response","/private/path","opaque-token","secret=value"):
            self.assertNotIn(secret,str(rows))

    def test_services_include_control_advertised_and_no_state_claim(self):
        cfg={'version':'0.0.1','services':{
            "svc:staged":{"endpoints":{"tcp:8443":"https://localhost:18084"},"advertised":False},
            "svc:configured":{"endpoints":{"tcp:80-81":"tcp://localhost:18085"}},
            "svc:tunnel":{"endpoints":{"*":"TUN"}},
            "not a service":{"endpoints":{}},
        }}
        status={"Self":{"CapMap":{"service-host":[{"svc:control":["private-value"]}]}}}
        x=d._service_rows(cfg,{"Services":{"svc:legacy":{}}},status)
        rows={r["name"]:r for r in x}
        self.assertEqual(len(rows),5)
        self.assertTrue(rows["svc:configured"]["advertised"])
        self.assertEqual(rows["svc:configured"]["endpoints"][0]["port_end"],81)
        self.assertTrue(rows["svc:control"]["advertised"])
        self.assertIsNone(rows["svc:legacy"]["advertised"])
        self.assertFalse(rows["svc:staged"]["advertised"])
        self.assertEqual(rows["svc:tunnel"]["endpoints"][0]["protocol"],"tun")
        self.assertNotIn("private-value",str(rows))

    def test_missing_and_inaccessible_are_not_unconfigured(self):
        self.assertEqual(d._discovery_tailscale(None)["serve_state"],"unavailable")
        with patch.object(d,"_json_command",return_value=("inaccessible",{})):
            r=d._discovery_tailscale("/fixed/tailscale")
        self.assertEqual(r["state"],"inaccessible")
        self.assertEqual(r["serve_state"],"inaccessible")
        self.assertEqual(r["services_state"],"inaccessible")
        self.assertEqual(r["services"],[])
        with patch.object(d,"_json_command",side_effect=[
            ("available",{"BackendState":"Running"}),("available",{}),("available",{}),
            ("unsupported",{}),
        ]):
            r=d._discovery_tailscale("/fixed/tailscale")
        self.assertEqual(r["serve_state"],"unconfigured")
        self.assertEqual(r["funnel_state"],"unconfigured")
        self.assertEqual(r["services_state"],"unsupported")

    def test_only_fixed_commands(self):
        def fake_bin(name):
            return "/fixed/"+name if name in ("ss","systemctl","tailscale","nginx") else None
        def fake_run(path,*args):
            if path=="/fixed/ss":
                self.assertEqual(args,("-H","-ltnup"))
                return "available","tcp LISTEN 0 64 127.0.0.1:8080 *:*"
            if path=="/fixed/systemctl":
                self.assertEqual(args[:6],("list-units","--type=service","--all","--plain","--no-legend","--no-pager"))
                return "available","nginx.service loaded active running status"
            self.assertEqual(path,"/fixed/tailscale")
            self.assertIn(args,{("serve","status","--json"),("funnel","status","--json"),
                                ("serve","get-config","--all"),("status","--json","--peers=false")})
            return "available",'{"BackendState":"Running","Version":"1.0.0"}' if args[0]=="status" else '{}'
        with patch.object(d,"_binary",side_effect=fake_bin),patch.object(d,"_run",side_effect=fake_run):
            r=d.discover()
        self.assertEqual(r["tools"]["nginx"]["state"],"active")
        self.assertEqual(r["tools"]["tailscale"]["version"],"1.0.0")
        self.assertEqual(r["listeners"][0]["port"],8080)
