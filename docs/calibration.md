# Calibrate comfort preferences

Generate a private, standalone exercise from a [v1 layout](../examples/README.md).
The example uses synthetic data and Python 3.9+.

```sh
mkdir -p target
python3 -B tools/calibrate.py examples/tornblue.json > target/calibration.html
```

Open the resulting HTML file locally in a browser with JavaScript enabled.
For your own geometry, supply a layout from the [importer](../tools/zmk-import.md).
The renderer accepts 1–512 positions, each within 256 key pitches of the origin
on both axes. It checks geometry, IDs and finger assignments only. It does
not validate firmware behavior. The page includes position IDs, coordinates,
finger assignments and base labels. Keep custom layouts, pages and exports
in a private local directory outside Git.

## Exercise

1. Rest your hands naturally. Reach gently toward the selected position without
   pressing the physical key. Use a pointing device to choose a rating. Skip
   a position that is unused, hard to identify or uncomfortable to try.
2. Use **Fingers** for preferences affecting every press on a particular
   finger, including individual thumbs. Use **Thumbs** only for an additional
   shared cost on all thumb presses. You can leave either section unrated.
3. Choose a key on the diagram to revisit it. **Clear rating** removes just
   the selected rating. **Reset ratings** clears the entire in-memory exercise.
4. After at least one rating, choose **Export weights.json**. Partial profiles
   are valid. Store the download privately and check the destination your
   browser uses. Resetting does not remove previous downloads.

The exercise has no keyboard listener, timing capture, telemetry, network
requests or session storage. Reloading starts fresh. An explicit export writes
only engine weights. The browser may retain its own download history.

## Interpret the result

| Category | Easy | Mild | Moderate | High | Unrated |
| --- | ---: | ---: | ---: | ---: | ---: |
| Position reach surcharge | 0 | 0.25 | 0.5 | 1 | 0 |
| Finger rate | 1 | 1.25 | 1.5 | 2 | 1 |
| Shared thumb surcharge | 0 | 0.25 | 0.5 | 1 | 0 |

Travel remains 1, imbalance and hold remain 0. Position, finger and thumb
costs add together. Avoid charging the same difficulty in multiple places.
These arbitrary rates express preferences. They do not measure fatigue,
injury risk, speed, accuracy or key timing. Recalibrate position IDs when
the board or its ordering changes.

Run the [effort comparison](effort.md) with the path to your export.

```sh
cargo run --locked -- --effort /path/to/weights.json examples/workload.json examples/tornblue.json
```

Run `python3 -B tools/test_calibrate.py` for synthetic validation. The
JavaScript weight conversion test runs when Node is available.
