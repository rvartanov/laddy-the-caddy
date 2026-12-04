# Contributing to Laddy the Caddy

Laddy is a [MegaVibe](https://megavibe.nl/) project. The first release is intentionally small: it manages its own Caddy process, not the host's default proxy or third-party DNS accounts.

## Develop locally

1. Work in a clean checkout with Python 3.10+ and Caddy on `PATH`. Use a virtual environment if installing the command locally.
2. Follow the [local demo](docs/quickstart.md) using an isolated data directory. Leave Tailscale and public listener flags off for routine development.
3. Run:

   ```sh
   python3 -m unittest discover -s tests -v
   ```

   If Caddy is unavailable, real-process integration coverage is skipped. Chromium tests are optional when a compatible browser is installed. Note skipped tests along with your results.
4. Open a focused change with a short rationale and the tests you ran. A behaviour change should include a fixture or isolated integration test and updated operator-facing documentation.

Prefer built-in Python features; explain why a new dependency is needed. Keep the Dutch UI plain and readable. Make errors actionable, preserve keyboard access on mobile and desktop, and distinguish detected, unavailable and unknown sources. Keep public exposure explicit and avoid changing the defaults.

Use only synthetic hostnames, listeners, logs and state in examples or tests. Do not run tests against live infrastructure or submit private addresses, domain inventories, credentials or logs. For security concerns, follow [SECURITY.md](SECURITY.md) before posting an issue.
