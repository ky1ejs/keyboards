"""Import a literal ZMK keymap into the v1 analysis format. See zmk-import.md."""

import argparse
from collections import Counter
import json
import math
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
KEYMAP = ROOT / "keymaps/tornblue/tornblue.keymap"
GEOMETRY = ROOT / "keyboards/tornblue/geometry.json"
TORNBLUE = "LP LP LR LM LI LI RI RI RM RR RP RP".split() * 3 + "LT LT LT LT RT RT RT RT".split()
TAPS = {
    "ESC": "Escape", "RET": "Enter", "TAB": "Tab", "SPACE": " ",
    "BSPC": "Backspace", "DEL": "Delete", "LEFT": "Left", "RIGHT": "Right",
    "UP": "Up", "DOWN": "Down", "HOME": "Home", "END": "End", "INS": "Insert",
    "PG_DN": "PageDown", "PG_UP": "PageUp", "SQT": "'", "COMMA": ",",
    "DOT": ".", "FSLH": "/", "EXCL": "!", "AT": "@", "LBRC": "{", "RBRC": "}",
    "PLUS": "+", "AMPS": "&", "LPAR": "(", "RPAR": ")", "EQUAL": "=",
    "ASTRK": "*", "LBKT": "[", "RBKT": "]", "DLLR": "$", "MINUS": "-",
    "COLON": ":", "GRAVE": "`", "HASH": "#", "PIPE": "|", "TILDE": "~",
    "PRCNT": "%", "CARET": "^", "BSLH": "\\", "SEMI": ";",
    **{chr(c): chr(c).lower() for c in range(65, 91)},
    **{f"N{i}": str(i) for i in range(10)},
    **{f"F{i}": f"F{i}" for i in range(1, 13)},
}


def parse_layers(source, size):
    """Keep labels for display but resolve layer holds by firmware index."""
    source = re.sub(r"/\*.*?\*/|//[^\n]*", " ", source, flags=re.S)
    if re.search(r"^\s*#\s*(?:if|else|elif|endif|undef)", source, re.M):
        raise ValueError("conditional compilation is unsupported")
    chunks = re.split(r'compatible\s*=\s*"zmk,keymap"\s*;', source)
    if len(chunks) != 2:
        raise ValueError("expected one literal zmk,keymap")
    body = chunks[1].strip()
    layers = {}
    while not re.match(r"}\s*;", body):
        node = re.match(r"[\w-]+\s*\{([^{}]*)\}\s*;", body)
        if not node:
            raise ValueError("expected flat inline layer definitions")
        props = node.group(1)
        labels = re.findall(r'(?:^|;)\s*(?:display-name|label)\s*=\s*"([^"]+)"', props)
        bindings = re.findall(r"(?:^|;)\s*bindings\s*=\s*<([^<>;]+)>\s*(?=;)", props)
        if len(labels) != 1 or labels[0] in layers or len(bindings) != 1:
            raise ValueError("each layer needs a unique label and one literal bindings array")
        prefix, *cells = bindings[0].split("&")
        if prefix.strip() or len(cells) != size or not all(cell.strip() for cell in cells):
            raise ValueError(f"{labels[0]} needs {size} explicit bindings")
        layers[labels[0]] = [cell.split() for cell in cells]
        body = body[node.end():].strip()
    if not layers:
        raise ValueError("empty keymap")
    return source, layers


def convert(source, geometry, fingers):
    if not isinstance(geometry, list) or not geometry:
        raise ValueError("geometry must be a nonempty position array")
    if not isinstance(fingers, list) or len(fingers) != len(geometry):
        raise ValueError("supply one finger per position")
    positions = []
    for i, (point, finger) in enumerate(zip(geometry, fingers)):
        if not isinstance(point, dict) or set(point) != {"x", "y"} or not all(
            type(v) in (int, float) and math.isfinite(v) for v in point.values()
        ):
            raise ValueError(f"p{i} needs finite x,y coordinates in key pitches")
        if finger not in TORNBLUE:
            raise ValueError(f"invalid finger at p{i}")
        positions.append(dict(id=f"p{i}", finger=finger, **point))

    source, layers = parse_layers(source, len(positions))
    names = list(layers)
    numbers = dict(re.findall(r"^\s*#define\s+(\w+)\s+([0-9]+)[ \t]*$", source, re.M))
    # Recognize this repo's named hold-taps only when their delegates match.
    holds = {"lt": "layer", "mt": "modifier"}
    for name, props in re.findall(r"(\w+):\s*[\w-]+\s*\{([^{}]*)\}", source):
        if '"zmk,behavior-hold-tap"' in props:
            match = re.search(r"bindings\s*=\s*<\s*&(mo|kp)\s*>\s*,\s*<\s*&kp\s*>\s*;", props)
            if match:
                holds[name] = "layer" if match[1] == "mo" else "modifier"

    triggers = {}
    routes = {name: {} for name in names[1:]}
    omitted = Counter()
    for layer, cells in layers.items():
        base = layer == names[0]
        for pos, (behavior, *args) in zip(positions, cells):
            key = pos["id"]
            if behavior in {"none", "trans"} and not args:
                continue
            if behavior == "kp" and len(args) == 1:
                code = args[0]
            elif base and behavior in holds and len(args) == 2:
                hold, code = args
                kind = holds[behavior]
                if kind == "layer":
                    index = numbers.get(hold, hold)
                    if not index.isdecimal() or not 0 < int(index) < len(names):
                        raise ValueError(f"unresolved layer {hold} at {key}")
                    hold = names[int(index)]
                    if hold in triggers:
                        raise ValueError(f"duplicate trigger for {hold}")
                    triggers[hold] = key
                pos["hold"] = {kind: hold}
            elif not base and behavior in {"bt", "caps_word"}:
                omitted["&" + behavior] += 1
                continue
            else:
                raise ValueError(f"unsupported or malformed &{behavior} at {layer}/{key}")
            if code not in TAPS:
                omitted[code] += 1
            elif base:
                pos["tap"] = TAPS[code]
            elif triggers.get(layer) != key:
                routes[layer][key] = TAPS[code]
            else:
                omitted["trigger self-tap"] += 1
    if routes.keys() != triggers.keys():
        raise ValueError("each non-base layer needs a single base layer-tap")
    if not any("tap" in p for p in positions):
        raise ValueError("no recognized base taps")
    if "sensor-bindings" in source:
        omitted["sensor-bindings"] = source.count("sensor-bindings")
    return dict(version=1, unit="u", positions=positions, layers=routes), omitted


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keymap", type=Path, default=KEYMAP)
    parser.add_argument("--geometry", type=Path, default=GEOMETRY)
    parser.add_argument("--fingers", type=Path, help="JSON array in position order")
    args = parser.parse_args()
    if args.geometry.resolve() != GEOMETRY.resolve() and not args.fingers:
        parser.error("custom geometry requires --fingers")
    try:
        layout, omitted = convert(
            args.keymap.read_text(encoding="utf-8"),
            json.loads(args.geometry.read_text(encoding="utf-8")),
            json.loads(args.fingers.read_text(encoding="utf-8")) if args.fingers else TORNBLUE,
        )
    except (OSError, ValueError, OverflowError) as error:
        parser.error(str(error))
    if omitted:
        print("Omitted from direct taps:", ", ".join(f"{k} × {n}" for k, n in sorted(omitted.items())),
              file=sys.stderr)
    print(json.dumps(layout, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
