"""Start DependenSee.

    python scripts/run.py                 # API + built UI on http://127.0.0.1:8472
    python scripts/run.py --port 9000     # another port
    python scripts/run.py --dev           # API with auto-reload + Vite dev server (http://localhost:5173)

The API applies database migrations on start-up and serves the built frontend (frontend/dist). Build it
once with `python scripts/setup.py` (or `npm run build` inside frontend/).
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
IS_WIN = sys.platform == "win32"
VENV_PY = BACKEND / ".venv" / ("Scripts/python.exe" if IS_WIN else "bin/python")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8472)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--dev", action="store_true", help="auto-reload API and start the Vite dev server")
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()

    py = str(VENV_PY) if VENV_PY.exists() else sys.executable
    if not VENV_PY.exists():
        print("No backend/.venv found - using the current Python. Run `python scripts/setup.py` first if imports fail.")
    env = {**os.environ, "DEPENDENSEE_API_PORT": str(args.port)}
    procs: list[subprocess.Popen] = []

    if not args.dev and not (ROOT / "frontend" / "dist" / "index.html").exists():
        print("Frontend is not built; the API will start without a UI. Run `python scripts/setup.py` to build it.")

    api_cmd = [py, "-m", "uvicorn", "app.main:app", "--host", args.host, "--port", str(args.port)]
    if args.dev:
        api_cmd.append("--reload")
    procs.append(subprocess.Popen(api_cmd, cwd=BACKEND, env=env))
    url = f"http://{args.host}:{args.port}"
    if args.dev:
        if not shutil.which("npm"):
            sys.exit("npm not found (needed for --dev).")
        procs.append(subprocess.Popen(["npm", "run", "dev"], cwd=FRONTEND, env=env, shell=IS_WIN))
        url = "http://localhost:5173"
    print(f"\nDependenSee: {url}   (API docs: http://{args.host}:{args.port}/docs)\nPress Ctrl+C to stop.\n")
    if not args.no_browser:
        threading.Timer(2.5, lambda: webbrowser.open(url)).start()
    try:
        while all(p.poll() is None for p in procs):
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        for p in procs:
            if p.poll() is None:
                p.terminate()
        for p in procs:
            try:
                p.wait(timeout=8)
            except subprocess.TimeoutExpired:
                p.kill()


if __name__ == "__main__":
    main()
