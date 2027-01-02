"""Run with python3 -m unittest discover -s tools -p test_zmk_import.py."""

import json
import subprocess
import sys
import unittest

import zmk_import as zmk

GEOMETRY = [{"x": 0, "y": 0}, {"x": 1, "y": 0.25}]
FINGERS = ["LI", "RT"]
SAMPLE = """
#define NUMBER 1
/ {
    keymap {
        compatible = "zmk,keymap";
        base {
            label = "Letters";
            bindings = <&mt LCTRL X /* &kp Q */ &lt NUMBER SPACE>;
            sensor-bindings = <&inc_dec_kp LEFT RIGHT>;
        };
        digits {
            display-name = "Digits";
            bindings = <&kp N8 &trans>;
        };
    };
};
"""


class ImportTests(unittest.TestCase):
    def test_indexed_layer_and_finger_order(self):
        layout, omitted = zmk.convert(SAMPLE, GEOMETRY, FINGERS)
        self.assertEqual(layout["positions"], [
            dict(id="p0", x=0, y=0, finger="LI", tap="x", hold={"modifier": "LCTRL"}),
            dict(id="p1", x=1, y=0.25, finger="RT", tap=" ", hold={"layer": "Digits"}),
        ])
        self.assertEqual(layout["layers"], {"Digits": {"p0": "8"}})
        self.assertEqual(omitted, {"sensor-bindings": 1})

    def test_explicitly_unmodeled_keycodes(self):
        layout, omitted = zmk.convert(SAMPLE.replace("N8", "LG(C)"), GEOMETRY, FINGERS)
        self.assertEqual(layout["layers"]["Digits"], {})
        self.assertEqual(omitted["LG(C)"], 1)

    def test_bad_inputs(self):
        for old, new in [("&trans", ""), ("&mt", "&magic"), ("NUMBER 1", "NUMBER 2"),
                         ("&kp N8", "&kp N8 N9"), ("Digits", "Letters"),
                         ("&lt NUMBER SPACE", "&kp SPACE"), ("#define", "#ifdef")]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                zmk.convert(SAMPLE.replace(old, new), GEOMETRY, FINGERS)
        for geometry, fingers in [(GEOMETRY, ["LI"]), (GEOMETRY, ["LI", "XX"]),
                                  ([{"x": float("inf"), "y": 0}] * 2, FINGERS)]:
            with self.assertRaises(ValueError):
                zmk.convert(SAMPLE, geometry, fingers)

    def test_live_board_cli(self):
        command = [sys.executable, str(zmk.ROOT / "tools/zmk_import.py")]
        first = subprocess.run(command, capture_output=True, check=True)
        again = subprocess.run(command, capture_output=True, check=True)
        self.assertEqual(first.stdout, again.stdout)
        model = json.loads(first.stdout)
        self.assertEqual(model["version"], 1)
        coords = [{"x": p["x"], "y": p["y"]} for p in model["positions"]]
        self.assertEqual(coords, json.loads(zmk.GEOMETRY.read_text()))
        self.assertTrue(model["layers"])


if __name__ == "__main__":
    unittest.main()
