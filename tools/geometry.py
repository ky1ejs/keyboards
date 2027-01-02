"""Model new physical key centers without changing tap and hold assignments."""

import argparse
import json
import math
from pathlib import Path

FINGERS = {hand + finger for hand in "LR" for finger in "PRMIT"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def number(value):
    require(type(value) in (float, int) and math.isfinite(value), "expected a finite number")
    return value


def pair(values):
    require(isinstance(values, list) and len(values) == 2, "expected an [x, y] pair")
    return number(values[0]), number(values[1])


def ids(values):
    require(isinstance(values, list) and all(isinstance(v, str) and v for v in values),
            "expected a list of position IDs")
    require(len(set(values)) == len(values), "repeated position ID")
    return values


def rotate(x, y, degrees):
    angle = math.radians(degrees)
    c, s = math.cos(angle), math.sin(angle)
    return x * c - y * s, x * s + y * c


def variant(layout, plan, *, base=False, reach=False):
    require(layout["version"] == 1 and layout["unit"] == "u", "expected v1 layout in key pitches")
    require(set(plan) <= {"pitch_mm", "homes_u", "remove", "columns", "thumb_arcs"},
            "unknown geometry option")
    pitch = number(plan["pitch_mm"])
    require(pitch > 0, "pitch_mm must be positive")
    positions = {}
    for p in layout["positions"]:
        key = p["id"]
        require(isinstance(key, str) and key and key not in positions, "invalid or duplicate ID")
        require(p["finger"] in FINGERS, "invalid finger")
        positions[key] = dict(p, x=number(p["x"]), y=number(p["y"]))
    require(positions, "no positions")
    homes = {name: pair(point) for name, point in plan["homes_u"].items()}
    require(set(homes) == {p["finger"] for p in positions.values()},
            "homes_u must match the source finger assignments")

    moved = set()
    for key in ids(plan.get("remove", [])):
        p = positions[key]
        require(not (p.get("tap") or p.get("hold") or any(key in layer for layer in layout["layers"].values())),
                f"{key} is bound on the base or another layer")
        del positions[key]
    require(positions, "cannot remove every position")

    def group(spec, fields):
        require(set(spec) == fields, f"expected fields {sorted(fields)}")
        keys = ids(spec["ids"])
        require(keys and not moved.intersection(keys), "empty or overlapping transformation group")
        moved.update(keys)
        selected = [positions[k] for k in keys]
        require(len({p["finger"] for p in selected}) == 1, "use a single finger per group")
        return selected

    def place(p, x, y):
        p.update(x=round(number(x), 9), y=round(number(y), 9))

    for column in plan.get("columns", []):
        selected = group(column, {"ids", "pivot", "offset_mm", "splay_deg"})
        require(column["pivot"] in column["ids"], "column pivot must belong to its group")
        pivot = positions[column["pivot"]]
        cx, cy = pivot["x"], pivot["y"]
        dx, dy = pair(column["offset_mm"])
        for p in selected:
            x, y = rotate(p["x"] - cx, p["y"] - cy, number(column["splay_deg"]))
            place(p, cx + x + dx / pitch, cy + y + dy / pitch)

    for arc in plan.get("thumb_arcs", []):
        selected = group(arc, {"ids", "center_u", "radius_mm", "start_deg", "step_deg"})
        require(selected[0]["finger"].endswith("T"), "thumb arc requires thumb positions")
        cx, cy = pair(arc["center_u"])
        radius = number(arc["radius_mm"]) / pitch
        require(radius > 0, "thumb radius must be positive")
        for i, p in enumerate(selected):
            x, y = rotate(radius, 0, number(arc["start_deg"]) + i * number(arc["step_deg"]))
            place(p, cx + x, cy + y)

    require(len({(p["x"], p["y"]) for p in positions.values()}) == len(positions),
            "duplicate key centers")
    result = layout if base else dict(layout, positions=list(positions.values()))
    if not reach:
        return result
    # Zero the engine's default effort terms so the total has units of mm.
    costs = {}
    for p in result["positions"]:
        hx, hy = homes[p["finger"]]
        distance = pitch * math.hypot(p["x"] - hx, p["y"] - hy)
        require(distance <= 1_000_000, "reach exceeds the engine weight limit")
        costs[p["id"]] = round(distance, 9)
    return {"finger": dict.fromkeys(sorted(homes), 0), "travel": 0, "reach": costs}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layout", type=Path, help="v1 layout JSON")
    parser.add_argument("plan", type=Path, help="geometry plan JSON")
    parser.add_argument("--base", action="store_true", help="use original positions")
    parser.add_argument("--reach", action="store_true", help="emit millimeter reach weights")
    args = parser.parse_args()
    try:
        layout = json.loads(args.layout.read_text(encoding="utf-8"))
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
        result = variant(layout, plan, base=args.base, reach=args.reach)
        print(json.dumps(result, allow_nan=False, indent=2))
    except (ValueError, OSError, OverflowError, TypeError, AttributeError, KeyError) as exc:
        parser.error(f"invalid geometry input: {exc}")


if __name__ == "__main__":
    main()
