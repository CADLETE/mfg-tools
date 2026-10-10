# Fixtures

Real manufacturing packages used to test the parser, layer detection and the confirmation form.

- `olimex-esp32-devkit-lipo/`: OLIMEX ESP32-DevKit-LiPo Rev C and Rev D (KiCad, 2 layers, Apache-2.0). See its `SOURCE.md`.
- `olimex-esp32-devkit-lipo/expected.json`: expected facts, computed independently of the parser.
- `negative/`: broken packages (missing outline, odd file names, corrupt zip, no Gerber files).
- `build_fixtures.py`: rebuilds the zips and `expected.json` (`python3 -I fixtures/build_fixtures.py`).

Rules: check the licence of every board before adding it, record its source URL and commit in a `SOURCE.md`, and never add customer files without written permission.
