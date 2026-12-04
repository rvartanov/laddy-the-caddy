# Security

**English** · [Nederlands](SECURITY.nl.md)

## Supported releases

Until a new release is available, use the latest published version in the 0.1 series. The development branch is not a deployment channel.

## Report privately

If the repository's **Security → Report a vulnerability** option is available, use it for suspected vulnerabilities or unintended exposure. Otherwise, ask for a private channel via the public [MegaVibe site](https://megavibe.nl/) before sending details. Do not open a public issue with sensitive evidence.

Include the Laddy version, operating system, Caddy/Tailscale version where relevant, expected behaviour, observed behaviour, and a minimal synthetic example. Remove secrets and replace infrastructure details with placeholders. Never send management passwords, API keys, cookies, unredacted logs, Tailscale device or operator credentials, the actual state directory, or private certificate keys.

## Deployment boundaries

- Bind the management UI only to loopback and use an authorised SSH tunnel or the dedicated, explicitly configured private Serve ingress for remote access. The UI uses a generated management password, same-origin and CSRF checks, expiring single-use previews and a private state directory. Do not publish the management port over Funnel, public DNS or a general-purpose reverse proxy.
- Use an unprivileged service account, trusted binaries, and the least Tailscale privilege needed. The Caddy admin socket is not a network listener. Keep the data directory owner-only.
- Expose only backends you are authorised to publish. The Tailnet's policies and the backend's own authentication still matter. A public HTTPS certificate authenticates the connection; it does not make the app private.
- Be deliberate with public ACME: hostname issuance can make a name visible in public certificate transparency logs. Do not request public certificates for sensitive internal names.
- A local CA is a trust anchor, not a shared asset. Distribute only its public root certificate to the clients that need it. Keep the signing key private.
- Make private backups before changes. If a recovery cannot be confirmed, follow [Rollback and recovery](docs/operations.md#rollback-and-recovery) rather than clearing the interruption journal or reinitialising existing Tailscale routes.

Report normal bugs with a synthetic configuration via the project issue tracker. For operational setup see the [operator guide](docs/operations.md).
