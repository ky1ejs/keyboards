# Compare effort assumptions

Use the same [workload](../examples/README.md) for each layout. Check the unsupported
tokens and pair coverage first. Compare totals only when the same outputs and
transitions are covered. Dropping a difficult key can otherwise look like an
improvement.

## What the numbers mean

A workload contains output and adjacent-pair counts. The engine chooses one
route for each output and derives press counts, layer holds and movement. These
counts describe the chosen routes. The estimate then applies preferences to
those counts without changing routes.

`total` is the sum of the six components below. Lower means less modeled effort
under those preferences. Each unit is an arbitrary point. There is no conversion
to speed, fatigue or injury risk.

| Weight | What the component charges | Default |
| --- | --- | --- |
| `finger` | Each press, by finger code. For example, `{"LP": 1.5}` sets the left pinky rate. | 1 per press for each unspecified finger |
| `reach` | Additional cost per press by position ID, such as `{"p37": 0.4}`. | 0 |
| `thumb` | Extra cost per left or right thumb press. | 0 |
| `imbalance` | Absolute difference between total left and right presses. | 0 |
| `travel` | Each key pitch traveled between consecutive taps on distinct keys assigned to the same finger. | 1 |
| `hold` | Extra cost per layer activation. A run sharing the trigger counts once. | 0 |

All fields are optional. Rates must be finite numbers from 0 through 1,000,000.
The estimate reports unweighted `left_presses`, `right_presses` and
`thumb_presses`. A layer activation counts as a press on its trigger, so finger,
reach, thumb and hold costs can all apply to one activation. Set extra rates to
zero to avoid double charging a preference. A thumb press that outputs a
space counts even when no layer is active.

Position IDs are board-local. Check `unused_reach_ids` for missing IDs and
verify that the same ID denotes the intended physical location on both boards.
Compare different geometries with independently calibrated reach maps.
Keep personal calibration files outside the repository. Implausibly large
distances saturate at the maximum finite floating-point value. Fix the geometry
before interpreting such a result.

## Sensitivity check

Run from the repository root.

```sh
mkdir -p target
printf '{}\n' > target/default-weights.json
for weights in target/default-weights.json examples/weights.json; do
  cargo run --locked -- --effort "$weights" examples/workload.json examples/mini.json examples/tornblue.json
done
```

Both fixtures cover five of six outputs and four of five adjacent pairs in the
synthetic sample. Mini makes six presses and travels 1 pitch. TornBlue makes
seven presses and travels about 1.505 pitches.

| Assumption | Mini | TornBlue |
| --- | ---: | ---: |
| Default rates | 7.000 | 8.505 |
| Double the left index rate | 11.000 | 10.505 |

[The example](../examples/weights.json) changes only the left index rate. Mini
uses that finger four times and TornBlue twice. Their ordering reverses.
This demonstrates sensitivity to the choice of weights. It does not establish
a preferred keyboard. Before committing to a design, vary one rate at a time,
repeat with several representative workloads and check the predicted trade-offs
against short comfort trials.
