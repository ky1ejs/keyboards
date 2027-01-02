"""Regression checks for the focused collector. Run from apps/collector."""
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

from verify import EXPECTED, check_permissions

BANNED = {
    "event capture": r"CGEvent|add(Global|Local)Monitor|IOHID|AXUIElement|NSEvent|InputMonitoring",
    "clipboard": r"Pasteboard|UIPaste|readObjects|pasteboard",
    "network or IPC": r"URLSession|URLRequest|NWConnection|socket\s*\(|NSWorkspace|NSAppleScript|XPC|Process\s*\(",
    "diagnostics": r"\b(print|debugPrint|dump|NSLog|Logger|os_log|OSLog|FileHandle|fputs)\b",
    "persistence": r"UserDefaults|AppStorage|SceneStorage|SwiftData|CoreData|NSUbiquitous|createFile",
    "analytics": r"Sentry|Crashlytics|Telemetry|Analytics|Segment|Mixpanel",
}


def audit(source):
    for category, pattern in BANNED.items():
        if re.search(pattern, source):
            raise ValueError(category)
    for module in re.findall(r"\bimport\s+(\w+)", source):
        if module not in {"Foundation", "SwiftUI", "UniformTypeIdentifiers"}:
            raise ValueError("unexpected import")


def package(manifest):
    if manifest["dependencies"] or {t["name"] for t in manifest["targets"]} != {"Practice", "PracticeTests"}:
        raise ValueError("dependency or target drift")


def validate(directory, stdout, stderr):
    if stdout or stderr:
        raise ValueError("unexpected diagnostic output")
    if set(directory.iterdir()) != {directory / "export.json"}:
        raise ValueError("unexpected file")
    expected = {"version": 1, "counts": {"i": 1, "f": 1, " ": 1}, "pairs": [["f", " ", 1]]}
    if json.loads((directory / "export.json").read_text()) != expected:
        raise ValueError("unexpected export")


class Privacy(unittest.TestCase):
    def test_source(self):
        root = Path("Sources")
        files = set(root.rglob("*.swift"))
        self.assertEqual(files, {root / "Practice/Practice.swift", root / "Practice/Session.swift"})
        for path in files:
            self.assertFalse(path.is_symlink())
            audit(path.read_text())
        package(json.loads(subprocess.check_output(["swift", "package", "dump-package"])))
        self.assertNotIn("upload-artifact", Path("../../.github/workflows/collector.yml").read_text())

    def test_policy_rejections(self):
        for sample in ("CGEvent.tapCreate", "NSEvent.addGlobalMonitor", "NSPasteboard.general",
                       "URLSession.shared", "print(secret)", "Logger()", "UserDefaults.standard",
                       "Analytics.start()", "import Network"):
            with self.subTest(api=sample), self.assertRaises(ValueError):
                audit(sample)
        with self.assertRaises(ValueError):
            package({"dependencies": ["external"]})
        for permissions in ({}, dict(EXPECTED, **{"com.apple.security.network.client": True}),
                            dict.fromkeys(EXPECTED, False)):
            with self.assertRaises(ValueError):
                check_permissions(permissions)

    def test_canaries(self):
        # The harness is never bundled. Capture diagnostics without echoing input.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run = root / "run"
            run.mkdir()
            binary = root / "fixture"
            subprocess.run(["swiftc", "Sources/Practice/Session.swift", "Packaging/Canary.swift",
                            "-o", binary], check=True)
            result = subprocess.run([binary], cwd=run, capture_output=True, timeout=15)
            self.assertEqual(result.returncode, 0)
            validate(run, result.stdout, result.stderr)
            for out, err in ((b"secret", b""), (b"", b"secret")):
                with self.assertRaises(ValueError):
                    validate(run, out, err)
            extra = run / "trace"
            extra.touch()
            with self.assertRaises(ValueError):
                validate(run, b"", b"")
            extra.unlink()
            (run / "export.json").write_text('{"raw":"secret"}')
            with self.assertRaises(ValueError):
                validate(run, b"", b"")


if __name__ == "__main__":
    unittest.main()
