"""One-time setup: backend virtualenv + dependencies, frontend dependencies, production build.

    python scripts/setup.py            # everything
    python scripts/setup.py --no-build # skip the frontend build
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
IS_WIN = sys.platform == "win32"
VENV_PY = BACKEND / ".venv" / ("Scripts/python.exe" if IS_WIN else "bin/python")


def run(cmd: list[str], cwd: Path) -> None:
    print(f"\n$ {' '.join(cmd)}   (in {cwd.relative_to(ROOT)})")
    subprocess.run(cmd, cwd=cwd, check=True, shell=IS_WIN and cmd[0] in ("npm", "npx"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-build", action="store_true")
    ap.add_argument("--dev", action="store_true", help="also install test dependencies (pytest)")
    ap.add_argument("--e2e", action="store_true", help="also download the Playwright Chromium browser")
    args = ap.parse_args()

    if sys.version_info < (3, 11):
        sys.exit("Python 3.11 or newer is required (the project was tested on 3.13).")
    if not VENV_PY.exists():
        print("Creating backend virtual environment ...")
        venv.EnvBuilder(with_pip=True).create(BACKEND / ".venv")
    run([str(VENV_PY), "-m", "pip", "install", "--quiet", "-r", "requirements-dev.txt" if args.dev else "requirements.txt"], BACKEND)

    if not shutil.which("npm"):
        sys.exit("Node.js / npm not found. Install Node 20+ from https://nodejs.org and re-run.")
    run(["npm", "install"], FRONTEND)
    if args.e2e:
        run(["npx", "playwright", "install", "chromium"], FRONTEND)
    if not args.no_build:
        run(["npm", "run", "build"], FRONTEND)
    print("\nSetup complete. Start the application with:  python scripts/run.py")


if __name__ == "__main__":
    main()
