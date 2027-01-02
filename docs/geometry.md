# Compare physical variants before prototyping

Use the same logical layout, workload and hand assumptions to isolate physical changes.
This dependency-free Python tool changes modeled key centers. It leaves the source
keymap, firmware order, finger assignments and actions intact.

## Run the TornBlue comparison

From the repository root, with Python 3.9+ and the pinned Rust toolchain, run the
following using only synthetic inputs.

```sh
set -e
mkdir -p target
source_layout=examples/tornblue.json
plan=examples/geometry-tornblue.json
workload=examples/workload.json
python3 tools/geometry.py "$source_layout" "$plan" > target/compact.json
cargo run --locked -- --html "$workload" "$source_layout" target/compact.json > target/geometry.html

python3 tools/geometry.py "$source_layout" "$plan" --base --reach > target/base-reach.json
python3 tools/geometry.py "$source_layout" "$plan" --reach > target/compact-reach.json
cargo run --locked -- --effort target/base-reach.json "$workload" "$source_layout"
cargo run --locked -- --effort target/compact-reach.json "$workload" target/compact.json
```

Open `target/geometry.html` locally to see both heatmaps. The dashboard uses the
same color scale but fits each board to its own panel. For current firmware, first
[import the keymap](../tools/zmk-import.md) and confirm that the IDs still match
the plan and that the proposed removals are genuinely unused. Keep personal
hand measurements and workload reports outside the repository.

## Read the model

[The example plan](../examples/geometry-tornblue.json) removes eight unbound
positions, splays and shifts the pinky columns, and places the thumbs along two
arcs. The sample pitch and hand positions are hypothetical. All coordinates use
the base layout's frame, with positive x to the right, positive y down and
clockwise positive angles. The plan uses these fields.

- **pitch_mm** gives the assumed millimeters per key pitch along both axes.
- **homes_u** fixes a neutral fingertip center [x, y] in pitches for each finger
  present on the source layout. The layout supplies hand and finger codes.
  Both variants use these same homes. Changing the resting hand pose requires
  another plan and a fresh set of weights.
- **remove** lists IDs explicitly. A position with a tap, hold or layer binding
  cannot be removed. Imported layouts can omit unsupported behaviors. Check
  physical switches, encoders and firmware separately.
- **columns** groups position IDs by one finger. The tool rotates each group
  around the original center of its named pivot by splay_deg and then applies
  offset_mm [dx, dy]. The pivot moves with its column.
- **thumb_arcs** replaces thumb centers in listed order. Start on the positive x
  axis around center_u at radius_mm. For index i, rotate through
  start_deg + i × step_deg. Groups cannot share keys.

The `--reach` option generates [effort weights](effort.md). Each physical press,
including a layer activation, costs the straight-line distance in millimeters
from its assigned finger's fixed home. Other costs are zero. Each layout needs
its own weights. The resulting total is a sum of static reach distances.
The engine also reports adjacent same-finger tap travel in pitches. Multiply
that metric by pitch_mm for millimeters. These two measures overlap, so keep
them separate. Travel relies on pair data.

The six-output fixture covers five outputs on both boards. For this sample
the 44-position layout has 60.48 mm of summed reach and the 36-position layout
has 48.80 mm. Both have two layer holds and about 1.505 pitches of adjacent
same-finger travel. The example brings some keys closer to the assumed homes
by changing key placement. It cannot establish a better design for your hands.

## Before fabrication

Run `python3 -m unittest discover -s tools -p test_geometry.py` for known
coordinates, rotations, reach and removal checks. The simulator rejects
coincident centers but does not test keycap clearance, rotation of switch
footprints, case fit, routing, tenting or joint limits. The heatmap draws
axis-aligned keys. Verify spacing and rotations in CAD and try a full-size
physical mockup before manufacturing.
