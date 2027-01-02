# Practice privacy boundary

Practice answers one question. Can a consenting user produce a valid workload from a known exercise? A successful run reflects the prompt. It cannot estimate everyday usage.

## Data lifetime

| Boundary | Permitted data and access | Retention and failure behavior |
|---|---|---|
| Keyboard → focused Practice view | After Start, the view compares one transient input with the expected character. No access to other windows, clipboard, secure fields or other devices. | Ignore unmatched text and break adjacency. Pause on lost focus, Escape or completion. Never retain or print the event. |
| View → session | Prompt position, running and continuity flags, counts and adjacent pairs derived only from fixed prompt constants. | Memory only. Delete or quit discards the session. No promise of secure memory erasure. |
| Stopped session → save panel | The user explicitly selects a destination. Export only version, counts and pairs. | Cancellation writes nothing. Report generic errors. A saved file is plaintext. Delete in Practice cannot erase it, backups or synced copies. |
| File → local analyzer → report | The operator can read the JSON. The CLI can show unknown tokens and paths. The HTML includes layout names, counts and unsupported tokens. | Treat inputs, terminal output, screenshots and reports as private. Use a private non-synced folder outside Git. Remove each copy separately. |
| Build, tests and publishing | Reviewers and runners may see only synthetic fixtures. Public Pages receives keyboard drawings only. | Never attach profiles, logs, debug dumps or personal reports to a PR, CI artifact, release or telemetry service. |

## Failure cases

- A password typed in the wrong window may match a prompt prefix by chance. Matching positions and broken pairs can reveal partial progress. Restricting the vocabulary limits exposure. Never add arbitrary text fields, global listeners or event histories to this collector.
- Rare symbols, adjacent pairs and small samples can identify text. Timestamps and app names make linkage easier. Even counts are not anonymous. Do not export timings, device identifiers, app names, raw errors or mismatch contents.
- A compromised dependency, build script or update could transmit secrets, open URLs or abuse a user-selected file. Keep the runtime dependency-free, inspect the signed bundle and require independent review. Sandboxing cannot protect against a compromised OS, malicious firmware, every IPC channel or a user sharing a report.
- A crash can expose transient data to system diagnostics. No custom crash uploads, session restoration, input logging, cloud sync or automatic export. Do not share crash reports without inspection.
- Firmware can see keys before macOS does. Moving aggregation onto a keyboard still risks capturing secrets. Never transmit raw events or enable passive capture as a side effect of a firmware update.

## Change policy

Reject changes that introduce hidden capture, make stopping ambiguous, expand export contents without a documented need, or require desktop permissions for practice. Treat a failed privacy check as a release blocker. Keep the last reviewed build and investigate with synthetic data only.

Changes to inputs, storage, entitlements, dependencies, build scripts, workflows or this policy require explicit owner approval and an independent reviewer of the final diff. Review the effective artifact and negative tests. No automatic approval counts as independent review. This policy alone does not enforce GitHub branch protection.

Passive collection remains out of scope. Before reconsidering it, document the question that cannot be answered with synthetic or deliberately supplied data, show how secrets are excluded before collection, evaluate reconstruction risk, prove retention and deletion behavior, and obtain a separate owner decision. If exclusion cannot be demonstrated, reject the design.
