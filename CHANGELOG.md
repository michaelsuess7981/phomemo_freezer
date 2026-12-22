# Changelog / Versionsverlauf

## [0.1.0] - 2026-12-21

### Deutsch
- Initiale HACS- & Marketplace-fähige Home-Assistant-Integration für Phomemo-M220-Tiefkühler-Etiketten (40×30 mm).
- Aktionen `create_and_print_label`, `check_in`, `check_out` und `scan_code` mit persistentem Bestand (`Store`).
- Sensoren für aktuellen Bestand und letztes gedrucktes Etikett.
- Automatisch registrierte zweisprachige Lovelace-Custom-Card (`custom:phomemo-freezer-card`).
- Konfigurations- und Options-Flow für Relay-URL, Bluetooth-MAC, QR-Modus und DPI.
- Integriertes HTTP-Relay (`relay/relay_server.py` + `Dockerfile`).
- GitHub-Actions-Workflows für HACS-Validierung und `hassfest`.

### English
- Initial HACS and Marketplace-ready Home Assistant integration for Phomemo M220 freezer labels (40×30 mm).
- Actions `create_and_print_label`, `check_in`, `check_out`, and `scan_code` with persistent inventory (`Store`).
- Sensors for current stock count and last printed label.
- Auto-registered bilingual Lovelace custom card (`custom:phomemo-freezer-card`).
- Config and options flow for relay URL, Bluetooth MAC, QR mode, and DPI.
- Bundled HTTP relay (`relay/relay_server.py` + `Dockerfile`).
- GitHub Actions workflows for HACS validation and `hassfest`.
