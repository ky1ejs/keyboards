"""Render a self-contained, offline comfort exercise from a v1 keyboard layout."""

import argparse
import base64
import hashlib
import json
import math
from pathlib import Path
import sys


def unique_object(fields):
    obj = dict(fields)
    if len(fields) != len(obj):
        raise ValueError("Duplicate JSON keys")
    return obj


def positions(layout):
    """Read just the geometry and labels used by the exercise."""
    if (not isinstance(layout, dict) or type(layout.get("version")) is not int
            or layout["version"] != 1 or layout.get("unit") != "u"
            or not isinstance(layout.get("layers"), dict)
            or not isinstance(layout.get("positions"), list)
            or not 1 <= len(layout["positions"]) <= 512):
        raise ValueError("Expected v1 layout")
    seen = set()
    result = []
    for p in layout["positions"]:
        if not isinstance(p, dict):
            raise ValueError("Invalid physical position")
        key, finger, label = p.get("id"), p.get("finger"), p.get("tap") or ""
        x, y = p.get("x"), p.get("y")
        if (not isinstance(key, str) or not key or key in seen
                or not isinstance(label, str)
                or finger not in ("LP", "LR", "LM", "LI", "LT", "RT", "RI", "RM", "RR", "RP")
                or any(type(v) not in (int, float) or not math.isfinite(v) or abs(v) > 256
                       for v in (x, y))):
            raise ValueError("Invalid position data")
        # Lone surrogate escapes would fail to round-trip through the Rust reader.
        key.encode("utf-8")
        label.encode("utf-8")
        seen.add(key)
        result.append(dict(id=key, finger=finger, label=label, x=x, y=y))
    return result


def render(source):
    layout = json.loads(source, object_pairs_hook=unique_object)
    data = json.dumps(positions(layout), ensure_ascii=True, separators=(",", ":"))
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    script = template.split("<script>", 1)[1].split("</script>", 1)[0]
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    # Keep even adversarial labels inside the inert data block.
    return template.replace("@SCRIPT_HASH@", digest).replace("@POSITIONS@", data.replace("<", r"\u003c"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layout", type=Path)
    args = parser.parse_args()
    try:
        page = render(args.layout.read_text(encoding="utf-8"))
    except (ValueError, OverflowError, RecursionError, OSError):
        sys.exit("Unable to read a supported UTF-8 v1 layout. See docs/calibration.md.")
    sys.stdout.buffer.write(page.encode("utf-8"))


if __name__ == "__main__":
    main()
