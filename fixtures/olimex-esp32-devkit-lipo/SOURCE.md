# OLIMEX ESP32-DevKit-LiPo: Gerber fixtures

| | |
|---|---|
| Project | OLIMEX ESP32-DevKit-LiPo, an open-source hardware ESP32 development board with a LiPo charger |
| Source | https://github.com/OLIMEX/ESP32-DevKit-LiPo |
| Pinned commit | `1ebbbb5ceaa84b1d67631d8d542d7f6128c19fc1` (2025-06-17) |
| Files taken | `HARDWARE/ESP32-DevKit-LiPo-Rev.D/Gerbers/*` and `HARDWARE/ESP32-DevKit-LiPo-Rev.C/Gerbers/*`, unmodified |
| Design tool | KiCad (Pcbnew 5.1.0-rc2), Gerber X2 attributes, mm; drill files in inches |
| Licence | Hardware: **Apache License 2.0** (see `LICENSE` in this folder, a copy of the upstream file). The project README states: hardware Apache 2.0, software GPL3, documentation CC BY-SA 3.0. We use only the hardware manufacturing outputs. |
| Attribution | Copyright OLIMEX Ltd and contributors. |

The `.gbr` and `.drl` files in `rev-c/` and `rev-d/` are exact copies of the upstream files. The zips in this folder and in `negative/` are built from them by `../build_fixtures.py`. The negative fixtures are modified derivatives made by Cadlete for testing only.

`expected.json` holds values computed straight from the raw files by `build_fixtures.py` (independent of the parser under test). Board thickness (1.6 mm) appears only in the upstream `.kicad_pcb` source, not in any Gerber, which is why a Gerber-only upload must leave thickness red.

Not taken: firmware, documentation, PDFs, KiCad source files.

## 3D model (STEP) sample

`rev-d-3d/ESP32-DevKit-Lipo_Rev_D.step` was exported by Cadlete with `kicad-cli 10.0.6 pcb export step --subst-models` from the upstream `ESP32-DevKit-Lipo_Rev_D.kicad_pcb` at the pinned commit, using the upstream `3d/*.step` and `3d/*.stp` component models from the same commit (same Apache-2.0 hardware licence). VRML (`.wrl`) passives are not included in a STEP export, which is normal for KiCad. It exists to test the "show the customer's real 3D model" path; `olimex-esp32-devkit-lipo-rev-d-with-3d.zip` is Rev D's Gerbers plus this file.
