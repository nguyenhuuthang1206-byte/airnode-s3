# AirNode-S3 — Offline Edge-AI Desk Air Quality & Solder-Flux Monitor

> **Do not fabricate rev 1.0.** A pin-by-pin review on 31 Dec 2026 found that the ESP32-S3-WROOM-1 (U1), SCD41 (U4), SGP41 (U5) and USB-C (J1) are wired by placeholder pin numbers that do not match the datasheets. ERC and DRC pass because the symbols and footprints share the same wrong numbering. A corrected revision is in progress.

![AirNode-S3 Cover](docs/img/airnode_cover_7x5.png)

**AirNode-S3** is a complete open-source **Edge AI & IoT** desk monitor combining **KiCad 10 2-layer hardware**, a **FreeCAD 1.1 convection-cooled 3D enclosure**, and an **offline TinyML classifier (`TinyAirMLP`)** running natively on an **ESP32-S3-WROOM-1** in under `40 µs` with zero cloud dependency.

It pairs a photoacoustic **Sensirion SCD41** (true CO2 + temperature + humidity) with a **Sensirion SGP41** (VOC + NOx index) on a thermally isolated sensor island, displays status on a daylight-readable **2.13" SPI e-Paper**, and distinguishes slow CO2 room buildup (`STALE_CO2`) from sudden electronics-bench solder-flux / solvent plumes (`FLUX_FUME`).

- **Interactive Showcase & Live TinyML Classifier Simulator:** https://nguyenhuuthang1206-byte.github.io/airnode-s3/
- **License:** CERN-OHL-S v2 (Hardware & 3D CAD) + MIT (Firmware & Python Tools)

---

## Hardware & Mechanical Highlights

![AirNode-S3 Exploded Stackup](docs/img/airnode_exploded.png)

| Subsystem | Specification | Verification |
|-----------|---------------|--------------|
| **MCU & Edge AI** | `ESP32-S3-WROOM-1` (16MB Flash / 8MB PSRAM) running `TinyAirMLP` (6→8→4 ReLU MLP) | Offline Python mirror `software/edge_ai_sim.py` 4/4 PASS |
| **Gas & Thermal Sensing** | `Sensirion SCD41` (CO2 400–5000 ppm) + `SGP41` (VOC/NOx) on South-West thermal island | 4.7k I2C pull-ups + local 100 nF decoupling |
| **Power & Protection** | USB-C 5V + `1A` PTC + `USBLC6-2SC6` ESD + `AP2112K-3.3` 600 mA LDO | 5V-safe ESD, 22 µF + 100 nF rail bulk |
| **PCB (KiCad 10)** | `76.0 × 48.0 mm`, 2-layer FR-4 1.6 mm, 1 oz Cu, 25 LCSC parts, 187 segments, 49 vias | **`0 ERC errors`**, **`0 DRC errors`**, **`0 unconnected`**, **`0 micro-segments`** |
| **3D Enclosure (FreeCAD 1.1)** | 3-piece shell (`83×55×24 mm`) + Desk Stand + 4× `M3` heat-set inserts + 5× top convection louvers | **`0.0 mm³` boolean interference** (`fit_report.json`) |

## Validation Status
- **Verified:** KiCad 10 ERC (0 errors) & DRC (0 errors, 0 unconnected), `pcb_audit.py` (0 micro-segments), FreeCAD 1.1 4-body boolean fit check (`0.0 mm³` collision), LCSC BOM & CPL generation, and TinyML 4-class Python unit tests.
- **Next Milestone:** Physical PCB fabrication, SMD assembly, 3D enclosure print, and live solder-flux + CO2 chamber calibration.
