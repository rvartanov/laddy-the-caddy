"""Laddy UI tests use synthetic state only, with no network or production I/O."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from html.parser import HTMLParser

from laddy.ui import render


class Doc(HTMLParser):
    def __init__(self, content):
        super().__init__()
        self.tags = []
        self.forms = []
        self.active_form = None
        self.feed(content)

    def handle_starttag(self, tag, attrib):
        fields = dict(attrib)
        self.tags.append((tag, fields))
        if tag == "form":
            if self.active_form is not None:
                raise AssertionError("Nested form")
            self.active_form = (fields, {})
            self.forms.append(self.active_form)
        if self.active_form and tag in {"input","select","button"} and fields.get("name"):
            self.active_form[1][fields["name"]] = fields

    def handle_endtag(self, tag):
        if tag == "form":
            self.active_form = None


STATE = {"revision": 7, "routes":[
    {"id":'id"<>&', "tls":"tailscale", "domain":"x.localhost", "path":"/api", "port":4430,"access":"tailnet","transport":"https","edge_port":8443},
    {"id":"p","domain":"example.ts.net","path":"/tools","port":8080,"access":"funnel","transport":"http","edge_port":None},
], "domains":[{"domain":"example.nl","mode":"new","status":"registrar_needed"}]}
DISCOVERY = {
    "tools":{"caddy":{"state":"available","available":True,"version":"2.example<script>"}},
    "listeners":[{"port":4430,"protocol":"tcp","bind":"127.0.0.1","process":"demo<svg>"},{"port":39000,"protocol":"udp","bind":"0.0.0.0"}],
    "tailscale":{"available":True,"state":"available","serve_state":"permission_denied","funnel_state":"ok","serve":[],"funnel":[{"host":"node.ts.net","port":443,"path":"/tools","target":"http://127.0.0.1:8080"}],"services":[]},
}
CSRF='csrf"><script>'

class UITests(unittest.TestCase):
    def test_routes_render_fields_and_scope(self):
        html=render(STATE,DISCOVERY,CSRF,page="routes")
        doc=Doc(html)
        save=[f for a,f in doc.forms if f["action"]["value"]=="save_route"]
        self.assertEqual(len(save),3)
        f=save[1]
        for name,value in {"csrf":CSRF,"revision":"7","port":"4430","domain":"x.localhost","path":"/api","edge_port":"8443","route_id":'id"<>&'}.items():
            self.assertEqual(f[name]["value"],value)
        self.assertIn("Route toevoegen",html)
        self.assertIn("tls",f)
        self.assertIn("clients moeten die CA eerst vertrouwen",html)
        self.assertIn("Voor Funnel: 8443 of 10000",html)
        self.assertIn("Privé via Tailscale",html);self.assertIn("Publiek via internet",html)
        self.assertIn('<option value="4430">demo&lt;svg&gt;',html)
        self.assertNotIn('<option value="39000">',html)
        self.assertFalse(any(t=="script" for t,a in doc.tags))
        self.assertTrue(all(a.get("method")=="post" and a.get("action")=="/preview" for a,f in doc.forms))

    def test_domains_distinct_workflows_and_registry(self):
        html=render(STATE,DISCOVERY,CSRF,page="domains")
        forms=Doc(html).forms
        modes=[f["mode"]["value"] for a,f in forms if f["action"]["value"]=="save_domain"]
        self.assertEqual(modes,["existing","new"])
        self.assertIn("Registratie bij een registrar nodig",html)
        self.assertIn("Laddy wijzigt geen DNS",html)
        self.assertIn("Laddy doet geen aankoop",html)

    def test_review_form_explicit_public_confirmation_and_escaping(self):
        preview={"token":'<>&"', "title":"Test", "summary":["<img>"], "diff":"</pre><script>do it</script>","notes":["<svg>"],"public":True}
        html=render(STATE,DISCOVERY,CSRF,"<msg>",preview,page="routes")
        doc=Doc(html)
        self.assertEqual(len(doc.forms),1)
        a,f=doc.forms[0]
        self.assertEqual((a["action"],f["token"]["value"],f["csrf"]["value"]),("/apply",preview["token"],CSRF))
        self.assertEqual(f["ack_public"]["value"],"yes")
        self.assertIn("required",f["ack_public"])
        self.assertFalse(any(t == "script" for t,a in doc.tags))
        self.assertEqual([a.get("src") for t,a in doc.tags if t == "img"], ["/icon.png"])
        self.assertIn("&lt;msg&gt;",html)
        no_public=render(STATE,DISCOVERY,CSRF,preview={**preview,"public":False})
        self.assertNotIn('name="ack_public"',no_public)
        no_token=render(STATE,DISCOVERY,CSRF,preview={"title":"Fout"})
        self.assertNotIn('action="/apply"',no_token)

    def test_discovery_does_not_assert_unknown_is_clear(self):
        html=render(STATE,DISCOVERY,CSRF,page="discovery")
        self.assertFalse(any(t=="script" for t,a in Doc(html).tags))
        self.assertIn("Geen toegang",html);self.assertIn("Funnel · Publiek",html);self.assertIn("node.ts.net",html)
        self.assertIn("2.example&lt;script&gt;",html)
        self.assertNotIn("/apply",html)

    def test_overview_navigation_and_rollback(self):
        html=render(STATE,DISCOVERY,CSRF, page="not-valid")
        doc=Doc(html)
        self.assertIn('<title>Overzicht · Laddy</title>',html)
        self.assertEqual([f["action"]["value"] for a,f in doc.forms],["rollback"])
        active=[a["href"] for t,a in doc.tags if t=="a" and a.get("aria-current")=="page"]
        self.assertEqual(active,["/?page=overview"])
        self.assertIn("Publieke routes",html)

    @unittest.skipUnless(shutil.which("google-chrome"), "Chromium niet beschikbaar")
    def test_mobile_and_desktop_layout(self):
        fixture=render(STATE,DISCOVERY,CSRF,page="routes")
        fixture=fixture.replace("</body>", """
        <script>
        const d=document; const editor=d.querySelector("details");
        editor.querySelector("summary").click();
        const closedOk=editor.open;
        const inputs=[...editor.querySelectorAll("input:not([type=hidden]),select")];
        const controlOk=inputs.every(x=>x.getBoundingClientRect().width>0&&x.getBoundingClientRect().height>=44);
        const overflow=d.documentElement.scrollWidth>innerWidth;
        d.documentElement.dataset.fixtureResult=closedOk&&controlOk&&!overflow?"OK":"FAIL";
        </script></body>""")
        with tempfile.TemporaryDirectory() as working:
            tmp=Path(working)
            p=tmp/"fixture.html";p.write_text(fixture)
            for size, dark in (("390,844", True), ("1360,960", False)):
                with self.subTest(size=size):
                    argv=["google-chrome","--headless","--disable-gpu",
                        "--disable-background-networking","--disable-extensions",
                        "--no-first-run","--disable-sync","--metrics-recording-only",
                        "--host-resolver-rules=MAP * ~NOTFOUND",
                        f"--user-data-dir={tmp / 'profile'}",f"--window-size={size}","--dump-dom"]
                    if dark:
                        argv.append("--force-dark-mode")
                    x=subprocess.run([*argv,p.as_uri()],capture_output=True,check=True,timeout=35,text=True)
                    self.assertIn('data-fixture-result="OK"',x.stdout)

    def test_all_access_modes_and_readonly_pages(self):
        for mode in ("local","tailnet","funnel","public"):
            self.assertIn(f'<option value="{mode}"',render(STATE,DISCOVERY,CSRF,page="routes"))
        active_public={**STATE,"routes":[{**STATE["routes"][0],"access":"public","tls":"automatic"}]}
        self.assertIn("Publieke routes",render(active_public,DISCOVERY,CSRF))
        self.assertIn("Automatisch HTTPS via Caddy",render(active_public,DISCOVERY,CSRF,page="routes"))
        for page in ("overview","routes","domains"):
            self.assertFalse(Doc(render({**STATE,"management_readonly":True},DISCOVERY,CSRF,page=page)).forms)
        self.assertFalse(Doc(render({**STATE,"rollback_available":False},DISCOVERY,CSRF)).forms)
