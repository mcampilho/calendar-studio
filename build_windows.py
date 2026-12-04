"""Build the standalone Windows x64 desktop application."""
import argparse
import platform
import sys
from pathlib import Path

from PyInstaller.__main__ import run


ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    if sys.platform != "win32" or platform.machine().lower() not in ("amd64", "x86_64"):
        parser.error("Build this executable on 64-bit Windows with x64 Python.")
    work = ROOT / ".build" / "windows"
    run([
        "--noconfirm", "--onedir", "--console", "--hide-console", "hide-early", "--noupx",
        "--name", "Calendar-Studio-Windows-x64",
        "--distpath", str(args.dist.resolve()),
        "--workpath", str(work / "work"),
        "--specpath", str(work),
        "--add-data", f"{ROOT / 'art'}:art",
        "--add-data", f"{ROOT / 'LICENSE'}:.",
        "--collect-submodules", "holidays",
        "--collect-data", "holidays",
        "--collect-data", "babel",
        str(ROOT / "calendar_studio.py"),
    ])


if __name__ == "__main__":
    main()
