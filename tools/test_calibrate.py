"""Synthetic checks for offline calibration. No keyboard events are generated."""

import base64
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import unittest

if __package__:
    from . import calibrate
else:
    import calibrate


ROOT = Path(__file__).resolve().parents[1]
MINI = (ROOT / "examples/mini.json").read_text(encoding="utf-8")


def payload(page):
    return json.loads(page.split('id="positions">')[1].split("</script>")[0])


class CalibrationTests(unittest.TestCase):
    def test_supported_geometries(self):
        page = calibrate.render(MINI)
        self.assertEqual(len(payload(page)), 4)
        self.assertEqual(payload(page)[1]["y"], -1)
        self.assertEqual(payload(page)[3]["label"], " ")
        torn = (ROOT / "examples/tornblue.json").read_text(encoding="utf-8")
        self.assertEqual(len(payload(calibrate.render(torn))), 44)

    def test_invalid_geometry(self):
        for change in ({"finger": "LL"}, {"id": "thumb"}, {"id": ""},
                       {"x": True}, {"y": float("nan")}, {"y": 1e15}):
            layout = json.loads(MINI)
            layout["positions"][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                calibrate.render(json.dumps(layout))
        for text in ("{}", "null", '{"x":1,"x":2}', MINI.replace('"u"', '"mm"')):
            with self.assertRaises(ValueError):
                calibrate.render(text)

    def test_csp_and_label_escaping(self):
        layout = json.loads(MINI)
        hostile = "</script><script>alert(1)</script>"
        layout["positions"][0]["tap"] = hostile
        layout["positions"][0]["id"] = "__proto__"
        layout["layers"]["symbols"]["home"] = "ignored-layer-data"
        page = calibrate.render(json.dumps(layout))
        self.assertEqual(payload(page)[0]["label"], hostile)
        self.assertNotIn(hostile, page)
        self.assertNotIn("ignored-layer-data", page)
        self.assertEqual(page.count("<script>"), 1)
        js = page.split("<script>")[1].split("</script>")[0]
        digest = base64.b64encode(hashlib.sha256(js.encode()).digest()).decode()
        self.assertIn("script-src 'sha256-" + digest + "'", page)
        self.assertIn("connect-src 'none'", page)
        for forbidden in ("innerHTML", "keydown", "keyup", "keypress", "localStorage",
                          "sessionStorage", "fetch(", "console.", "indexedDB"):
            self.assertNotIn(forbidden, js)

    @unittest.skipUnless(shutil.which("node"), "Node required to exercise JS weights")
    def test_weights(self):
        page = calibrate.render(MINI)
        # Exercise the exact pure model used by the page without opening a browser.
        model = page.split("<script>")[1].split("function describe")[0]
        fixture = "const document={getElementById:()=>({textContent:" + json.dumps(
            json.dumps(payload(page))) + "})};\n"
        exercise = """
        ratings.set(0, 2);
        ratings.set(4, 1);
        ratings.set(tasks.length-1, 3);
        const partial=weights();
        ratings.clear();
        process.stdout.write(JSON.stringify([partial,weights()]));
        """
        output = subprocess.check_output(["node", "-"], input=fixture + model + exercise,
                                         text=True, timeout=10)
        self.assertEqual(json.loads(output), [
            {"reach": {"home": 0.5}, "finger": {"LI": 1.25}, "thumb": 1,
             "imbalance": 0, "travel": 1, "hold": 0},
            {"reach": {}, "finger": {}, "thumb": 0,
             "imbalance": 0, "travel": 1, "hold": 0},
        ])


if __name__ == "__main__":
    unittest.main()
