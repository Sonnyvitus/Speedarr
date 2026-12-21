# Changelog

Changes in this fork, on top of the upstream `develop` branch of [speedarr/speedarr](https://github.com/speedarr/speedarr).

## 2026-12-21.2

> Uploads from other devices now make room too, so remote streams stay smooth while someone else is uploading.

### ✨ Added

- **Upload follows the whole network:** what phones, PCs and cloud backups upload is taken off the torrent upload limit. Room reserved for streams is never counted twice.
- **Visible reason:** the log shows how much upload other devices are using.

### 🔧 Improved

- **Steadier FRITZ!Box readings:** the box's counters sometimes jump by many megabytes. Speedarr now ignores those jumps.

| Upload reading, same 7 minutes | Before | After |
|---|---|---|
| Average (really 2.7 Mbps) | 4.6 Mbps | 2.8 Mbps |
| Highest false peak | 42 Mbps | 8 Mbps |

### 🐛 Fixed

- **Stuck at zero:** with little traffic the FRITZ!Box download could show 0 for a minute or longer.
- **False "other devices":** when your own downloads slowed down, their old speed was briefly counted as someone else's traffic.

## 2026-12-21

> Speedarr can now read your whole internet line's traffic straight from a FRITZ!Box, and the fork has its own Docker image.

### ✨ Added

- **FRITZ!Box as traffic source:** choose it in Settings > SNMP. No login and no SNMP needed, only the box's "Transmit status information over UPnP" option.
- **Line speed at a glance:** Test Connection shows the speed your FRITZ!Box has synced at.
- **Own Docker image:** `ghcr.io/sonnyvitus/speedarr:latest` is built, tested and published on every change.

### 🔧 Improved

- **Update check:** the app looks for new versions of this fork instead of the original project.

| | |
|---|---|
| Tested with | FRITZ!Box 6690 Cable |
| Based on | upstream `develop`, 9 October 2026 |
