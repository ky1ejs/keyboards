"""Synthetic-only tests for corpus aggregation and file boundaries."""

import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().with_name("corpus.py")


class CorpusTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.first = self.root / "synthetic-private-name"
        self.first.write_text("aab", encoding="utf-8")
        self.output = self.root / "out.json"

    def invoke(self, *args, success=True):
        run = subprocess.run([sys.executable, SCRIPT, "--output", self.output, *args],
                             capture_output=True, timeout=10)
        self.assertEqual(run.stdout, b"")
        if success:
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(run.stderr, b"")
            return json.loads(self.output.read_text())
        self.assertNotEqual(run.returncode, 0)
        self.assertNotIn(b"synthetic-private", run.stderr)
        self.assertNotIn(os.fsencode(self.root), run.stderr)
        self.assertNotIn(b"Traceback", run.stderr)

    def test_default_private_counts(self):
        self.assertEqual(self.invoke(self.first),
                         {"version": 1, "counts": {"a": 2, "b": 1}, "pairs": []})
        self.assertEqual(stat.S_IMODE(self.output.stat().st_mode), 0o600)
        self.assertEqual(set(self.root.iterdir()), {self.output, self.first})

    def test_newlines_unicode_and_file_boundaries(self):
        other = self.root / "other"
        other.write_bytes("\ufeffA\r\n\tλ".encode())
        self.assertEqual(self.invoke("--pairs", self.first, other), {
            "version": 1,
            "counts": {"a": 2, "b": 1, "A": 1, "Enter": 1, "Tab": 1, "λ": 1},
            "pairs": [["A", "Enter", 1], ["Enter", "Tab", 1], ["Tab", "λ", 1],
                      ["a", "a", 1], ["a", "b", 1]],
        })

    def test_chunk_boundary(self):
        self.first.write_text("a" * 65536 + "b")
        self.assertEqual(self.invoke("--pairs", self.first)["pairs"],
                         [["a", "a", 65535], ["a", "b", 1]])

    def test_no_partial_output_or_error_leaks(self):
        for data in (b"", b"synthetic-private\xff", b"synthetic-private\x00"):
            self.first.write_bytes(data)
            self.invoke(self.first, success=False)
        self.invoke("--synthetic-private", self.first, success=False)
        self.invoke(self.root, success=False)
        self.invoke(self.root / "missing", success=False)
        self.assertFalse(self.output.exists())

    def test_no_links_or_special_inputs(self):
        link = self.root / "link"
        link.symlink_to(self.first)
        self.invoke(link, success=False)
        directory = self.root / "linked"
        directory.symlink_to(self.root)
        self.invoke(directory / self.first.name, success=False)
        fifo = self.root / "fifo"
        os.mkfifo(fifo)
        self.invoke(fifo, success=False)
        self.assertFalse(self.output.exists())
        self.output = directory / "out.json"
        self.invoke(self.first, success=False)
        self.assertFalse(self.output.exists())

    def test_no_overwrite_or_checkout_outputs(self):
        self.output.symlink_to(self.first)
        self.invoke(self.first, success=False)
        self.assertEqual(self.first.read_text(), "aab")
        self.output.unlink()
        self.output.write_text("unchanged")
        self.invoke(self.first, success=False)
        self.assertEqual(self.output.read_text(), "unchanged")
        self.output.unlink()
        (self.root / ".git").touch()
        self.invoke(self.first, success=False)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
