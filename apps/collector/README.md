# Keyboard practice

A local macOS 14+ prototype for testing workload v1 exports on any keyboard. The
exercise uses a fixed synthetic prompt. A perfect run gives the same counts on
every keyboard, so it cannot estimate daily habits, identify the fastest layout,
or reveal which firmware layer or hold-tap decision produced a character.

## Privacy and retention

- The app opens paused. Only the focused practice view handles key-down events
  during an explicitly started exercise. No global monitors, clipboard reads,
  Input Monitoring permission, networking, analytics or background recording.
- Each match increments a count keyed by the expected prompt character.
  An uninterrupted pair of matches also increments a pair count. A mismatch
  breaks adjacency and leaves progress unchanged. The session retains the
  progress index and aggregate counters in memory, with no raw event history,
  timestamps, device identifiers or user-entered strings.
- **Delete session** resets memory. Quitting also clears the session.
  **Export JSON** writes an unencrypted file only when requested. Even aggregate
  pairs can reveal text. Use a private local folder outside Git and cloud sync.
  Remove saved files separately in Finder.

## Try it

From this directory, with Xcode and Swift 6 installed, run `swift run Practice`.
Click **Start**, then type the highlighted character. The ␣ marker means Space.
Use **Pause** or Escape to stop. Switching windows or leaving the prompt pauses
the exercise. Returning requires **Resume**. Completing the prompt stops input.
Export a paused or completed exercise to get the same structure as the
[engine example](../../examples/workload.json).

## Verification

Run `swift test` here for synthetic session tests. From the repository root,
`scripts/check-collector` also builds Release and runs Periphery on Apple silicon.
The workflow pins the scanner version and checksum. For a manual smoke test,
check that typing before Start has no effect, switch apps mid-exercise, verify
the count stays fixed until Resume, and confirm Delete disables export.
