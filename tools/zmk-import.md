# Import a ZMK layout

Run from the repository root with Python 3.9+ and the Rust toolchain. The importer reads
the current TornBlue sources without flashing, compiling or executing firmware.

```sh
mkdir -p target
python3 tools/zmk_import.py > target/tornblue.json &&
cargo run --locked -- examples/workload.json target/tornblue.json
```

Standard output is one [v1 layout](../examples/README.md). Standard error lists
unmodeled direct keycodes and actions by occurrence count. Check those omissions
before comparing coverage. The example workload contains only synthetic counts.

For another board provide the input files explicitly.

```sh
python3 tools/zmk_import.py --keymap board.keymap --geometry geometry.json --fingers fingers.json
```

- Geometry is a JSON array of objects with numeric `x` and `y` in key pitches.
  Include unused positions in firmware order. IDs are `p0`, `p1`, and so on.
  Reordering firmware positions also changes their IDs.
- Finger assignments form a JSON array in that order, e.g. `["LI","RT"]` for a
  two-position fixture. Use L/R for hand and P/R/M/I/T for finger. Custom geometry
  requires this file. TornBlue defaults to conventional columns and four thumbs
  per half, including unused positions. Override with `--fingers` to model your reach.
- Each inline layer needs a unique `label` or `display-name` and one literal
  binding per position. The first layer is the base. Layer numbers refer to
  declaration order and may use simple decimal defines. Each higher layer
  needs exactly one base trigger.
- The importer recognizes `&kp`, `&mt`, `&lt`, and named two-cell hold-taps
  delegating to keypress/keypress or momentary-layer/keypress. It preserves
  modifier names. It assumes US keycode meanings and models direct taps on
  additional layers, including digits and function keys. The historical TornBlue
  example only mapped symbols. Duplicate symbols such as brackets can now
  use NUM first under the engine's trigger-order rule.

This is a limited source reader. It does not evaluate includes, arbitrary macros,
overlays, combo logic, timing or host keyboard settings. It omits transparent,
unused and trigger-self positions. Encoder events, modifier chords, Bluetooth
actions, Caps Word and unsupported keycodes cannot become direct taps. Unknown
behaviors, ambiguous layer structure and size mismatches fail the import.
Use literal bindings and check the generated model against firmware before
relying on a new board.

Run `python3 -m unittest discover -s tools -p test_zmk_import.py` for regression checks.
