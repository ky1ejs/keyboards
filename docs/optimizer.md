# Rank one symbol edit

Run from the repository root with the pinned Rust toolchain. Use the
[importer](../tools/zmk-import.md) to check the current firmware layout.

```sh
mkdir -p target
python3 tools/zmk_import.py > target/tornblue.json &&
cargo run --locked -- --rank examples/constraints.json examples/weights.json examples/workload.json target/tornblue.json
```

For a fully synthetic exercise, substitute `examples/tornblue.json` for the
imported layout. The CLI prints JSON. It never changes bindings or firmware.

## Authorize slots

In [constraints.json](../examples/constraints.json), each slot is a pair of
layer name and position ID. Version 1 accepts only SYM and SYM2.

- `movable` lists the existing single ASCII punctuation bindings eligible for
  an exchange or copy. Every pair of distinct symbols gets one swap trial,
  even across layers.
- `free` optionally authorizes specific empty positions as copy destinations.
  A copy retains the original. Omit this list to try swaps only. **Check the
  firmware source first.** An omitted JSON binding may represent a transparent
  key, a macro or another unsupported action. The optimizer trusts your
  explicit declaration and never infers availability from an omission alone.
- `locked` optionally vetoes a slot on that layer. Locks remove slots from
  the search after validation. A lock does not block the same position on a
  different layer.

Each approved source and destination must be on the opposite hand from its
layer trigger. At most 64 movable and free slots combined are accepted.
Repeated entries, occupied copy targets and unknown positions are errors.
All other slots remain fixed. Check IDs again after reordering physical keys.

## Interpret the result

Each candidate starts from the original layout. The ranking retains identical
unsupported tokens and pair coverage. Read `delta` as candidate total minus
baseline total. Negative values indicate lower modeled cost. Ties use
deterministic slot order. Neutral and worse candidates remain visible.
A copy can leave costs unchanged when the scorer prefers an existing route.

The supplied example locks the closing parenthesis and offers one swap and
four copies. Copying the semicolon from SYM2 p38 to SYM p13 lets the closing
parenthesis and semicolon share a single SYM hold. In the fixture, layer holds
drop from two to one, while left pinky presses rise from two to three.
Five of six outputs remain covered. Check these tradeoffs against your finger
preferences and workload before considering any firmware edits.

For a [local corpus](../tools/corpus.md), movement and shared-hold estimates
need opt-in pair counts. Keep reports private. The search considers only
one edit at a time, uses the [v1 routing policy](../examples/README.md) and
cannot predict comfort, timing errors or learning cost.
