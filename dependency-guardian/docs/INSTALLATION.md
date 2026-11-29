# Installation guide

## Requirements

* Python **3.11+** (developed on 3.13; `tomllib` is used for TOML parsing)
* Node.js **20+** with npm (developed on Node 24 / npm 11)
* No paid API, no cloud service. Internet is only needed for the optional OSV.dev vulnerability scan and for `npm install` /
  `pip install` during setup.

## One-command setup

```bash
python scripts/setup.py             # creates backend/.venv, installs backend + frontend deps, builds the UI
python scripts/setup.py --dev       # also installs pytest
python scripts/setup.py --e2e       # also downloads Playwright's Chromium (needed for end-to-end tests)
python scripts/run.py               # http://127.0.0.1:8472
```

`run.py` options: `--port N`, `--host H`, `--dev` (API auto-reload + Vite on http://localhost:5173), `--no-browser`.
The default port is **8472** because 8000 and 8765 are commonly occupied; if you change it for `--dev`, the Vite proxy follows
the `DEPENDENSEE_API_PORT` environment variable that `run.py` sets.

## Manual setup

```bash
cd backend
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt     # Windows;  macOS/Linux: .venv/bin/python
.venv/Scripts/python -m uvicorn app.main:app --port 8472

cd ../frontend
npm install
npm run build        # the API serves frontend/dist; or: npm run dev  (needs the API on :8472)
```

## Configuration (environment variables, prefix `DEPENDENSEE_`)

| Variable | Default | Purpose |
|---|---|---|
| `DEPENDENSEE_DATABASE_URL` | `sqlite:///backend/data/dependensee.db` | any SQLAlchemy URL (PostgreSQL: `postgresql+psycopg://…`, install the driver yourself) |
| `DEPENDENSEE_OFFLINE_MODE` | `false` | global offline default: vulnerability scans never contact OSV.dev |
| `DEPENDENSEE_CORS_ORIGINS` | local UI origins | JSON list of allowed origins |
| `DEPENDENSEE_OSV_TIMEOUT_SECONDS` | `12` | per-request timeout to OSV.dev |
| `DEPENDENSEE_OSV_CACHE_TTL_HOURS` | `24` | how long a complete scan is reused |
| `DEPENDENSEE_RATE_LIMIT_PER_MINUTE` / `DEPENDENSEE_UPLOAD_RATE_LIMIT_PER_MINUTE` | `600` / `30` | per-client limits |
| `DEPENDENSEE_REQUEST_TIMEOUT_SECONDS` | `120` | request time limit |
| `DEPENDENSEE_SAMPLES_DIR`, `DEPENDENSEE_FRONTEND_DIST` | repo paths | override locations |

## Database migrations

`alembic upgrade head` runs automatically at start-up for file databases. To run it by hand:
`cd backend && .venv/Scripts/python -m alembic upgrade head` (and `downgrade base`). New models: edit
`app/database/models.py`, then `alembic revision --autogenerate -m "describe change"`.

## Regenerating the sample projects

`python scripts/generate_samples.py` rewrites `sample-projects/` deterministically (byte-identical output).

## Troubleshooting

* **"Backend unavailable" in the UI** – the API is not running or is on another port.
* **Port already in use** – `python scripts/run.py --port 9000`.
* **Windows + OneDrive** – `node_modules` and `.venv` contain many small files; excluding them from sync (or keeping the
  project outside OneDrive) makes `npm install` and git operations much faster.
* **No UI at `/`** – run `python scripts/setup.py` (or `npm run build` in `frontend/`) so `frontend/dist` exists.
