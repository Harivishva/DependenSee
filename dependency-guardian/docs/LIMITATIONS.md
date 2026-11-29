# Limitations and assumptions

Stated plainly so results are read correctly.

## Analysis semantics

* **Structural, not behavioural.** "Affected" means "depends on a failed package". The simulator cannot know whether
  code actually calls the failed package or has a fallback. `confirmed_runtime_failures` is always 0.
* **Dependency types are modelled conservatively.** Hard = runtime/build. Dev, peer and optional edges only produce
  *potentially affected* / *requires runtime verification*. Real behaviour (e.g. a peer dependency that is mandatory in
  practice) may differ.
* **Criticality is a relative heuristic**: weighted, max-scaled structural metrics. It is not a probability of failure and
  has not been statistically validated. "Critical" and "single point of failure" labels depend on a configurable threshold
  and, for the latter, on an articulation-point test of the **undirected** projection (direction and type ignored).
* **Cycle enumeration is capped** (200 cycles, length ≤ 12). SCCs are always exact; the cap is reported when hit.
* **Entry modules** are the packages the application/modules declare directly as runtime/build/peer dependencies — a proxy for
  "application components", since manifests do not describe an application's internal modules.

## Ingestion

* A manifest without a lockfile yields **declared** dependencies only (`package.json`, `requirements.txt`, `pyproject.toml`,
  `pom.xml`, Gradle). Transitive dependencies are never guessed. Exact pins (`1.2.3`, `==1.2.3`) are treated as resolved
  versions; ranges are not.
* **Maven/Gradle** are declared-only: no `mvn`/`gradle` is ever run, so version catalogs, variables (`$ver`), parent/BOM
  imports and transitive dependencies are not resolved (Gradle parsing is a static text scan of standard configurations).
* `requirements.txt` includes (`-r`), editable installs, URL/VCS/path requirements are skipped with a warning.
* `poetry.lock` without `pyproject.toml` has no dev/runtime distinction; root edges are marked **inferred**.
* npm lockfile v1 root edges are inferred from top-level entries. Optional/peer dependencies absent from the lockfile are
  skipped (counted in a warning).
* ZIP uploads are rejected if they contain executables/binaries (`.exe .dll .so .jar .class …`) outside ignored folders — a
  deliberately strict rule for "suspicious archives" that also rejects some legitimate projects.
* Uploads are limited (5 MB per manifest, 25 MB total, 20 MB per archive, 25 manifest folders analysed).

## Vulnerabilities

* Data comes from OSV.dev at the shown scan time. Requires internet; offline mode shows only previously stored results.
* Only packages with a **resolved version** in the OSV-supported ecosystems (npm, PyPI, Maven) are scanned; others are listed as
  skipped. No finding never means "safe".
* Severity: advisory database severity, else locally computed **CVSS v3.x** base score. CVSS v4-only advisories show
  `UNKNOWN` severity unless the advisory carries a database severity.
* Version/fix hints take the earliest *fixed* event listed for the package; they are advice, not verified upgrade paths.

## Recovery

* The alternatives dataset (`backend/app/data/alternatives.json`) is small (38 curated package mappings across npm, PyPI
  and Maven) and written for this project; its evidence statements should be re-checked before relying on them. Packages not in
  the dataset get no recommendation by design. Version checks use numeric version comparison (pre-release tags ignored).
* Migration "complexity" is a documented point system, not an effort estimate.

## Product and engineering

* Single-user local tool: no authentication, in-memory per-process rate limiting, SQLite by default. The schema uses portable
  types and the app is configurable for PostgreSQL, but it has **not been run against a live PostgreSQL server** in this project.
* The BST is intentionally unbalanced (documented O(n) worst case).
* Python big-integer bitsets make all-nodes reachability fast for thousands of nodes but use O(V²/w) memory; very large graphs
  (tens of thousands of packages) would need a different strategy.
* Graph rendering: tested interactively up to 1,000 nodes. The force-directed layout is approximated (seeded and shortened)
  above 150 nodes because Cytoscape's `cose` costs about 150 ms per iteration at 1,000 nodes; the layout is then less
  polished than for small graphs.
* The PDF report is a compact ReportLab document without charts.
* Unit tests replace the Cytoscape canvas with a stand-in; the canvas itself is covered by the Playwright tests and manual
  inspection. End-to-end tests run on Chromium only.
* The UI targets desktop widths (the simulator needs ≈ 1,080 px; narrower windows scroll horizontally).
* Animation is deliberately minimal: Framer Motion drives the inspector entrance and the timeline emphasis, Cytoscape
  transitions colour changes during the hop-by-hop propagation replay; `prefers-reduced-motion` disables the replay and the
  entrance animation.
