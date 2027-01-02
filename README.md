# Keyboards

Keyboard designs, keymaps and firmware for Kyle's split keyboards.

[Interactive keymaps](https://ky1ejs.github.io/keyboards/) · [Design decisions](decisions/) · [Roadmap](https://github.com/ky1ejs/keyboards/issues)

## macOS practice

The [practice prototype](apps/collector/) exports aggregate counts from a fixed exercise. It starts paused and only accepts matching characters inside its own window. It cannot measure everyday keyboard use.

## TornBlue

The [TornBlue](https://github.com/rtitmuss/tornblue) has 44 positions. The current layout uses 36 of them across seven layers, with home row modifiers and six thumb keys.

| Edit | Source |
| --- | --- |
| Physical positions in keymap-drawer order | [Geometry](keyboards/tornblue/geometry.json) |
| Layers, modifiers and tap timing | [Keymap](keymaps/tornblue/tornblue.keymap) |
| Board settings | [Kconfig](firmware/zmk/tornblue.conf) |
| Build targets and artifact names | [Build matrix](firmware/zmk/build.yaml) |
| ZMK fork and revision | [West manifest](config/west.yml) |

The files under `config/` for each board are relative symlinks. They give ZMK and keymap-drawer the flat directory they expect. Use a checkout with symlinks enabled. Edit the sources above.

## Simulate a physical design

[Compare column splay, offsets and thumb arcs](docs/geometry.md) on the same workload. The 36-position example preserves all current active bindings. The assumed home points are illustrative. Check clearances separately before making hardware.

## Add a ZMK board

1. Put the physical position array in `keyboards/<board>/geometry.json` and any hardware files alongside it. Keep unused positions in firmware order.
2. Add `keymaps/<board>/<board>.keymap` and `firmware/zmk/<board>.conf`. Add each build target to the matrix. Use explicit artifact names for split halves.
3. From the repository root, replace `myboard` below with the board name.

```sh
board=myboard
ln -s "../keyboards/$board/geometry.json" "config/$board.json"
ln -s "../keymaps/$board/$board.keymap" "config/$board.keymap"
ln -s "../firmware/zmk/$board.conf" "config/$board.conf"
python3 tools/check_layouts.py
```

The check counts explicit bindings in flat layers and verifies the links. It cannot expand macros or includes. CI builds affected targets on pull requests. Pages publishes from main.

## Continuous integration

Use **`status`** from GitHub Actions as the single required check for [CI](.github/workflows/ci.yml). Every PR runs path selection and the final check. A selected job must succeed. Only intentionally omitted jobs may skip.

- Normal PRs use `ky1ejs/check-diff-paths-action` to select firmware, layout validation, keymap drawing and site generation, Rust analysis and macOS practice.
- Stacked PRs run everything because retargeting after a merge can preserve the original checks. Unknown paths, renames, very large PRs, manual runs and pushes to main also run everything.
- For a new target, add a path pattern, a conditional job and its ID to `status.needs`. Keep the required check name unchanged. Pages deployment runs separately after successful validation on main.

## Analyze the current TornBlue keymap

From the repo root, generate an analysis file directly from the checked-out keymap and geometry. The importer reports omitted actions on stderr. Read [the supported subset](tools/zmk-import.md) before interpreting coverage.

```sh
mkdir -p target
python3 tools/zmk_import.py > target/tornblue.json
cargo run --locked -- examples/workload.json target/tornblue.json
```

## Flash TornBlue

Download the firmware artifact from a successful build. Connect one half over USB, double-tap reset and copy its matching left or right UF2 to the bootloader drive. Repeat for the other half.

## Personal calibration

[Generate an offline comfort exercise](docs/calibration.md) from a layout. Rate positions, fingers and thumb use by choice. Export weights for the local scoring engine. Skip unused positions and store exports outside Git.

## Typing data

Keep personal profiles outside the checkout and use synthetic data for public tests.

[Build a workload from selected text files](tools/corpus.md) using the local corpus analyzer. Counts are the default. Adjacent pairs are optional and can disclose text. Without them the engine cannot estimate movement or shared holds from sequences.

## Offline analysis

With rustup installed, run `scripts/check-engine` at the repository root. Cargo uses the pinned toolchain and lockfile. To compare an aggregate workload against multiple independent layouts, run

```sh
cargo run --locked -- examples/workload.json examples/mini.json examples/tornblue.json
```

See [the v1 formats](examples/README.md). The examples contain synthetic counts and a partial snapshot of TornBlue. No typing is captured.

### Local dashboard

Generate a standalone comparison with synthetic data, then open the resulting file in a browser.

```sh
mkdir -p target
cargo run --locked -- --html examples/workload.json examples/mini.json examples/tornblue.json > target/comparison.html
```

The report runs offline without JavaScript, external fonts, analytics or a web server. Switch between base labels and press counts with the checkbox. Both boards use the same color scale. Expand the interpretation notes for the model assumptions.

When using your own inputs, save reports privately. The file contains layout names, counts and any unsupported output tokens. Only firmware drawings belong on public Pages.

Read the [collector threat model](docs/collector-privacy.md) before changing how practice data is handled.

### Model finger effort

Use [configurable effort weights](docs/effort.md) to compare per-finger loads, thumb use, hand balance, reach and adjacent movement. Weights are preferences. Check coverage and sensitivity before choosing a layout.

### Rank symbol changes

[Search a constrained set of symbol swaps and copies](docs/optimizer.md) without modifying firmware. Verify each allowed position against the current keymap. For movement estimates, use a synthetic workload or a trusted local sample with pair counts.

### Optional US Shift model

Place `--shift` first to model uppercase ASCII and US shifted punctuation in
JSON, HTML, effort and ranking reports. For example, run
`cargo run --locked -- --shift --html examples/shift.json examples/tornblue.json > target/shift.html`
after creating `target/`. Without this option the original direct routes apply.

Direct outputs on any layer take precedence. For missing characters the model
pairs a base key with a Shift hold on another finger, preferring the opposite
hand and breaking ties in position order. It assumes same-hand Shift is allowed.
Adjacent characters sharing a Shift key cost one continuous hold. Counts-only
profiles cannot show this sharing. Shift presses count toward key, finger and
reach costs. The extra layer-hold weight applies only to layer changes.

The model does not infer shortcuts, timing failures, Caps Word, international
layouts or Shift plus another layer. For example, a layered minus does not
imply an underscore. Check unsupported outputs and avoid comparing costs across
modes when coverage differs.
