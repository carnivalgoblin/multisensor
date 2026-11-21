# ESP32-S3 Multisensor

Compact (`31.5 × 39.2 mm`) 2-layer KiCad 10 PCB and matching support-free 3D-printed enclosure (`37.6 × 17.2 × 49.9 mm`) for room presence, environment, and ambient light sensing.

## PCB Preview

| Front (`F.Cu`) | Back (`B.Cu`) |
| :---: | :---: |
| ![PCB Front](docs/images/pcb_front.png) | ![PCB Back](docs/images/pcb_back.png) |

## 3D-Printed Enclosure

![Enclosure Preview](docs/images/case_preview.png)

*Left to right: assembled enclosure with AMS lightpipe, main body (`korpus`), single-color diffusor lid (`deckel_diffusor`), and AMS multimaterial lid with flush lightpipe (`deckel_ams_shell` + `deckel_ams_lightpipe`).*

## Schematic

![Schematic](docs/images/schematic.svg)

## Hardware

- **MCU (`U2`):** `ESP32-S3-MINI-1-N8` with antenna overhang past top PCB edge (`y = 104.8 mm`) and native USB (`IO19`/`IO20`)
- **Power (`J1`, `U1`):** USB-C (`TYPE-C-31-M-12`, `5.1k` CC pull-downs `R1`/`R2`) + `AP2112K-3.3` LDO
- **Environment (`U3`):** `BME680` (temperature, humidity, pressure, VOC/gas) on a thermally isolated `1.0 mm` milled FR4 peninsula (`3.0 mm` bridge) with `B.Cu` ground-plane keepout
- **Ambient Light (`U4`):** `BH1750FVI-TR` (`I2C`)
- **mmWave Radar (`J2`):** Vertical `5-pin 1.27 mm` header (`PinSocket_1x05_P1.27mm_Vertical`) for a `7 × 35 mm` `HLK-LD2410` module via a `90°` angled pin header
- **UI & Mounting:** `RESET` (`SW1`), `BOOT` (`SW2`), `PWR_WHITE` (`D1`), addressable RGBW status LED `SK6812MINIRGBW-NW-P6` (`D2`, `GPIO21`), two `M2` mounting holes (`H1`, `H2`)

## Repository Structure

- [`esp32-multisensor.kicad_pro`](esp32-multisensor.kicad_pro), [`esp32-multisensor.kicad_sch`](esp32-multisensor.kicad_sch), [`esp32-multisensor.kicad_pcb`](esp32-multisensor.kicad_pcb) — KiCad 10 project, schematic, and PCB layout
- [`esp32-multisensor.pretty/`](esp32-multisensor.pretty) & [`esp32-multisensor.kicad_sym`](esp32-multisensor.kicad_sym) — Local footprint (`BH1750FVI-TR_WSOF6I`, `LED_SK6812MINIRGBW_P6_3.7x3.5mm`) and symbol library
- [`esphome/`](esphome) — Parameterized ESPHome firmware (`packages` + `substitutions`, Bosch BSEC2, HLK-LD2410, BH1750, SK6812 RGBW) with setup guide in [`esphome/README.md`](esphome/README.md)
- [`jlcpcb/`](jlcpcb) — Ready-to-order manufacturing files:
  - [`esp32-multisensor_gerber.zip`](jlcpcb/esp32-multisensor_gerber.zip) + raw Gerber/Excellon drill files in [`jlcpcb/gerber/`](jlcpcb/gerber)
  - [`bom_jlcpcb.csv`](jlcpcb/bom_jlcpcb.csv) & [`cpl_jlcpcb.csv`](jlcpcb/cpl_jlcpcb.csv) (top-side SMT assembly)
- [`case/`](case) — Rounded snap-fit 3D-printable enclosure (`37.6 × 17.2 × 49.9 mm`):
  - [`esp32-multisensor_case.blend`](case/esp32-multisensor_case.blend) & parametric Blender Python generator [`build_case.py`](case/build_case.py)
  - [`esp32_multisensor_korpus.stl`](case/esp32_multisensor_korpus.stl) (`37.60 × 49.90 × 15.60 mm`)
  - [`esp32_multisensor_deckel_diffusor.stl`](case/esp32_multisensor_deckel_diffusor.stl) (single-color lid with `0.40 mm` blind diffusor pocket over `D2`)
  - [`esp32_multisensor_deckel_ams_shell.stl`](case/esp32_multisensor_deckel_ams_shell.stl) + [`esp32_multisensor_deckel_ams_lightpipe.stl`](case/esp32_multisensor_deckel_ams_lightpipe.stl) (Bambu Studio / AMS multimaterial lid + flush transparent lightpipe)

## 3D Printing & Assembly Notes

- **Material:** `PLA` or `PETG` (avoid carbon-filled or conductive filaments so `2.4 GHz` Wi-Fi and `24 GHz` radar pass freely)
- **Print Settings:** No supports required; `0.2 mm` layer height, `3–4` wall perimeters around the `Ø 3.2 × 3.9 mm` `M2` heat-set insert bosses (`H1`, `H2`)
- **Enclosure Features:** Dual thermal baffle walls (`body` + `lid`) aligned with the PCB's `BME680` milled slot + convection louvers, isolated light funnel for `BH1750`, relief pockets under `J1`/`J2` pins, bottom `USB-C` cutout, and tool-free 4-clip snap-fit lid
