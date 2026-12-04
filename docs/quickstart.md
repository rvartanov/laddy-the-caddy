# Five-minute local demo

**English** · [Nederlands](quickstart.nl.md)

The example uses nothing outside your machine. It publishes only a temporary directory containing one demo file. Use free ports or stop and plan an alternative if `8090`, `8780`, `8781` or `8877` is already taken. Run from a checkout with Python 3.10+, Caddy, and optionally `curl`.

## 1. Start a test app

In one terminal:

```sh
demo="$(mktemp -d)"
printf '%s\n' 'Hello from the demo backend.' > "$demo/index.html"
python3 -m http.server 8090 --bind 127.0.0.1 --directory "$demo"
```

Leave this running. Do not serve your home directory.

## 2. Start an isolated Laddy

In another terminal, at the root of the source checkout:

```sh
state="$(mktemp -d /tmp/laddy-demo.XXXXXX)"
python3 -m laddy --data "$state"
```

Open **http://127.0.0.1:8877** on the same host. The server prints the location of the password file. The username is `laddy`. Leave Laddy running and read the generated password in a separate terminal; don't paste it into a command argument or into shared logs.

## 3. Create and test the route

For the English labels below, use **Settings → Language** (**Instellingen → Taal**) and select **English**. Open **Routes → Add route** and enter:

| Field | Value |
| --- | --- |
| Domain name | `demo.localhost` |
| Path | `/` |
| Service port | `8090` |
| Upstream protocol | `HTTP` |
| Access | `Local` |
| Tailscale port | Leave empty |
| Client-facing HTTPS | Default for selected access |

Select **Review route**, review the changes, and select **Apply change**. The first request below goes to Laddy's Caddy, not directly to the demo app. `--resolve` scopes name resolution to this one command; no DNS or hosts-file changes are needed.

```sh
curl --fail --resolve demo.localhost:8780:127.0.0.1 http://demo.localhost:8780/
```

Expected: `Hello from the demo backend.`

## 4. Try local HTTPS and rollback

Edit the same route, keep its access **Local**, and set **Client-facing HTTPS** to **HTTPS via local Caddy CA**. Preview, review and apply again. From a terminal where `state` points to the demo directory created above, verify with the **public CA certificate**:

```sh
curl --fail \
  --cacert "$state/caddy-data/caddy/pki/authorities/local/root.crt" \
  --resolve demo.localhost:8781:127.0.0.1 https://demo.localhost:8781/
```

Do not use `curl -k` or add a temporary demo CA to your machine's trust store. Then open **Overview → Review rollback**. Review and apply the previous HTTP revision, and repeat the HTTP request from step 3.

Stop both test processes with **Ctrl+C**. Keep the two temporary directories only if you need to inspect them. They are separate from an existing Laddy instance. The demo does not need Tailscale, a DNS provider, or changes to a firewall.

[Back to the project](../README.md) · [Operator guide](operations.md)
