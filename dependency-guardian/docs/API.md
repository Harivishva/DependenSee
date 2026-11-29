# API reference

Base URL `http://127.0.0.1:8472`. Interactive OpenAPI docs: `/docs` (Swagger UI) and `/openapi.json`.
All bodies are JSON unless noted. Errors always use:

```json
{ "error": { "code": "invalid_input", "message": "package.json: invalid JSON at line 1, column 2: ...", "details": null } }
```

| HTTP | `code` | Meaning |
|---|---|---|
| 404 | `not_found` | unknown project / scenario / package / report / sample |
| 422 | `invalid_input`, `validation_error` | bad manifest, unsafe archive, invalid request (field-level `details`) |
| 429 | `rate_limited` | too many requests (`Retry-After`) |
| 504 | `timeout` | request exceeded the server time limit |
| 500 | `internal_error` | unexpected failure (no trace is exposed) |

`A -> B` always means "A depends on B". Package ids are strings such as `npm:lodash@4.17.20`; endpoints that accept a
package reference also accept a bare name (`lodash`) or `name@version`.

## Projects and graph

| Method & path | Purpose |
|---|---|
| `GET /api/health` | liveness, version |
| `GET /api/samples` · `POST /api/samples/{key}/load` | bundled samples; load = create a project and its preset scenarios |
| `POST /api/projects/upload` | multipart: `files` (1–40 manifests and/or `.zip`), optional `name` → `201` project |
| `GET /api/projects` · `GET /api/projects/{id}` · `DELETE /api/projects/{id}` | list / read / delete (cascades) |
| `GET /api/projects/{id}/graph` | nodes (depth, criticality, cycle/vulnerability flags) and edges |
| `GET /api/projects/{id}/statistics` | packages, direct/transitive, depth distribution, density, components, … |
| `GET /api/projects/{id}/search?q=&limit=` | package search (binary-search prefix matches, then substring) |
| `GET /api/projects/{id}/package?ref=` | inspector data: direct/transitive dependents & dependencies, criticality, paths, stored vulnerabilities |
| `GET /api/projects/{id}/paths?target=&source=` | shortest-hop and cheapest (Dijkstra) dependency paths |
| `GET /api/projects/{id}/overview` | dashboard bundle (statistics, top critical, stored vulnerability summary, simulation history, activity) |
| `GET /api/projects/{id}/history` | analysis events, newest first |

## Analyses

| Method & path | Purpose |
|---|---|
| `GET /api/projects/{id}/cycles` | cycle paths, SCCs, cycle lengths, review-edge suggestions (never modifies anything) |
| `GET /api/projects/{id}/criticality?w_direct&w_transitive&w_modules&w_structural&threshold` | ranking with formula and flags; weights are normalised |
| `GET /api/projects/{id}/recovery?failed=<ref>&failed=<ref>&limit=` | recovery candidates; no `failed` = every covered package, most critical first |
| `GET /api/projects/{id}/vulnerabilities` | **stored** results only (never triggers a network call) |
| `POST /api/projects/{id}/vulnerabilities/scan` `{offline, force}` | scan via OSV.dev (or report offline/cached/failed state honestly) |

## Simulation

`POST /api/projects/{id}/simulate`

```json
{ "failed": ["lodash", "npm:express@4.17.1"], "name": "optional", "save": false, "scenario_id": null,
  "modifications": { "remove_edges": [["dependent", "dependency"]], "mitigated": ["pkg"] } }
```

Returns `nodes` (category, depth, order, causal `path`), `sequence`, `timeline`, `causal_edges`, `metrics`
(see [METRICS.md](METRICS.md)), `labels`, `hypothetical`, `metric_definitions`, a disclaimer `note`, and
`scenario_id`/`result_id` when `save` is true. `modifications` are applied to an in-memory copy only.

| Method & path | Purpose |
|---|---|
| `GET/POST /api/projects/{id}/scenarios` | list (presets first) / create `{name, failed, modifications}` |
| `PATCH /api/projects/{id}/scenarios/{sid}` · `DELETE …` · `POST …/duplicate` | edit / delete / duplicate |
| `POST /api/projects/{id}/compare-scenarios` `{scenarios:[{scenario_id}|{name,failed,modifications}]}` | 2–6 scenarios on the same snapshot; affected-set diffs, criticality, impacted modules, recovery complexity |

## Reports

| Method & path | Purpose |
|---|---|
| `GET /api/projects/{id}/reports` | generated reports (metadata) |
| `POST /api/projects/{id}/reports` `{format: "json"|"pdf"}` | build and store a report from current results |
| `GET /api/projects/{id}/reports/{rid}/download` | file download |
| `GET /api/projects/{id}/reports/preview` | the report data as JSON without storing |

## Algorithm laboratory

| Method & path | Purpose |
|---|---|
| `GET /api/algorithms/benchmarks` | suites, algorithms, theoretical complexity, limits |
| `POST /api/algorithms/benchmarks/run` | `{suite, algorithms?, sizes[], repeats, density, seed, pattern, back_edge_fraction, measure_memory}` → per-size min/median/mean/max/σ time, peak memory, operation counts, measured vs predicted growth |

Benchmark inputs are generated from a fixed LCG seeded by `seed`, so every run on every machine uses identical data.
