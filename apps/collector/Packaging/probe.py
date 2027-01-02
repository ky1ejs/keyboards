"""Run a test-only executable with the same permissions as Practice."""
from pathlib import Path
import socket
import subprocess
import tempfile

from verify import verify

with tempfile.TemporaryDirectory() as tmp:
    app = Path(tmp) / "Probe.app"
    binary = app / "Contents/MacOS/Practice"
    binary.parent.mkdir(parents=True)
    info = Path("Packaging/Info.plist").read_text()
    (app / "Contents/Info.plist").write_text(info.replace("practice.sandbox", "practice.probe"))
    subprocess.run(["swiftc", "-warnings-as-errors", "Packaging/Probe.swift", "-o", Path(tmp) / "probe"], check=True)
    subprocess.run(["cp", "-X", Path(tmp) / "probe", binary], check=True)
    subprocess.run(["codesign", "--force", "--sign", "-", "--options", "runtime",
                    "--entitlements", "Packaging/Practice.entitlements", app], check=True)
    verify(app)
    test = Path(tmp) / "outside-container"
    test.touch()
    test.unlink()
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        subprocess.run([binary, test, str(listener.getsockname()[1])], timeout=15, check=True)
    if test.exists():
        raise RuntimeError("sandbox permitted an unrelated write")
