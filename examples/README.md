# Keyboard analysis files, version 1

The CLI reads UTF-8 JSON. Use unique object keys. Unknown fields and versions are rejected.

## Layout

A position has a stable board-local `id`, a center `x,y` in key pitches (`unit` is `u`, right and down are positive), and a `finger`. L/R denote the hand. P/R/M/I/T mean pinky, ring, middle, index and thumb. IDs survive geometry changes. The optional `tap` is an output token. An optional `hold` names one modifier or layer. A position without actions can represent an unused switch.

Each entry in `layers` maps position IDs to explicit tap tokens. Each named layer requires one dedicated hold route. The trigger cannot tap itself while held. An omitted binding supplies no modeled route. Tokens are case sensitive and spaces are significant.

[tornblue.json](tornblue.json) is a snapshot from commit 0e7d59d. Its 44 IDs follow firmware order. Coordinates use the drawer's uniform key grid with a common origin offset. Finger assignments assume conventional columns. BASE taps, modifier names and layer holds are included. Only direct punctuation taps on SYM and SYM2 are mapped above BASE. Empty layers preserve other trigger names. The snapshot is independent of firmware and must be refreshed by hand after changes. This is not a ZMK interpreter. Timing, macros, combos, shifted output, transparency and encoder events are outside v1.

[mini.json](mini.json) is a four-position synthetic board for hand calculations. Its symbols layer places a semicolon under the left index.

## Workload

`counts` maps each nonempty output token to its positive occurrence count. `pairs` contains unique [previous token, next token, positive count] triples for adjacent outputs within sessions. Both counts use unsigned 32-bit integers. For each token the incoming and outgoing totals must each fit its count. Do not count across session breaks. Missing pairs represent breaks. The validator checks these local bounds without reconstructing sequences.

Keep real aggregates private. Even pairs can disclose sensitive text. Use only artificial inputs in this directory.
