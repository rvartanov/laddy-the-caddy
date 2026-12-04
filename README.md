# Laddy the Caddy

**English** · [Nederlands](README.nl.md)

**Current release: Laddy 0.1 beta.** Validate in a test setup before routing production traffic.

**A [MegaVibe](https://megavibe.nl/) project.** A Linux control panel for Caddy routes you actually own.

<img src="laddy/static/laddy-mascot.png" width="180" alt="Laddy, a green pixel mascot holding a wrench and an Ethernet cable">

Laddy runs and manages **its own Caddy instance**. Use its guided web interface to find local services, build a route, review what will change, and apply it. Choose English or Dutch in **Settings → Language** (**Instellingen → Taal**). Your system Caddy, Nginx or Apache stays independent. Laddy does not import, replace or restart it.

**Start here:** [Five-minute local demo](docs/quickstart.md) · [Install and operate](docs/operations.md) · [Security](SECURITY.md) · [Release notes](CHANGELOG.md)

## Install on Linux

You need Python 3.10+ and Caddy on your `PATH` (current test baseline: Caddy 2.11.7). Optional: `ss` for listener discovery, OpenSSL for local certificate inspection, systemd for a persistent user service, and Tailscale for Serve/Funnel. The app has no Python runtime dependencies and does not need root.

From a checkout or extracted source archive:

```sh
python3 -m laddy
```

Open **http://127.0.0.1:8877** on that machine. Sign in as `laddy` with the generated password in `~/.local/state/laddy/web-password`. Change the username with `laddy set-username NAME` and rotate the password with `laddy reset-password`. For remote use, [use an SSH tunnel or an explicitly configured private Serve route](docs/operations.md#remote-management). Never expose the management UI through Funnel or public DNS.

To install the `laddy` command, run this from the source directory instead:

```sh
python3 -m venv ~/.local/share/laddy/venv
~/.local/share/laddy/venv/bin/python -m pip install .
~/.local/share/laddy/venv/bin/laddy
```

For repeat use, see the [systemd user unit](docs/operations.md#run-as-a-user-service). This quick start installs from source, not a package registry.

## Select the right ingress

| Access | Who can connect? | HTTPS |
| --- | --- | --- |
| Local HTTP | The same machine, on loopback | None |
| Local HTTPS | The same machine, on loopback | Caddy's local CA. Trust the CA on clients you control. |
| Private Tailnet | Clients allowed by your Tailnet policy | Tailscale manages HTTPS for the node's `.ts.net` hostname. |
| Public Funnel | Anyone on the internet. Laddy uses port 8443 or 10000 and leaves 443 alone. | Tailscale manages HTTPS. |
| Direct public | Anyone on the internet who can reach the configured ingress | Caddy requests and renews ACME certificates for your domain. Working public DNS and port delivery are required. |

The default installation is **loopback-only**. Both Tailscale publishing and direct public HTTPS are opt-in. The route form separates client HTTPS from the HTTP(S) transport to your backend on `127.0.0.1`.

**Routes:** choose the hostname, path, backend port and protocol, then the access type. Discovery suggests local listening ports without probing backends or scanning a network. Preview checks Caddy validation and relevant Tailscale ownership before showing the changes. Public routes require explicit confirmation on apply.

**Domains:** add a domain you manage or record a name you still need to register. Laddy does not buy domains, contact a registry for availability, change DNS or store registrar credentials. You complete registration and DNS yourself.

**Certificates:** see how HTTPS is managed and, with OpenSSL, the expiry of a Caddy certificate found in Laddy's own storage. Tailscale expiry is not read. A valid configuration is not proof of public reachability or certificate issuance.

**Rollback:** preview the previous successful revision before restoring it. Laddy keeps one rollback point. [Read the recovery notes](docs/operations.md#rollback-and-recovery) before configuring anything public.

## Scope of the first release

- Standalone Linux service, English/Dutch web interface, light/dark theme, and a terminal-style Laddy mascot. <img src="laddy/static/laddy-icon.png" width="24" height="24" alt="Laddy favicon">
- Loopback targets only. Laddy is not a general-purpose Caddyfile editor, a DNS manager, or a full Tailscale control plane.
- Tailscale Services can be discovered when the client reports them, but Laddy does not advertise or edit `svc:` Services. Serve/Funnel are limited to exact, app-owned mappings on dedicated ports.
- Tests cover a real isolated Caddy instance over local HTTP and local-CA HTTPS, configuration preview, apply and rollback. Public ACME and Tailscale publishing still need acceptance testing in your own environment.

## Develop or report an issue

```sh
python3 -m unittest discover -s tests -v
```

Read [how to contribute](CONTRIBUTING.md) and [how to report a security issue privately](SECURITY.md). Do not include production state, logs or credentials in issue reports.
