# Testing guide

```bash
python scripts/test_all.py            # pytest + vitest + Playwright
python scripts/test_all.py --skip-e2e
```

Individually:

```bash
cd backend  && .venv/Scripts/python -m pytest              # backend (add -s to see the 1,000-node timings)
cd frontend && npm test                                    # Vitest + React Testing Library
cd frontend && npm run e2e                                 # builds the UI, starts an isolated API, runs Playwright
```

## Backend (pytest, `backend/app/tests`)

| File | Covers |
|---|---|
| `test_structures.py`, `test_graph_algorithms.py` | every custom structure and algorithm (see [DSA_IMPLEMENTATION.md](DSA_IMPLEMENTATION.md)), incl. randomised cross-checks |
| `test_parsers.py` | package.json, package-lock v1/v3 (Node resolution, nested copies, dev/optional/peer), requirements, pyproject (PEP 621, Poetry groups), poetry.lock, pom.xml (properties, dependencyManagement, scopes, entity rejection), Gradle, native format, exact-pin handling, multi-manifest ZIP |
| `test_upload_security.py` | ZIP traversal / absolute / drive-letter / symlink / executables / zip-bomb / oversize / not-a-zip, API-level errors without path leaks, CORS and security headers, sample-key traversal |
| `test_simulation.py` | reverse-edge propagation, metric definitions, no double counting, dependency-type classes (order independent), cycles, linear-time bounds, brute-force oracle on random graphs, API results vs an independent oracle on the samples, scenarios CRUD, comparison (including hypothetical graphs not mutating the original), criticality vs BFS oracle and configurable weights, cycle API, statistics |
| `test_services.py` | OSV client with a mocked transport (success, cache, timeout, network, 429, 500, partial, stale fallback, offline, synthetic skip, unresolved skip, only coordinates sent), CVSS calculator, recovery (evidence, versions, no-candidate honesty, no name matching), reports (JSON content, valid PDF), overview, search, inspector, benchmarks (determinism, validation, caps) |
| `test_database.py` | tables/indexes/foreign keys, cascade delete, FK enforcement, atomic import, Alembic upgrade/downgrade on a fresh database |
| `test_performance.py` | 1,000-package import + analysis + simulation within interactive time, cache reuse, rate limiter |
| `test_spa_serving.py` | SPA fallback, static-file traversal protection, JSON 404 for API paths |

The OSV tests use `httpx.MockTransport`; no test needs network access. A live scan was also run manually against OSV.dev
(see the final report).

## Frontend unit tests (Vitest + React Testing Library)

`src/features/graph/model.test.ts` (filters, layouts, closures), `src/services/api.test.ts` (error envelope, backend
unreachable, query encoding, multipart, 204) and `src/pages/pages.test.tsx` (import, project selection, delete
confirmation, overview from backend values, explorer selection/filters, simulator fail/restore/preset/save/error, comparison,
vulnerabilities incl. offline and "never claims safety", reports download link, cycles, recovery, empty/error/loading states).
The Cytoscape canvas needs a real browser, so unit tests replace it with a stand-in exposing the same props; the real
canvas is exercised by the Playwright tests.

## End-to-end (Playwright, Chromium)

`frontend/e2e/workflows.spec.ts` runs against a fresh SQLite database and the built UI (the API runs in offline vulnerability
mode so tests never depend on the network):

* **Workflow A** – load Sample A, check the overview, explore the graph, pick `lodash` via global search, inspector shows
  4 transitive dependents, simulate failure, verify the affected count against an independent reverse-reachability oracle,
  save a scenario, run a preset second scenario, compare, export a JSON report and validate the downloaded file.
* **Workflow B** – load Sample C, read the exact cycle paths, criticality ranking (core-hub first) with reweighting,
  recovery says "no curated alternatives".
* **Workflow C** – upload a real `package.json` + `package-lock.json`, verify counts (5 packages, 3 direct, 2 transitive),
  cycles/criticality/scan, simulate `leaf` failing (4 affected, 80 %), restore; invalid upload rejected with a clear message.
* Algorithm Laboratory run and the offline-mode setting.

Traces are kept on failure (`npx playwright show-trace test-results/…/trace.zip`).
