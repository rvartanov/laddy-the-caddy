# Changelog

## 0.1.0 beta 5

- Keep an active private HTTPS session when following the dashboard link from another site; exact-origin and form token checks still protect submissions.

Nederlands: je sessie blijft geldig wanneer je Laddy via een link op een andere site opnieuw opent. De formulierbeveiliging blijft actief.

## 0.1.0 beta 4

- Show a normal mobile-friendly sign-in page on the approved private HTTPS route instead of a browser Basic prompt. The existing credentials, device allowlist, local Basic sign-in and public exposure policy are unchanged.
- Normalize the default HTTPS port when comparing browser host and origin.

Nederlands: de afgeschermde HTTPS-ingang krijgt een mobiel aanmeldformulier. Je bestaande gebruikersnaam en wachtwoord blijven gelden. Lokale Basic-aanmelding, apparaatcontrole en publieke toegang blijven ongewijzigd. De standaardpoort voor HTTPS wordt correct vergeleken.

## 0.1.0 beta 3

- Fixed same-origin browser forms that could be rejected with “Invalid origin”, including the language switch. The exact-origin and CSRF checks are unchanged.

Nederlands: de taalwissel wordt niet meer afgewezen als ongeldige herkomst bij een formulier op dezelfde website. Beveiligingscontroles blijven actief.

## 0.1 beta (0.1.0b1)

- Management remains loopback-only by default; optional Tailscale Serve access requires exact HTTPS ingress, trusted devices and the existing username/password. Added hot password reset and username changes via CLI.

First public release of Laddy the Caddy, a MegaVibe project.

- Standalone Linux service with a guided English and Dutch web console and optional systemd user unit.
- Add, edit and remove complete hostname/path routes to loopback services. Review a diff, validate with Caddy, explicitly apply, and roll back one successful revision.
- Read-only discovery of proxy tools, listening ports and Tailscale exposure where local tooling permits.
- Local HTTP, local-CA HTTPS, opt-in Tailscale Serve/Funnel and opt-in direct public HTTPS with Caddy ACME.
- A domain planning register that separates an existing domain from a name still to register; it makes no purchase, availability or DNS changes.
- Certificate information from Laddy's own Caddy storage, with no expiry lookup for Tailscale-managed certificates.
- Laddy's phosphor-green app icon and full-body mascot.

The release test baseline includes isolated Caddy 2.11.7, an offline mock backend, rendered mobile/desktop views when Chromium is available, and local HTTP/HTTPS integration. Tailscale and public ACME are installation-dependent and should be accepted on the intended host and network before exposure.

See the [README](README.md) and [operator guide](docs/operations.md) for setup, limits and recovery.
