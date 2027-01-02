# Local corpus analyzer

Use Python 3.9+ on macOS or Linux to count the text in specific files. The
tool writes a private [v1 workload](../examples/README.md) for the Rust CLI.
It never listens to keyboard events. It does not open directories recursively,
read the clipboard, upload data or detect secrets. Select only non-sensitive,
representative samples you are comfortable analyzing. Avoid passwords,
credentials, private messages, logs and generated files.

## Try a synthetic sample

From the repository root, choose a fresh local directory outside any checkout
and outside synced folders. This example uses a temporary directory.

```sh
profile_dir="$(mktemp -d)"
profile_dir="$(cd "$profile_dir" && pwd -P)"
printf '%s' 'if (a) { log(b); }' > "$profile_dir/demo.txt"
python3 tools/corpus.py --output "$profile_dir/counts.json" -- "$profile_dir/demo.txt"
cargo run --locked -- "$profile_dir/counts.json" examples/tornblue.json
```

Replace the sample path after `--` with one or more individually quoted file
paths. Do not use shell globs. The tool does not print text or file names,
but your shell history and process list may contain the paths you supply.
A successful run exits silently. For safety, the destination directory must
exist and the output name must be new. Use physical paths without symlinks
in any component. The tool uses a private temporary file and a hard link to
publish the complete result with at most owner read/write permissions. A
filesystem without hard link support will fail. An interrupted write may leave
a private `.corpus-*` temporary file. Delete samples, exports and reports you
no longer need.

## Optional movement estimates

Counts alone reveal the set of characters used and their frequencies.
The default omits adjacent pairs. The scorer therefore treats every output
as a separate run, cannot estimate shared layer holds and reports zero
same-finger moves. This zero means adjacency was unavailable.

Enable `--pairs` only for suitable material. Adjacent counts may reveal short
passages or identifying patterns. Treat the JSON, terminal output and HTML
report as sensitive. Never commit them or attach them to public CI.

```sh
python3 tools/corpus.py --pairs --output "$profile_dir/pairs.json" -- "$profile_dir/demo.txt"
cargo run --locked -- --html "$profile_dir/pairs.json" examples/tornblue.json > "$profile_dir/report.html"
```

The demo produces 18 outputs and 17 pairs with `--pairs`. Pairs stop at
each file boundary. A repeated file argument counts the file again.

## Interpretation

- The analyzer counts final text. It cannot infer shortcuts, corrections,
  autocomplete, held modifiers or physical keystrokes.
- Files must be valid UTF-8 text. Each leading byte order mark is ignored.
  CR, LF and CRLF count as Enter. Horizontal tabs count as Tab. Other C0 and
  C1 control characters and DEL cause rejection.
- All other Unicode code points retain their case. The analyzer does not
  normalize text or combine graphemes. Check the engine's unsupported output
  counts before comparing layouts.
- Empty corpora and counts above the v1 limit fail. Memory grows with the
  number of distinct characters and, if enabled, distinct pairs.

Run the synthetic tests with `python3 -B tools/test_corpus.py`.
