"""Build a private v1 workload from explicitly selected UTF-8 text files."""

import argparse
from collections import Counter
from contextlib import contextmanager
import json
import os
from pathlib import Path
import secrets
import stat
import sys


class Arguments(argparse.ArgumentParser):
    def error(self, _message):
        # argparse normally echoes unknown arguments, which can include private paths.
        self.exit(2, "Invalid arguments. Use --help for usage.\n")


@contextmanager
def parent_directory(path):
    """Walk each component without following symlinks, including on macOS."""
    if not path.name or path.name == "..":
        raise ValueError
    directory = os.open("/" if path.is_absolute() else ".", os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in path.parent.parts[int(path.is_absolute()):]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                            dir_fd=directory)
            os.close(directory)
            directory = child
        yield directory
    finally:
        os.close(directory)


def tokens(path):
    with parent_directory(path) as directory:
        info = os.stat(path.name, dir_fd=directory, follow_symlinks=False)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY
        fd = os.open(path.name, flags, dir_fd=directory)
        with os.fdopen(fd, encoding="utf-8-sig", newline=None) as source:
            if not os.path.samestat(info, os.fstat(fd)):
                raise ValueError
            for chunk in iter(lambda: source.read(65536), ""):
                for char in chunk:
                    if char == "\n":
                        yield "Enter"
                    elif char == "\t":
                        yield "Tab"
                    elif ord(char) < 32 or 127 <= ord(char) <= 159:
                        raise ValueError
                    else:
                        yield char


def workload(paths, pairs=False):
    counts = Counter()
    adjacent = Counter()
    for path in paths:
        previous = None
        for token in tokens(path):
            counts[token] += 1
            if counts[token] > 0xFFFFFFFF:
                raise ValueError
            if pairs and previous is not None:
                adjacent[previous, token] += 1
            previous = token
    if not counts:
        raise ValueError
    return {
        "version": 1,
        "counts": dict(sorted(counts.items())),
        "pairs": [[a, b, n] for (a, b), n in sorted(adjacent.items())],
    }


def save(output, data):
    with parent_directory(output) as directory:
        # Avoid putting sensitive profiles in a checkout, even in an ignored path.
        dest = output.parent.resolve(strict=True)
        for ancestor in (dest, *dest.parents):
            if ancestor.name == ".git" or os.path.lexists(ancestor / ".git"):
                raise ValueError
        temporary = ".corpus-" + secrets.token_hex(16)
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600,
                     dir_fd=directory)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(data, stream, separators=(",", ":"))
                stream.write("\n")
            # Publish only a complete file, never overwrite a file or follow a link.
            os.link(temporary, output.name, src_dir_fd=directory, dst_dir_fd=directory)
        finally:
            os.unlink(temporary, dir_fd=directory)


def main():
    parser = Arguments(description=__doc__, allow_abbrev=False)
    parser.add_argument("--output", required=True, type=Path,
                        help="new private file outside any Git checkout")
    parser.add_argument("--pairs", action="store_true",
                        help="include adjacent pairs, which can reveal short passages")
    parser.add_argument("files", nargs="+", type=Path, help="explicit UTF-8 text files")
    args = parser.parse_args()
    try:
        save(args.output, workload(args.files, args.pairs))
    except (OSError, ValueError, OverflowError):
        sys.exit("Cannot create profile. Check the selected files and destination. See --help.")


if __name__ == "__main__":
    main()
