"""Synthetic geometry checks. Run via python3 -m unittest discover -s tools."""

from copy import deepcopy
import json
from pathlib import Path
import unittest

from geometry import variant

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def example(filename):
    return json.loads((EXAMPLES / filename).read_text(encoding="utf-8"))


class GeometryTests(unittest.TestCase):
    def setUp(self):
        self.layout = example("mini.json")
        self.plan = {
            "pitch_mm": 20,
            "homes_u": {"LI": [0, 0], "RI": [2, 0], "RT": [3, 1]},
            "columns": [{"ids": ["home", "top"], "pivot": "home",
                         "offset_mm": [0, 10], "splay_deg": 90}],
        }

    def test_rotate_then_offset_and_reach(self):
        result = variant(self.layout, self.plan)
        centers = [(p["x"], p["y"]) for p in result["positions"]]
        self.assertEqual(centers, [(0, 0.5), (1, 0.5), (2, 0), (3, 1)])
        self.assertEqual(self.layout, example("mini.json"))
        before = variant(self.layout, self.plan, base=True, reach=True)
        after = variant(self.layout, self.plan, reach=True)
        self.assertEqual(before["reach"]["top"], 20)
        self.assertEqual(after["reach"]["home"], 10)
        self.assertAlmostEqual(after["reach"]["top"], 500 ** 0.5)
        self.assertEqual(after["travel"], 0)
        self.assertEqual(set(after["finger"].values()), {0})

    def test_thumb_arc(self):
        self.layout["positions"].append(dict(id="outer", finger="RT", x=4, y=1))
        self.plan["thumb_arcs"] = [{"ids": ["thumb", "outer"], "center_u": [4, 1],
                                    "radius_mm": 40, "start_deg": 0, "step_deg": -90}]
        thumb, outer = variant(self.layout, self.plan)["positions"][-2:]
        self.assertEqual((thumb["x"], thumb["y"]), (6, 1))
        self.assertEqual((outer["x"], outer["y"]), (4, -1))

    def test_removal_must_leave_bindings_intact(self):
        self.layout["positions"].append(dict(id="unused", finger="RI", x=5, y=5))
        self.layout["layers"]["symbols"]["unused"] = "%"
        for key in ["home", "thumb", "unused"]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                variant(self.layout, dict(self.plan, remove=[key]))

    def test_malformed_plans(self):
        for overrides in [{"pitch_mm": 0}, {"homes_u": {}}, {"pitch_mm": float("nan")},
                          {"columns": self.plan["columns"] * 2}, {"unknown": True}]:
            with self.subTest(plan=overrides), self.assertRaises(ValueError):
                variant(self.layout, dict(self.plan, **overrides))
        collision = deepcopy(self.layout)
        collision["positions"][2].update(x=0, y=0.5)
        with self.assertRaises(ValueError):
            variant(collision, self.plan)

    def test_tornblue_variant(self):
        original = example("tornblue.json")
        plan = example("geometry-tornblue.json")
        result = variant(original, plan)
        self.assertEqual(result, variant(original, plan))
        self.assertEqual(result["layers"], original["layers"])
        self.assertEqual(len(result["positions"]), 36)
        retained = [p for p in original["positions"] if p["id"] not in plan["remove"]]
        for old, new in zip(retained, result["positions"]):
            self.assertEqual(new, dict(old, x=new["x"], y=new["y"]))


if __name__ == "__main__":
    unittest.main()
