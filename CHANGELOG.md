# Changelog

Changes in this fork, on top of the upstream `develop` branch of [speedarr/speedarr](https://github.com/speedarr/speedarr).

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
