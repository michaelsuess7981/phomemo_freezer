# Phomemo Freezer Labels (DE / EN)

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg?style=for-the-badge)](https://github.com/hacs/integration)
[![GitHub Release](https://img.shields.io/github/v/release/michaelsuess7981/phomemo_freezer?style=for-the-badge&color=green)](https://github.com/michaelsuess7981/phomemo_freezer/releases)
[![License](https://img.shields.io/github/license/michaelsuess7981/phomemo_freezer?style=for-the-badge)](LICENSE)
[![Validate Integration](https://img.shields.io/github/actions/workflow/status/michaelsuess7981/phomemo_freezer/validate.yaml?style=for-the-badge&label=Validation)](https://github.com/michaelsuess7981/phomemo_freezer/actions/workflows/validate.yaml)

**DE:** Home-Assistant-Integration für den **Phomemo M220** zum Erstellen von **40×30 mm Tiefkühler-Etiketten** mit Warenbezeichnung, Einfrierdatum, Fach und QR-Schnellcode zum Einlagern/Entnehmen – inklusive HTTP-Relay, automatischer Lovelace-Custom-Card, HACS-Validierung und `hassfest`.  
**EN:** Home Assistant integration for the **Phomemo M220** to generate **40×30 mm freezer labels** with item name, freeze date, compartment, and QR quick code for check-in/check-out – including an HTTP relay, automatic Lovelace custom card, HACS validation, and `hassfest`.

---

## Deutsch

### Architektur & Funktionsweise
1. **Integration (`custom_components/phomemo_freezer`)**: Verwaltet Bestand (`Store`), Sensoren, Aktionen (`create_and_print_label`, `check_in`, `check_out`, `scan_code`), registriert die Lovelace-Karte automatisch im Frontend und sendet den Label-Auftrag per HTTP-POST an das Relay.
2. **M220-Relay (`relay/relay_server.py`)**: Rendert ein 1-Bit-Etikett (standardmäßig `40×30 mm` bei `203 DPI` ≈ `320×240 px`) mit QR-Code (`FZ:IN:<id>` / `FZ:OUT:<id>`) und speichert eine Vorschau-PNG.

### Installation (HACS / Marketplace)
1. Repository auf GitHub veröffentlichen (inkl. Tag, z. B. `v0.1.0`).
2. In Home Assistant unter **Einstellungen → Marketplace** (bzw. HACS) das Repository als benutzerdefiniertes Repository hinzufügen und installieren.
3. Home Assistant neu starten.
4. Unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** *Phomemo M220 Freezer* wählen.

### Lovelace-Karte nutzen
Die Karte `custom:phomemo-freezer-card` wird automatisch registriert:
```yaml
type: custom:phomemo-freezer-card
language: auto
count_entity: sensor.phomemo_m220_tiefkuhler_bestand
last_label_entity: sensor.phomemo_m220_tiefkuhler_letztes_etikett
```

### Relay starten (Docker)
```bash
docker build -t phomemo-m220-relay ./relay
docker run -d --name phomemo-m220-relay -p 8089:8089 -v freezer_labels:/data/labels phomemo-m220-relay
```

---

## English

### Architecture & Overview
1. **Integration (`custom_components/phomemo_freezer`)**: Tracks inventory (`Store`), exposes sensors, provides actions (`create_and_print_label`, `check_in`, `check_out`, `scan_code`), auto-registers the Lovelace custom card, and POSTs print jobs to the relay.
2. **M220 Relay (`relay/relay_server.py`)**: Renders a 1-bit label (default `40×30 mm` at `203 DPI` ≈ `320×240 px`) with a QR code (`FZ:IN:<id>` / `FZ:OUT:<id>`) and saves a preview PNG.

### Installation (HACS / Marketplace)
1. Publish the repository on GitHub with a release tag (e.g., `v0.1.0`).
2. In Home Assistant (**Settings → Marketplace** / HACS), add the repository as a custom repository and install it.
3. Restart Home Assistant.
4. Go to **Settings → Devices & services → Add integration** and select *Phomemo M220 Freezer*.

### Lovelace Card
The card `custom:phomemo-freezer-card` is registered automatically:
```yaml
type: custom:phomemo-freezer-card
language: auto
count_entity: sensor.phomemo_m220_tiefkuhler_bestand
last_label_entity: sensor.phomemo_m220_tiefkuhler_letztes_etikett
```
