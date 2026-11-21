# ESPHome Firmware — ESP32-S3 Multisensor

Parametrisierte ESPHome-Konfiguration für beliebig viele Räume (`packages` + `substitutions`), mit **Bosch BSEC2** für den BME680, **BH1750** Lichtsensor, **HLK-LD2410** 24 GHz Radar und der adressierbaren **SK6812MINIRGBW-NW-P6** Status-LED.

## Ordnerstruktur

- [`common/esp32-multisensor-base.yaml`](common/esp32-multisensor-base.yaml) — Gemeinsame Basis-Konfiguration (alle GPIOs, I²C, UART, BSEC2, LD2410, RGBW-LED)
- [`multisensor-wohnzimmer.yaml`](multisensor-wohnzimmer.yaml) — Beispiel-Raumdatei (6 Zeilen pro Raum)
- [`secrets.yaml.example`](secrets.yaml.example) — Vorlage für `secrets.yaml`

## Hardware-Pinout

| Komponente | GPIO / Bus | Details |
| :--- | :--- | :--- |
| **I²C Bus (`bus_a`)** | `GPIO8` (SDA), `GPIO9` (SCL) | `100 kHz` |
| **BME680 (`U3`)** | I²C `0x76` (`SDO = GND`) | Bosch BSEC2 (`bme68x_bsec2_i2c`), liefert Temperatur, Feuchte, Druck, IAQ, CO₂-Äquivalent, VOC-Äquivalent |
| **BH1750 (`U4`)** | I²C `0x23` (`ADDR = GND`) | Umgebungshelligkeit in Lux |
| **HLK-LD2410 (`J2`)** | `GPIO17` (RX), `GPIO18` (TX), `GPIO16` (OUT) | `256000 Baud` UART + schneller Hardware-Präsenz-Pin |
| **RGBW Status-LED (`D2`)** | `GPIO21` | `SK6812` (`GRBW`, `is_rgbw: true`, Neutralweiß ~4000 K) |
| **USB-C (`J1`)** | `GPIO19` (D-), `GPIO20` (D+) | Natives USB-JTAG/Serial (`USB_SERIAL_JTAG`) |

## Mehrere Räume anlegen (z. B. 5 Stück)

Die Basis-Datei [`common/esp32-multisensor-base.yaml`](common/esp32-multisensor-base.yaml) wird nur einmal gepflegt. Für jeden weiteren Raum legst du eine kleine YAML-Datei im Ordner `esphome/` an, z. B. `multisensor-schlafzimmer.yaml`:

```yaml
substitutions:
  device_name: multisensor-schlafzimmer
  friendly_name: "Multisensor Schlafzimmer"
  led_brightness: "0%"   # "0%" schaltet die grüne Präsenz-LED komplett ab
  temp_offset: "0.0"     # Optionaler Temperatur-Offset in °C

packages:
  base: !include common/esp32-multisensor-base.yaml
```

### Verfügbare Parameter (`substitutions`)

| Parameter | Standard | Beschreibung |
| :--- | :--- | :--- |
| `device_name` | *(Pflichtfeld)* | Hostname & ESPHome-Node-Name (kleingeschrieben, ohne Leerzeichen) |
| `friendly_name` | *(Pflichtfeld)* | Anzeigename in Home Assistant |
| `led_brightness` | `"12%"` | Helligkeit der grünen Anwesenheits-LED (`"0%"` = aus, `"3%"`–`"20%"` = dezent) |
| `temp_offset` | `"0.0"` | Temperatur-Korrekturwert für BSEC2 in °C (falls sich im Gehäuse leichte Eigenwärme staut) |

## Hinweise zu Bosch BSEC2

- **Arduino-Framework erforderlich:** `bme68x_bsec2_i2c` verwendet die vorkompilierte Bosch-BSEC2-Bibliothek und benötigt daher `framework: type: arduino` (bereits in der Basis-YAML gesetzt).
- **Einlaufzeit / Kalibrierung:** Nach dem ersten Einschalten startet `IAQ Genauigkeit` bei `0` und kalibriert sich über die ersten Stunden/Tage automatisch (`operating_age: 28d`).
- **Lizenz:** Die Nutzung von `bme68x_bsec2_i2c` setzt die Zustimmung zu den Bosch-BSEC-Lizenzbedingungen voraus (nicht-kommerzielle private Nutzung erlaubt).

## Einrichtung & Erstes Flashen

1. **Secrets anlegen:** [`secrets.yaml.example`](secrets.yaml.example) als `esphome/secrets.yaml` kopieren und WLAN-/API-/OTA-Daten eintragen.
2. **Erstes Flashen per USB-C (`J1`):**
   - `BOOT` (`SW2`) gedrückt halten → `RESET` (`SW1`) kurz drücken → `BOOT` loslassen.
   - Flashen via ESPHome CLI oder Dashboard:
     ```bash
     esphome run esphome/multisensor-wohnzimmer.yaml
     ```
3. **Weitere Updates:** Laufen anschließend drahtlos per **OTA** über WLAN.
