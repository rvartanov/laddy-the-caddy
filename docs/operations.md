# Install and operate Laddy

**English** · [Nederlands](operations.nl.md)

Read the [local demo](quickstart.md) first. Use a dedicated, unprivileged Linux account with exclusive access to its state directory. Keep Caddy and optional tools on a trusted executable path. Verify tool versions against the [release notes](../CHANGELOG.md). Do not run Laddy as root or as an existing reverse proxy's service account.

## Default ports and files

| Item | Default or location | Reach |
| --- | --- | --- |
| Management UI | `127.0.0.1:8877` | Loopback only; authenticated |
| Managed local HTTP | `127.0.0.1:8780` | Loopback only |
| Managed local HTTPS | `127.0.0.1:8781` | Loopback only; when configured |
| Caddy admin API | `admin.sock` inside the data directory | Private Unix socket |
| Laddy state | `~/.local/state/laddy` | Owner only, mode 0700 |
| Log and settings | `caddy.log`, `state.json`, `previous.json` | Private; may expose service details |
| Management credential | `web-password` | Private; mode 0600 |
| Custom management username | `web-username` | Private; mode 0600. If absent, the username is `laddy`. |
| Certificate storage | `caddy-data/` | Private; contains signing and site keys |

Run `python3 -m laddy --help` or `laddy --help` for `--data`, `--port`, `--proxy-port` and optional ingress flags. Choose distinct unused high ports. Local HTTPS always uses the configured local HTTP port plus one. For a route to work, its backend must be reachable at `127.0.0.1:<port>`; entering a path narrows matching but does not strip the prefix or rewrite the app.

If an upstream uses HTTPS, keep certificate verification enabled and ensure its certificate is trusted and valid for the loopback connection. Do not confuse upstream HTTPS with the certificate presented by Laddy to your browser.

## Remote management

Keep the UI bound to loopback. On a trusted client, sign into your own host over SSH and forward the **same local and remote port**:

```sh
ssh -N -L 127.0.0.1:8877:127.0.0.1:8877 operator@host.example
```

Replace the placeholder login and hostname. Open **http://127.0.0.1:8877** on the client. The app expects the exact loopback Host/Origin for the configured management port; `localhost` and an arbitrary browser-facing reverse proxy are not equivalent. Do not publish this UI via Caddy, Funnel, a LAN bridge or a port forward from the internet. Place backends on the same host's loopback when possible; a management VLAN can restrict which clients may reach SSH but does not widen Laddy's allowed origins.


Optional private Tailscale management is a separate, explicitly enabled ingress. Run the app with `--trusted-serve-host AUTHORITY --trusted-device-file FILE`. `AUTHORITY` is the exact lowercase HTTPS hostname delivered by Serve; append the port only if not 443 (an explicit :443 is normalized). Store one authorised Tailscale IPv4/IPv6 address per line in an owner-only regular 0600 file, outside Git. Point only that private Serve HTTPS route at the management loopback port. The app checks the allowlist and forwarded headers, rejects Funnel, still requires a management login, and accepts form submissions only from the matching HTTPS origin. It is not safe to substitute another proxy or use a public ingress.

Open the private HTTPS tile and choose **Sign in** with your existing Laddy management username and password. The page uses your saved language or browser language. In **Settings**, choose **Sign out** to end the session. A session lasts up to one hour and ends when Laddy restarts or the management credentials change. After five failed sign-ins from one allowed device address, try again in one minute. Direct loopback and clients that send a valid Basic Authorization header still use the existing credentials.

### Change management credentials

```sh
laddy set-username operator
laddy reset-password
```

Append `--data PATH` to either command for a non-default state directory. Both changes take effect without restarting. Password reset generates a fresh password, stores it privately, and prints only where to find it. Review which addresses are allowed when changing devices.

## Run as a user service

Install the virtual environment at the path shown in the [README](../README.md#install-on-linux). From the repository:

```sh
install -Dm644 packaging/laddy.service ~/.config/systemd/user/laddy.service
systemctl --user daemon-reload
systemctl --user enable --now laddy.service
systemctl --user status laddy.service
```

Inspect startup failures with `journalctl --user -u laddy.service -n 50` locally. Keep credentials and configuration out of paste sites and tickets. If you need a service to run without a login session, check your distribution's systemd user-session policy with an administrator. The provided unit does not request public ingress or Tailscale publishing.

To use custom flags, edit the unit or a user drop-in. A systemd drop-in must clear the original `ExecStart=` before setting a new one. Do not run the service and a foreground command against the same directory.

## Optional ingress

### Tailscale Serve and Funnel

Enable only for a suitable, operator-controlled node. First verify HTTPS is enabled in the Tailnet and grant the Laddy process user only the necessary Tailscale operator rights. Funnel also requires the appropriate Tailnet policy. Laddy does not enable organisation policy for you.

```sh
laddy --tailscale /usr/bin/tailscale
```

Use the node's actual `.ts.net` hostname and select a dedicated unused edge port. Private **Tailnet** access is restricted by Tailscale policy. **Funnel** on 8443 or 10000 exposes the route to anyone who can reach the URL; keep backend authentication when required. Laddy does not touch port 443, and refuses to replace occupied mappings or to remove mappings it cannot identify as exactly app-owned. Only one Laddy route can occupy an edge port. Review discovery before making changes and test the actual access policy from an authorised and unauthorised client as appropriate.

### Direct public HTTPS

Only use this mode on a host and network you are authorised to expose. Plan DNS and firewall rules first, and start with both public listener options set:

```sh
laddy --public-http-port 18080 --public-https-port 18443
```

1. Set public DNS for your own hostname (for example `app.example.org`, which is only a placeholder here). Do not advertise an IPv6 record unless you provide working IPv6 delivery to the intended ingress.
2. Arrange delivery of public TCP 80/443 to the configured high ports from your controlled router or ingress. The two listeners bind IPv4 on all interfaces only when an applicable route is applied. Limit firewall/NAT to the intended ingress. Do not forward the UI or the backend.
3. Preview and apply the **Public via Caddy** route. Confirm that you intend internet access. This can trigger public ACME issuance for the configured hostname.
4. Verify the TLS certificate and the application response from a separate client. A successful apply means only that Laddy loaded the configuration. If issuance fails, check **Certificates**, Caddy's private log, DNS and reachability. Laddy cannot fix a registrar, firewall, conflicting proxy, or ACME rate limit for you.

If your site uses an existing public proxy, plan the listener and hostname ownership before enabling this mode. Laddy does not modify existing reverse proxies.

### Local HTTPS

The local Caddy CA is not a public certificate authority. When using it for a service you control, verify the CA's identity out of band and import only the public root certificate into clients you control. The default root certificate is `~/.local/state/laddy/caddy-data/caddy/pki/authorities/local/root.crt`; if `--data` changes the directory, use that directory instead. Never copy or share the private CA key. The [local demo](quickstart.md#4-try-local-https-and-rollback) shows a curl check without changing your trust store.

## Rollback and recovery

**Routine revert:** Open **Overview → Review rollback** to preview the previous successful revision. Apply only after review. This is a one-revision checkpoint, not a backup or revision history.

**Failed apply:** Laddy attempts to restore its prior Caddy config and exact owned Tailscale mappings. If restoration cannot be confirmed, it stops its own Caddy and pauses writes. If a transaction was interrupted, it retains `pending.json` and starts its own Caddy empty. Your system Caddy is separate. A conflicting or drifted edge mapping can also suspend management.

**Recover safely:**

1. Stop **only** the affected Laddy instance. Back up its full private state directory to owner-only storage. Preserve `pending.json` before reviewing and do not attach it to any public report.
2. Compare the journal's `old` and `candidate` revisions with `state.json` and the current Tailscale status. Check which exact app-owned mappings, if any, changed. Leave unrelated routes and organisation policy alone. Do not proceed if you cannot establish ownership.
3. Reconcile only the known affected mappings to the chosen known-good state. Restore the matching state snapshot or start a clean, isolated instance as appropriate. Confirm the snapshot, ownership, permissions and intended listener ports **before** moving the old journal aside. If uncertain, preserve the paused instance and ask a qualified operator to review it.
4. Start Laddy with the same intended flags and verify both denied and permitted access. Recheck public DNS and TLS separately for any enabled internet route.

For a migration, back up configuration and CA material privately, review DNS and port delivery for the new host, and explicitly re-establish Tailscale ownership there. Do not copy identity secrets to a public repo or co-run two instances with one state directory.

[Back to the project](../README.md) · [Security notes](../SECURITY.md)

The browser session remains available when reopening Laddy via a top-level dashboard link on another site. Cross-site submissions are still rejected.
