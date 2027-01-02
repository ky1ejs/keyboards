"""Check the built artifact independently of the signing input."""
import plistlib
from pathlib import Path
import subprocess
import sys

EXPECTED = {
    "com.apple.security.app-sandbox": True,
    "com.apple.security.files.user-selected.read-write": True,
}


def verify(app):
    subprocess.run(["codesign", "--verify", "--deep", "--strict", app], check=True)
    allowed = {"Contents", "Contents/Info.plist", "Contents/MacOS",
               "Contents/MacOS/Practice", "Contents/_CodeSignature",
               "Contents/_CodeSignature/CodeResources"}
    entries = list(app.rglob("*"))
    if (app.is_symlink() or any(p.is_symlink() for p in entries)
            or {str(p.relative_to(app)) for p in entries} != allowed):
        raise ValueError("unexpected bundle contents or helper")
    info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    if info["CFBundleExecutable"] != "Practice":
        raise ValueError("unexpected executable")
    data = subprocess.check_output(["codesign", "-d", "--entitlements", "-", "--xml", app])
    check_permissions(plistlib.loads(data))


def check_permissions(actual):
    if actual.keys() != EXPECTED.keys() or any(v is not True for v in actual.values()):
        raise ValueError("unexpected sandbox permissions")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
