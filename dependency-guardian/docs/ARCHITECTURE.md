# Architecture

## Layers and separation of concerns

```
 browser (React)                      FastAPI                                   storage / outside world
 ───────────────                      ───────                                   ───────────────────────
 pages ─ hooks (TanStack Query) ─▶  api/routes.py  (validation only)
 Zustand (selection, failed set,        │
   settings; persisted per project)     ▼
                                      services/   project_graph (LRU graph cache), simulation, comparison,
                                        │         vulnerabilities, reports, benchmarks, samples
                                        ▼
                         ┌──────────────┼───────────────┬────────────────┐
                         ▼              ▼               ▼                ▼
                     parsers/       analyzers/      simulators/       database/  ──▶ SQLite / PostgreSQL
                     (ingestion &   (statistics,    (propagation)     (SQLAlchemy, Alembic)
                      normalisation) criticality,        │
                                     cycles,             ▼
                                     recovery)     algorithms/  ◀── no third-party graph library
                                                   (custom DSA engine)                    OSV.dev (HTTPS, coordinates only)
```

The spec's eight separations map to modules:

1. **Project ingestion** – `parsers/ingest.py` (manifest detection, safe in-memory ZIP reading).
2. **Dependency normalisation** – `parsers/model.py` (`ParsedProject`, one model for every ecosystem).
3. **Graph construction** – `services/project_graph.py` (`build_project_graph`) over `algorithms/graph.py`.
4. **Custom DSA engine** – `algorithms/` (nothing in it imports NetworkX or any graph library).
5. **Analysis services** – `analyzers/` (statistics, criticality, cycle report, recovery, reachability).
6. **Simulation services** – `simulators/propagation.py`, `services/simulation.py`.
7. **API layer** – `api/routes.py`, `schemas/api.py`, `core/errors.py`.
8. **Frontend presentation** – `frontend/src`.

Routes only validate input and delegate; no business logic lives in them.

## Data flow of an import

`POST /api/projects/upload` → bounded read of each file (never trusts `Content-Length`) → `ingest_upload`
(ZIP validated in memory; only recognised manifest files are decoded) → per-ecosystem parsers produce a
`ParsedProject` → `save_parsed_project` writes projects/packages/edges/history in **one transaction**
(rollback on any failure) → the graph is built lazily on first analysis and kept in an LRU cache (16 projects).
Parsed data is never executed; packages are never installed.

## The graph model

* Nodes are `application` (the project root), `module` (one per manifest folder when a ZIP holds several) and `package`.
  Only `package` nodes are counted in "total packages".
* Edges carry `dep_type` (runtime, build, peer, optional, dev), `relation` (declared / resolved / inferred) and the
  version constraint. Parallel edges are merged keeping the strongest type.
* `Graph` keeps **forward** (`out_edges`, dependencies) and **reverse** (`in_edges`, dependents) adjacency lists, with a
  custom `HashTable` for node lookup and edge-existence checks.
* Dependency depth = minimum hop distance from the application, computed with Dijkstra (application→module edges are
  free, so direct dependencies always have depth 1).

## Caching and performance

* One `ProjectGraph` per project (LRU). Analyses (statistics, cycles, criticality per weight set) are memoised inside it.
  Projects are immutable after import, so no invalidation is needed except on delete.
* Transitive reachability for every node is computed once via SCC condensation + big-integer bitsets rather than
  one BFS per node (`analyzers/reachability.py`; verified equal to BFS by tests).
* Measured on a 1,000-package / ~3,000-edge graph (`test_performance.py`): first graph+analysis call ≈ 0.35 s,
  statistics ≈ 0.07 s, simulation ≈ 0.1 s, cached analyses ≈ 10 ms.
* Frontend: Cytoscape with haystack edges and no arrowheads above ~900 elements, label culling by zoom, lazy route
  chunks, and layout-specific tuning (the force layout is seeded and shortened on large graphs).

## Security

* ZIP: size limits, entry-count limit, compression-ratio and total-size (zip-bomb) checks, rejects absolute /
  drive-letter / `..` paths, symlinks, encrypted entries and executable/binary files; ignored directories
  (`node_modules`, `.git`, …) are skipped; only manifests are ever read; nothing is written to disk.
* XML is parsed with `defusedxml` (DTD/entity expansion rejected). Manifests are parsed as text only.
* CORS restricted to the local UI origins; per-client rate limit (stricter for uploads); request timeout; security headers.
* Errors use a stable envelope `{"error": {"code", "message", "details"}}`; internal errors never expose stack traces or
  filesystem paths (the log records only the exception type and route).
* Outbound traffic: only package name, ecosystem and version go to OSV.dev; synthetic projects are never sent; offline
  mode sends nothing.

## Frontend structure

`pages/` (one per required page), `features/graph/` (Cytoscape wrapper, filters/toolbar, inspector, pure model helpers),
`components/` (shell, primitives, charts, package picker), `hooks/queries.ts` (all server state via TanStack Query),
`stores/appStore.ts` (Zustand, persisted: current project, per-project selection and failed set, settings),
`services/api.ts` (typed client with a single error type), `types/api.ts`.

Design system: light application shell (`#F8F9FA` / `#FFFFFF`, accent `#315EAB`) with a dedicated dark graph workspace
(`#15181D` / `#1D2229`) for the Explorer and Simulator. Colour is used only for meaning (red failed, amber direct impact,
blue selection, green healthy). Inter and IBM Plex Mono are bundled locally (works offline).
