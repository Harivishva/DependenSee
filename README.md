# DependenSee

**See what breaks before it breaks.**

DependenSee turns a project's dependency files into a graph, then lets you fail any package and watch the effect spread to everything that relies on it.

**[Open the live demo](https://dependensee.onrender.com/)** (free hosting, so the first load can take up to a minute)

![The failure simulator: bytes fails, and the failure reaches body-parser, express and the application](docs/images/simulator.webp)

It began as a Data Structures and Algorithms course project, so the engine is written from scratch: every stack, heap, hash table and graph algorithm it uses is in [`backend/app/algorithms`](dependency-guardian/backend/app/algorithms), with no graph library underneath.

## What it does

- **Simulates failures.** Fail one package or several, replay the spread hop by hop, see the path that caused each effect, and compare saved scenarios.
- **Explores the graph.** Four layouts, filters by ecosystem and dependency type, and details for every package.
- **Finds weak points.** Dependency cycles, critical packages and single points of failure, with a scoring method you can read and change.
- **Checks for known vulnerabilities.** Looks up exact versions on [OSV.dev](https://osv.dev), and keeps working from stored results when offline.
- **Suggests alternatives.** A small curated list with evidence. If a package isn't in it, the app says so.
- **Exports reports** as PDF or JSON.
- **Shows its work.** The Algorithm Laboratory runs the data structures and algorithms on their own.

It reads `package.json`, `package-lock.json`, `requirements.txt`, `pyproject.toml`, `poetry.lock`, `pom.xml` and Gradle build files, one at a time or in a ZIP. Uploaded code is never run or installed.

## Run it yourself

You need Python 3.11 or newer and Node.js 20 or newer.

```bash
git clone https://github.com/Harivishva/DependenSee.git
cd DependenSee/dependency-guardian
python scripts/setup.py
python scripts/run.py
```

Then open http://127.0.0.1:8472 and load a sample project. The [installation guide](dependency-guardian/docs/INSTALLATION.md) covers manual setup, configuration and troubleshooting.

## How it works

```mermaid
flowchart LR
  F["Dependency files"] --> P["Parsers"]
  P --> G["Directed graph<br>A → B means A needs B"]
  G --> D[("SQLite")]
  G --> S["Failure simulator<br>reverse breadth-first search"]
  G --> N["Analyzers<br>cycles, criticality, recovery"]
  O["OSV.dev"] --> N
  S --> R["REST API, FastAPI"]
  N --> R
  R --> U["React interface<br>Cytoscape.js canvas"]
```

A failure travels backwards along the arrows, from a package to whatever needs it, in O(V + E) time. Each affected package is then sorted by how sure the effect is: runtime and build dependencies count as affected, while development, peer and optional ones are marked as only possibly affected.

| Area | Written from scratch |
|---|---|
| **Structures** | Stack, queue, linked list, hash table, heap, binary search tree, graph |
| **Traversal and paths** | BFS, DFS, topological sort, Dijkstra |
| **Structure of the graph** | Cycle detection, Tarjan and Kosaraju components, articulation points, Kruskal and Prim spanning trees |
| **Sorting and searching** | Insertion, merge, quick and heap sort; linear and binary search |

## Stack

| Layer | Tools |
|---|---|
| **Frontend** | React 19, TypeScript, Vite, Tailwind CSS 4, Cytoscape.js (drawing and layout only), Zustand, TanStack Query, Recharts |
| **Backend** | Python, FastAPI, Pydantic, SQLAlchemy, Alembic, ReportLab |
| **Data** | SQLite, with a schema that also suits PostgreSQL |
| **Tests** | Pytest, Vitest, React Testing Library, Playwright |

## Project layout

```text
dependency-guardian/
├── backend/app/
│   ├── algorithms/   the hand-written structures and algorithms
│   ├── parsers/      one parser per dependency file format
│   ├── simulators/   how a failure spreads
│   ├── analyzers/    cycles, criticality, recovery, statistics
│   ├── services/     vulnerability lookup, reports, samples
│   └── api/          REST routes
├── frontend/src/     pages, graph canvas, components
├── sample-projects/  three projects to try
├── docs/
└── scripts/          setup, run and test
```

## Tests

```bash
python scripts/setup.py --dev
python scripts/test_all.py --skip-e2e
```

This runs the backend and frontend suites. No test needs a network connection. Browser tests need `python scripts/setup.py --e2e` first.

## Limits

- The result is structural. "Affected" means a package depends on one that failed, not that your app will certainly crash.
- Without a lockfile, only the dependencies you declared are known. The app doesn't guess the rest.
- Criticality is a relative score, not a probability.

The [full list of limits](dependency-guardian/docs/LIMITATIONS.md) explains each one.

## Documentation

[Architecture](dependency-guardian/docs/ARCHITECTURE.md) · [API](dependency-guardian/docs/API.md) · [Database](dependency-guardian/docs/DATABASE.md) · [Metrics](dependency-guardian/docs/METRICS.md) · [Algorithm complexity](dependency-guardian/docs/ALGORITHM_COMPLEXITY.md) · [Testing](dependency-guardian/docs/TESTING.md) · [Demo guide](dependency-guardian/docs/DEMO_GUIDE.md)
