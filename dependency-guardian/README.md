# DependenSee

**Understand your dependencies. Predict failures. Protect your software.**

DependenSee is a software dependency intelligence, failure-simulation and recovery-analysis platform, built as an
advanced Data Structures & Algorithms course project. It imports real manifests, builds a directed dependency graph
with a **from-scratch DSA engine**, and lets you deliberately fail packages to see the cascading impact.

* **What-If Failure Simulator** (the centrepiece): fail one or many packages, watch propagation hop by hop on a dark graph
  canvas, inspect causal paths, compare scenarios, save and duplicate them.
* **Dependency Explorer**: hierarchical / force / circular / depth layouts, type and ecosystem filters, node inspector.
* **Cycle detection** (DFS back-edge paths, Tarjan SCC, bounded cycle enumeration), **criticality analysis** (transparent,
  configurable scoring), **recovery analysis** (curated, evidence-backed alternatives), **vulnerability intelligence**
  (OSV.dev, offline-aware), **scenario comparison**, **reports** (PDF / JSON) and an **Algorithm Laboratory**.

Every number on screen is computed by the backend from the stored graph. Nothing is fabricated, nothing is executed from
uploaded projects, and nothing is installed or modified.

## Quick start

Requirements: Python 3.11+ (tested on 3.13) and Node.js 20+ (tested on 24).

```bash
python scripts/setup.py          # venv, backend deps, frontend deps, production build
python scripts/run.py            # http://127.0.0.1:8472  (API docs at /docs)
```

Then open **Projects → Load** on a sample for an instant demo (see [docs/DEMO_GUIDE.md](docs/DEMO_GUIDE.md)).

Port 8472 is the default (8000 is often taken); change it with `python scripts/run.py --port 9000`.
Development mode with hot reload: `python scripts/run.py --dev` (UI on http://localhost:5173).

Run all tests: `python scripts/test_all.py` (pytest + vitest + Playwright; `--skip-e2e` to skip the browser run).
Details in [docs/INSTALLATION.md](docs/INSTALLATION.md) and [docs/TESTING.md](docs/TESTING.md).

## Technology

| Layer | Stack |
|---|---|
| Frontend | React 19, TypeScript, Vite, Tailwind CSS 4, Cytoscape.js (rendering/layout only), Zustand, TanStack Query, Recharts, Framer Motion (used sparingly), Lucide |
| Backend | Python, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, httpx, defusedxml, ReportLab |
| Database | SQLite locally; schema uses only portable types (PostgreSQL-compatible, see [limitations](docs/LIMITATIONS.md)) |
| Intelligence | OSV.dev (vulnerabilities); a curated local dataset (recovery) |
| Tests | Pytest, Vitest + React Testing Library, Playwright |

## Repository layout

```
backend/app/
  algorithms/   custom DSA engine (stack, queue, linked list, hash table, heap, BST, sorting, searching,
                graph, BFS/DFS, cycles/SCC, topological sort, Dijkstra, MST, articulation points)
  parsers/      package.json / package-lock.json, requirements.txt / pyproject.toml / poetry.lock,
                pom.xml / Gradle, native graph format, safe ZIP ingestion
  simulators/   reverse-edge failure propagation
  analyzers/    statistics, criticality, cycles, recovery, reachability, versions
  services/     project graph cache, simulation & comparison, vulnerabilities (OSV), reports, benchmarks, samples
  database/     SQLAlchemy models and session;   alembic/   migrations
  api/          REST routes (thin);   schemas/  Pydantic models;   core/  config & errors
frontend/src/   pages, features/graph, components, hooks, services, stores, types, utils
sample-projects/  three deterministic samples (+ scripts/generate_samples.py)
docs/           architecture, API, database, DSA reference, syllabus mapping, metrics, guides, limitations
scripts/        setup.py, run.py, test_all.py, generate_samples.py
```

## Configuration

DependenSee is configured via environment variables with the `DEPENDENSEE_` prefix. Copy `backend/.env.example` to
`backend/.env` and adjust as needed. No external services or API keys are required for core functionality.

| Variable | Default | Purpose |
|---|---|---|
| `DEPENDENSEE_DATABASE_URL` | `sqlite:///backend/data/dependensee.db` | SQLAlchemy URL — use PostgreSQL in production |
| `DEPENDENSEE_OFFLINE_MODE` | `false` | Disable OSV.dev vulnerability scans |
| `DEPENDENSEE_CORS_ORIGINS` | local origins | JSON list of allowed origins for production deployment |
| `DEPENDENSEE_RATE_LIMIT_PER_MINUTE` | `600` | Per-client request rate limit |
| `DEPENDENSEE_UPLOAD_RATE_LIMIT_PER_MINUTE` | `30` | Per-client upload rate limit |

See [docs/INSTALLATION.md](docs/INSTALLATION.md) for the full variable reference.

## Documentation

[Architecture](docs/ARCHITECTURE.md) · [API](docs/API.md) · [Database](docs/DATABASE.md) ·
[DSA implementation](docs/DSA_IMPLEMENTATION.md) · [Algorithm complexity reference](docs/ALGORITHM_COMPLEXITY.md) ·
[DSA syllabus mapping](docs/DSA_SYLLABUS_MAPPING.md) · [Metric definitions](docs/METRICS.md) ·
[Installation](docs/INSTALLATION.md) · [Testing](docs/TESTING.md) · [Demo guide](docs/DEMO_GUIDE.md) ·
[Limitations](docs/LIMITATIONS.md)

## Deployment

DependenSee runs as a single FastAPI process that serves the pre-built React frontend from `frontend/dist/`.
For production, set `DEPENDENSEE_DATABASE_URL` to a PostgreSQL connection string and `DEPENDENSEE_CORS_ORIGINS`
to your domain. See `render.yaml` for a one-click Render.com deployment configuration.

```bash
# Production-like local run (after setup.py)
DEPENDENSEE_CORS_ORIGINS='["https://yourdomain.com"]' python scripts/run.py
```

## Conventions you should know

* **An edge `A -> B` means "A depends on B"** everywhere (database, API, graph, UI).
* Failure of `B` propagates along **reverse** edges to `A`. "Affected" means *depends on a failed package*, never a
  confirmed runtime failure.
* Manifests without a lockfile give **declared** (shallow) dependencies only; the app labels resolution as
  `resolved`, `declared`, `inferred` or `unresolved` and never presents declarations as a resolved tree.
* A failed, skipped or offline vulnerability scan is **never** treated as "safe".
