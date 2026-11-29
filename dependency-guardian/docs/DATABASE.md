# Database

SQLAlchemy 2 models in `backend/app/database/models.py`; migrations in `backend/alembic/` (`0001_initial_schema`).
Default: SQLite file `backend/data/dependensee.db`. Set `DEPENDENSEE_DATABASE_URL` for another SQLAlchemy URL
(for example `postgresql+psycopg://user:pass@host/db`). Only portable types are used (`JSON`, `String`, `Integer`,
`Float`, `Boolean`, `DateTime(timezone=True)`, `LargeBinary`, `Text`).

* On start-up the API runs `alembic upgrade head` for file databases (in-memory databases used by tests are created
  directly from the models).
* SQLite foreign-key enforcement is switched on per connection (`PRAGMA foreign_keys=ON`).
* Project import is one transaction; any failure rolls everything back (covered by a test).

```
projects 1 ──< packages 1 ──< dependency_edges >── 1 packages      (source_id, target_id)
   │  1 ──< simulation_scenarios 1 ──< simulation_results
   │  1 ──< vulnerability_findings >── 1 packages
   │  1 ──< recovery_recommendations
   │  1 ──< analysis_history
   └─ 1 ──< generated_reports
```

| Table | Key columns | Notes |
|---|---|---|
| `projects` | name, source_type (`upload`/`sample`), root_key, ecosystems, synthetic, scannable, warnings, sources, package_count, edge_count | `scannable` is false for synthetic data |
| `packages` | project_id, key (unique per project), name, version, version_constraint, ecosystem, resolution, kind | indexes: `project_id`, `(project_id, name)` |
| `dependency_edges` | project_id, source_id → packages, target_id → packages, dep_type, version_constraint, relation | `A -> B` = source depends on target; unique per pair |
| `simulation_scenarios` | project_id, name, failed_keys (JSON), modifications (JSON), is_preset | modifications are hypothetical edits, never applied |
| `simulation_results` | project_id, scenario_id, result (JSON), created_at | full result snapshot (comparison uses fresh runs on the same graph) |
| `vulnerability_findings` | project_id, package_id, vuln_id, aliases, summary, details, severity, cvss_score, fixed_versions, references, scanned_at, source | replaced atomically per successful scan |
| `recovery_recommendations` | project_id, failed_key, payload (JSON) | latest recommendation per failed package |
| `analysis_history` | project_id, kind, summary, details (JSON) | import, simulation, vulnerability_scan, report; also holds scan status and skipped-package reasons |
| `generated_reports` | project_id, format, filename, content (blob), size | the file bytes live in the database; no server path is ever exposed |

All child tables use `ON DELETE CASCADE`, so deleting a project removes everything it owns.

Typical queries are served by the indexes above (all lookups are by project, or by project and package name). Graphs are
loaded with two queries (packages, edges) and then cached in memory.
