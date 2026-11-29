"""Run every test suite: pytest (backend), vitest (frontend units), Playwright (end-to-end).

    python scripts/test_all.py            # all three
    python scripts/test_all.py --skip-e2e
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND, FRONTEND = ROOT / "backend", ROOT / "frontend"
IS_WIN = sys.platform == "win32"
PY = BACKEND / ".venv" / ("Scripts/python.exe" if IS_WIN else "bin/python")


def run(name: str, cmd: list[str], cwd: Path) -> bool:
    print(f"\n=== {name} ===")
    return subprocess.run(cmd, cwd=cwd, shell=IS_WIN and cmd[0] == "npm").returncode == 0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-e2e", action="store_true")
    args = ap.parse_args()
    results = {
        "backend (pytest)": run("backend (pytest)", [str(PY), "-m", "pytest"], BACKEND),
        "frontend (vitest)": run("frontend (vitest)", ["npm", "test"], FRONTEND),
    }
    if not args.skip_e2e:
        results["end-to-end (playwright)"] = run("end-to-end (playwright)", ["npm", "run", "e2e"], FRONTEND)
    print("\n=== summary ===")
    for k, ok in results.items():
        print(f"{'PASS' if ok else 'FAIL'}  {k}")
    sys.exit(0 if all(results.values()) else 1)


if __name__ == "__main__":
    main()
