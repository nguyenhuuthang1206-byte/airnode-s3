# AirNode-S3: desk air quality monitor with e-paper

A desk monitor for a workshop or office. It measures CO2, VOC and NOx, shows them on e-paper, and beeps when the readings look like solder fumes.

![AirNode-S3 rev 1.1, rendered from the design files](docs/img/cover.jpg)

*Rendered from the KiCad and CAD files.*

> **Status:** Rev 1.1 is a checked design, not a tested product. No board has been built yet. Order a small batch first and bring it up with a current-limited supply. Do not build rev 1.0; its pin assignments were wrong.

Project page: https://nguyenhuuthang1206-byte.github.io/airnode-s3/

## Specification

| Part | Choice | Notes |
|---|---|---|
| Input | USB-C, 5 V | 1.1 A resettable fuse, USBLC6-2 on USB data |
| 3.3 V supply | AP7361C-33E, 1 A | Covers the Wi-Fi current peaks of the ESP32-S3 |
| Controller | ESP32-S3-WROOM-1-N16R8 | Works without a network connection |
| CO2, temperature, humidity | Sensirion SCD41 | New sample every 5 s |
| VOC and NOx | Sensirion SGP41 | Sampled at 1 Hz for the Sensirion index algorithm, compensated with the SCD41 readings |
| Display | 2.13 in SPI e-paper, 250 x 122 | 8-pin header J2 |
| Extras | Buzzer, LED, Qwiic connector | I2C is free for more sensors |
| Board | 76 x 48 mm, 2 layers, 1.6 mm, 1 oz | 35 parts, 0.15 mm minimum clearance |
| Case | 81.0 x 53.0 x 27.1 mm, 3D printed | M3 inserts, M3 x 12 screws |

## How it behaves

- The four-state classifier is a small network with weights set by hand. It has not been trained or checked on recorded air data.
- When a sensor does not answer, the display says SENSOR ERROR. No replacement values are shown.
- The VOC index needs a warm-up time. Until then the state is WARMING UP.
- SCD41 runs its automatic self-calibration, which needs fresh air from time to time.

## Build

1. Solder the board (all SMD parts are on the top side). Do not wash it after the gas sensors are fitted.
2. Fix the display module in the lid pocket with thin tape and wire it to J2.
3. Press four M3 x 6 mm heat-set inserts (4.0 mm hole) into the base.
4. Close the lid with four M3 x 12 screws.

Check part availability before ordering. Component substitutions need the same footprint and ratings.

![Exploded view](docs/img/exploded.jpg)

## What was checked

- KiCad 10 electrical rules: 0 errors. Design rules: 0 errors, 0 unconnected, 0 schematic mismatches. The remaining warnings are silkscreen only.
- Every IC pin number and pin name comes from the KiCad library or the datasheet, and was listed from the finished board and read through once more.
- The case was checked against the 3D board with its components: no collisions (118 bodies).
- The firmware compiles with PlatformIO for the module on the board. It has not run on hardware yet.

## Changes from rev 1.0

- ESP32-S3, SCD41, SGP41 and USB-C pins now follow the datasheets. In rev 1.0 they did not.
- SGP41 has its own footprint, made from the datasheet land pattern, and a filtered supply pin.
- AP2112K (0.6 A) replaced by AP7361C (1 A).
- Buzzer driven through a MOSFET with a flyback diode.
- Firmware reads the real sensors. The rev 1.0 firmware used fixed numbers and did not compile.

## Files

- `hardware/` KiCad 10 project, Gerber and drill zip, BOM with manufacturer part numbers, placement file, STEP
- `firmware/` PlatformIO project
- `mechanical/` Case as STEP and STL, and the FreeCAD script `build_case.py`
- `docs/` Schematic and assembly drawing as PDF
- `software/` PC-side Python tools and tests

## License

Hardware and case: CERN-OHL-S v2. Firmware and software: MIT.
