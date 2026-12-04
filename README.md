# Laddy the Caddy

<img src="laddy/static/laddy-mascot.png" width="180" alt="Laddy, a green pixel mascot holding a wrench and an Ethernet cable">

Laddy is a standalone Linux control panel for traffic that **Laddy owns**. It discovers what is installed, starts its own Caddy instance and lets you add, edit and remove complete routes through guided forms. It never silently imports, edits, restarts or takes over an existing system Caddy, Nginx or Apache. The older Luxor viewer can run alongside it.

## Install on Linux

You need Python 3.10+, Caddy 2.8+ (tested with 2.11.7), and optionally `ss`, systemd and Tailscale. No root privileges or Python runtime dependencies are needed.

Download the repository to a machine that has Caddy on its PATH. From the checkout, run:

    python3 -m laddy

Or install the package in a virtual environment:

    python3 -m venv ~/.local/share/laddy/venv
    ~/.local/share/laddy/venv/bin/pip install .
    ~/.local/share/laddy/venv/bin/laddy

Open **http://127.0.0.1:8877** on the same machine. The username is `laddy`; the generated password is in `~/.local/state/laddy/web-password` (mode 0600). If using a remote machine, use a trusted SSH local forward to this address/port rather than publishing the management UI. Do not proxy the UI through Funnel. Laddy's Caddy administration socket is private and is not on port 2019. An optional **Certificaten** page reads the expiry of public certificates from the app’s own Caddy storage using `openssl` (it does not read keys). For repeated use, install the example user unit in `packaging/laddy.service` under `~/.config/systemd/user/`, then `systemctl --user daemon-reload` and `systemctl --user enable --now laddy`.

## Choose how traffic arrives

| Access | Ingress | Certificate |
| --- | --- | --- |
| Local HTTP | Exact host and path on loopback port 8780 | None; only the same machine can connect |
| Local HTTPS | Exact host and path on loopback port 8781 | Caddy local CA; import its public root certificate into clients you control |
| Private Tailnet | A free configured Tailscale HTTPS device port | Tailscale manages HTTPS for the node's `.ts.net` hostname |
| Funnel | A free port 8443 or 10000 accessible from the internet; 443 is deliberately never taken over | Tailscale manages HTTPS; the backend may still require an app login |
| Direct public HTTPS | Exact custom domain/path; only active after explicit installation and apply | Caddy requests and renews a public ACME certificate |

The default installation is loopback-only. For any route, enter a domain/host, path, local backend port, backend protocol, and access type. Discovery suggests host ports without contacting the backends or scanning a network. HTTPS between the visitor and Laddy is distinct from HTTP(S) between Laddy and the backend. Backends are loopback-only; HTTPS upstream certificate verification is not disabled.

**Internal CA:** The public root certificate may be found below `~/.local/state/laddy/caddy-data/caddy/pki/authorities/local/root.crt` after the first internal HTTPS route has been applied. Do not copy or disclose the signing key. Use a host entry or local DNS to associate the chosen hostname with loopback, and include port 8781 in the browser URL.

**Tailscale:** Start with `python3 -m laddy --tailscale /usr/bin/tailscale`, after enabling HTTPS in your Tailnet and granting the running user only the necessary Tailscale operator rights. Configure Funnel permission in Tailscale beforehand if needed; Laddy does not enable organisation policy for you. Use the actual node hostname and the edge port shown in the route. One managed route per Tailscale edge port. Laddy refuses occupied ports and refuses to delete or overwrite a route that no longer matches an exact previously owned entry. It discovers Tailscale Services when reported by the local client, but does not publish to separate `svc:` Services. Tailscale availability depends on host permissions and the installed CLI.

**Direct public:** Start with both `--public-http-port 18080 --public-https-port 18443` only after you have planned the exposure. The two ports bind IPv4 on all interfaces only when an applicable route is applied. Your router or firewall must direct public ports 80 and 443 to these listeners, and the domain's public DNS must point to the ingress. Do not leave an AAAA record unless you provide working IPv6 delivery. Open only intended ingress, not the management UI or backend. Laddy validates the configuration before activation, but DNS propagation, external reachability, and certificate issuance depend on your network. Inspect Caddy's private log for ACME or bind failures; the app does not label certificate issuance as successful just because configuration was accepted.

**Domains:** The domain register distinguishes a domain you already own from one you still need to register. It does not purchase a domain or modify a registrar/DNS account. The registration screen links to a registrar’s checker. You review the availability and costs there, then complete registration and DNS yourself. The form does not imply a name is available just because the format is valid.

## Check, apply and roll back

1. Choose **Routes** or **Domeinen**. Open an existing entry to edit it or create a new one.
2. Select **Controleer**. Laddy shows a diff, asks Caddy to validate the candidate, and checks Tailscale port conflicts where applicable.
3. Review the change and press **Toepassen**. Opening a route to the internet requires an explicit confirmation.
4. **Terugzetten controleren** previews the previous successful revision; apply it only after review.

The standalone web service is local only; it has a generated management password, same-origin and CSRF checks, expiring one-use previews, an exclusive per-installation lock, and private changes stored in the chosen data directory. App settings do not contain registrar credentials. Laddy journals cross-process changes before attempting them. If recovery cannot be confirmed, it stops its own Caddy and refuses further changes; the pre-existing server is not touched. On restart after an interrupted transaction Laddy starts an empty Caddy and freezes writes. Before clearing the journal, stop Laddy, back up the directory, reconcile only the affected Tailscale mappings with the recorded prior state, and re-create the instance or restore the known prior state offline. Never delete unrelated Tailscale mappings just to clear a conflict.

## Verification

    python3 -m unittest discover -s tests -v
    python3 -m unittest -v

`tests/test_integration.py` starts a temporary isolated app, Caddy and a mock backend, verifies preview/apply, a proxied response, local HTTPS with the isolated CA, and rollback. It never changes the existing router, production Caddy, DNS or Tailscale. Production exposure requires installation-specific acceptance testing.
