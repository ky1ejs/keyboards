"""Check physical position counts for ZMK boards using literal layer bindings.

Expects one inline keymap node with flat layer children. Counts each explicit
&behavior, including &none and &trans. Does not expand includes or macros,
evaluate preprocessor conditions, or validate binding arguments or key order.
"""

import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]


def layer_counts(source):
    source = re.sub(r"/\*.*?\*/|//[^\n]*", " ", source, flags=re.S)
    node = re.search(r'compatible\s*=\s*"zmk,keymap"\s*;', source)
    if not node:
        raise ValueError('missing inline compatible = "zmk,keymap"')
    body = source[node.end():]
    count = 0
    while not body.lstrip().startswith("}"):
        layer = re.match(r"\s*([\w-]+)\s*\{([^{}]*)\}\s*;", body)
        if not layer:
            raise ValueError("expected a flat layer node or a closing brace")
        name, properties = layer.groups()
        bindings = re.search(r"(?:^|;)\s*bindings\s*=\s*<([^;]*)>\s*;", properties)
        if not bindings:
            raise ValueError(f"{name} needs explicit bindings = <...>")
        yield name, len(re.findall(r"&[A-Za-z_]\w*", bindings[1]))
        count += 1
        body = body[layer.end():]
    if not count:
        raise ValueError("no layers found")


def check(keymap, geometry):
    keys = json.loads(geometry.read_text(encoding="utf-8"))
    if not isinstance(keys, list) or not keys:
        raise ValueError(f"{geometry} must contain a nonempty position array")
    for index, key in enumerate(keys):
        if not isinstance(key, dict) or any(type(key.get(axis)) not in (int, float) for axis in ("x", "y")):
            raise ValueError(f"{geometry} position {index} needs numeric x and y")
    layers = list(layer_counts(keymap.read_text(encoding="utf-8")))
    for name, actual in layers:
        if actual != len(keys):
            raise ValueError(f"{name} has {actual} bindings, expected {len(keys)} from {geometry}")
    print(f"{keymap.stem}: {len(layers)} layers, {len(keys)} positions each")


def main():
    keymaps = sorted((ROOT / "keymaps").glob("*/*.keymap"))
    if not keymaps:
        sys.exit("No keymaps found under keymaps/<board>/<board>.keymap")
    for path in keymaps:
        board = path.parent.name
        if path.stem != board:
            sys.exit(f"{path} should be named {board}.keymap")
        try:
            geometry = ROOT / "keyboards" / board / "geometry.json"
            check(path, geometry)
            conf = ROOT / "firmware" / "zmk" / f"{board}.conf"
            for extension, target in (("keymap", path), ("json", geometry), ("conf", conf)):
                link = ROOT / "config" / f"{board}.{extension}"
                if not link.is_symlink() or not link.samefile(target):
                    raise ValueError(f"{link} should point to {target}")
        except (OSError, ValueError) as error:
            sys.exit(f"{path}: {error}")


if __name__ == "__main__":
    main()
