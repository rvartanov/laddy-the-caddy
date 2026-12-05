"""Laddy UI tests use synthetic state only, with no network or production I/O."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from html.parser import HTMLParser

from laddy.ui import render, signin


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
    def test_signin_mobile_fields_in_keyboard_order(self):
        for lang, title, user, password, submit in (
                ("en", "Sign in to Laddy", "Username", "Password", "Sign in"),
                ("nl", "Inloggen bij Laddy", "Gebruikersnaam", "Wachtwoord", "Inloggen")):
            html = signin(lang, CSRF, 200)
            doc = Doc(html)
            self.assertIn(f'<html lang="{lang}">', html)
            self.assertIn(f"<h1>{title}</h1>", html)
            self.assertIn("width=device-width", html)
            self.assertIn(f"<label>{user}<input", html)
            self.assertIn(f"<label>{password}<input", html)
            self.assertIn(f">{submit}</button>", html)
            (form, fields), = doc.forms
            self.assertEqual(form, {"method": "post", "action": "/login"})
            self.assertEqual(list(fields), ["csrf", "username", "password"])
            self.assertEqual(fields["csrf"]["type"], "hidden")
            controls = [(tag, a) for tag, a in doc.tags if tag in ("input", "button") and a["type"] != "hidden"]
            self.assertEqual([a["type"] for tag, a in controls], ["text", "password", "submit"])
            for name, completion, hint in (("username", "username", "next"), ("password", "current-password", "go")):
                self.assertEqual(fields[name]["autocomplete"], completion)
                self.assertEqual(fields[name]["enterkeyhint"], hint)
                self.assertNotIn("value", fields[name])
            self.assertNotIn("tabindex", html)
            self.assertNotIn("<script", html)
            self.assertNotIn("href=", html)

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
        # There is one current link in each mutually exclusive responsive menu.
        self.assertEqual(active,["/?page=overview","/?page=overview"])
        self.assertIn("Publieke routes",html)

    def test_house_shell_theme_and_no_external_assets(self):
        default=Doc(render(STATE,DISCOVERY,CSRF))
        self.assertEqual([a for t,a in default.tags if t=="html"], [{"lang":"nl"}])
        self.assertEqual([a.get("class") for t,a in default.tags if t=="header"],["ds-top"])
        self.assertEqual([a.get("class") for t,a in default.tags if t=="nav"],["ds-nav","ds-nav-mobile"])
        self.assertEqual([a.get("class") for t,a in default.tags if t=="main"],["ds-main"])
        self.assertFalse(any(t=="script" for t,a in default.tags))
        for mode in ("light","dark"):
            forced=Doc(render(STATE,DISCOVERY,CSRF,theme=mode))
            self.assertEqual([a.get("data-theme") for t,a in forced.tags if t=="html"],[mode])
        bad=Doc(render(STATE,DISCOVERY,CSRF,theme='dark" onload="bad'))
        self.assertEqual([a for t,a in bad.tags if t=="html"], [{"lang":"nl"}])

    @unittest.skipUnless(shutil.which("google-chrome"), "Chromium niet beschikbaar")
    def test_mobile_and_desktop_layout(self):
        fixture=render(STATE,DISCOVERY,CSRF,page="routes")
        fixture=fixture.replace("</body>", """
        <script>
        const d=document; const css=e=>getComputedStyle(e);
        const editor=d.querySelector(".ds-main details");
        editor.querySelector("summary").click();
        const closedOk=editor.open;
        const inputs=[...editor.querySelectorAll("input:not([type=hidden]),select")];
        const controlOk=inputs.every(x=>x.getBoundingClientRect().width>0&&x.getBoundingClientRect().height>=44);
        const overflow=d.documentElement.scrollWidth>innerWidth;
        const desktop=d.querySelector(".ds-nav"), mobile=d.querySelector(".ds-nav-mobile");
        const small=matchMedia("(max-width:600px)").matches;
        const show=el=>el.getClientRects().length > 0;
        const current=small?mobile.querySelector("[aria-current=page]"):desktop.querySelector("[aria-current=page]");
        const navOk=small?show(mobile)&&!show(desktop)&&show(current)&&
            [...mobile.querySelectorAll("a")].every(x=>x.getBoundingClientRect().height>=44)
          : show(desktop)&&!show(mobile)&&!show(current);
        const group=d.querySelector(".ds-nav-menu.ds-current");
        group.querySelector("summary").click();
        const disclosed=small || show(current);
        const sticky=css(d.querySelector("header")).position==="sticky";
        const dark=matchMedia("(prefers-color-scheme: dark)").matches;
        const palette=css(d.body).backgroundColor===(dark?"rgb(16, 27, 34)":"rgb(244, 246, 245)");
        d.documentElement.dataset.fixtureResult=closedOk&&controlOk&&!overflow&&navOk&&disclosed&&sticky&&palette?"OK":"FAIL";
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

    def test_both_languages_cover_all_pages(self):
        from laddy.ui_strings import CATALOGS
        self.assertEqual(CATALOGS["nl"].keys(),CATALOGS["en"].keys())
        self.assertGreater(len(CATALOGS["nl"]),130)
        for lang, headings in (
            ("nl", {"overview":"Overzicht","routes":"Routes","domains":"Domeinen","discovery":"Ontdekken","certificates":"Certificaten","settings":"Instellingen"}),
            ("en", {"overview":"Overview","routes":"Routes","domains":"Domains","discovery":"Discovery","certificates":"Certificates","settings":"Settings"}),
        ):
            for page,title in headings.items():
                with self.subTest(lang=lang,page=page):
                    html=render(STATE,DISCOVERY,CSRF,page=page,lang=lang)
                    doc=Doc(html)
                    self.assertIn(f'<h1>{title}</h1>',html)
                    self.assertEqual([a.get("lang") for t,a in doc.tags if t=="html"],[lang])
                    self.assertEqual([a.get("aria-label") for t,a in doc.tags if t=="nav"],
                                     ["Hoofdnavigatie" if lang=="nl" else "Main navigation"]*2)
                    self.assertEqual(any(a["action"]=="/language" for a,f in doc.forms),page=="settings")

    def test_language_form_does_not_touch_route_configuration(self):
        doc=Doc(render(STATE,DISCOVERY,CSRF,page="settings",lang="en"))
        a,f=doc.forms[0]
        self.assertEqual(len(doc.forms),1)
        self.assertEqual(a,{"method":"post","action":"/language"})
        self.assertEqual(set(f),{"csrf","lang"})
        self.assertEqual(f["csrf"]["value"],CSRF)
        selected=[a["value"] for t,a in doc.tags if t=="option" and "selected" in a]
        self.assertEqual(selected,["en"])
        active=[a["href"] for t,a in doc.tags if t=="a" and a.get("aria-current")=="page"]
        self.assertEqual(active,["/?page=settings"])
        fallback=render(STATE,DISCOVERY,CSRF,page="settings",lang='evil"><svg')
        self.assertIn('<html lang="nl">',fallback)
        self.assertNotIn('evil',fallback)

    def test_english_covers_security_scope_https_and_dynamic_certificates(self):
        for phrase in ("Public on the internet","Private via Tailscale","clients must first trust this CA",
                       "The app’s own protocol","Port 443 is left untouched"):
            self.assertIn(phrase,render(STATE,DISCOVERY,CSRF,page="routes",lang="en"))
        cert={**STATE,"certificates":[
            {"domain":"app.example.org","issuer":"Caddy · lokale CA","state":"Geldig in Caddy-opslag","expires":"2030-01-03 15:06 UTC"},
            {"domain":"node.example.org","issuer":"Tailscale","state":"Door Tailscale beheerd; vervaldatum niet uitgelezen","expires":""},
        ]}
        en=render(cert,DISCOVERY,CSRF,page="certificates",lang="en")
        for phrase in ("Caddy · local CA","Valid in Caddy storage","expiration not checked","3-1-2030 15:06 UTC"):
            self.assertIn(phrase,en)
        self.assertNotIn("Geldig",en)
        self.assertIn("Access denied",render(STATE,DISCOVERY,CSRF,page="discovery",lang="en"))
        html=render(STATE,DISCOVERY,CSRF,preview={"token":"fixture","public":True,"notes":["A server-localised note"]},lang="en")
        self.assertIn("I confirm this change can make a service publicly accessible.",html)
        self.assertIn("A server-localised note",html)
        self.assertEqual([f["ack_public"]["value"] for a,f in Doc(html).forms],["yes"])
