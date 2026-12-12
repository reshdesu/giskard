# Security

giskard sees your screen and drives your mouse and keyboard, so security reports are welcome.

## Reporting a vulnerability

Please report it privately through GitHub: the repository's **Security** tab, then
**Report a vulnerability**. Don't open a public issue for it.

## What giskard does to stay safe

- No network: giskard makes no network calls. Nothing is uploaded, and there is no telemetry.
- Linux: screen capture and input only go through xdg-desktop-portal, with your own yes.
- The background service listens only on a local socket (Linux, mode 0600 in a 0700 folder) or
  named pipe (Windows), guarded by a random key that only your user can read.
- `giskard mcp` runs only when you add it to an agent, over stdio, and asks before each new agent
  uses the screen. The stop shortcut (Ctrl+Alt+End) holds agent input until you resume it.
- Windows private desktops: the helper inside Windows Sandbox answers only the giskard that started
  it (random token per desktop).
- Releases: built by GitHub Actions from a tag on `main`, scanned (Microsoft Defender, ClamAV), with
  SHA256SUMS, an SBOM and build provenance you can check with `gh attestation verify`.

Betas are unsigned. Check the SHA256SUMS before you install one.
