# Demo guide

Start: `python scripts/run.py` → http://127.0.0.1:8472. Samples load with one click from **Projects** (each also creates
its preset scenarios). Sample B and C are **synthetic** (fabricated package names, never sent to OSV.dev); Sample A uses real
npm names/versions in a simplified tree.

## 5-minute walkthrough (Sample A — small web application)

1. **Projects → Sample A → Load.** Overview shows 23 packages, 9 direct, 14 transitive, depth 3, graph density, the top
   critical packages and charts — all computed by the backend.
2. **Dependency Explorer.** Try the layouts, untick *Development* to hide dev edges, set *Highlight → Critical packages*.
   Click `debug`: the inspector shows its dependents (express, body-parser, morgan, nodemon), criticality 92 (rank 1),
   the shortest path from the application and the buttons *Path from root / All dependents / All dependencies*.
3. **Simulate failure** (button in the inspector). The graph turns red at `debug`, amber at its direct dependents, with a
   restrained double ring for indirect impact and red causal edges; the right panel lists impact metrics, the hop-by-hop
   timeline and the causal path of any node you click. Use ◀ ▶ ⏵ to replay the propagation.
4. **Add a second failure** (search `lodash` in the left panel) – both are failed together; **Restore** a package with ✕.
5. **Save scenario**, then choose **A3 – express and axios fail together** from the Scenario selector.
6. **Scenario Comparison** → tick two scenarios → *Compare*: metrics side by side, affected-set differences, impacted modules,
   recovery complexity. *Export JSON* downloads the comparison.
7. **Vulnerabilities** → *Run scan* (needs internet): real OSV.dev advisories for the exact versions (e.g. `minimist@1.2.5`,
   `axios@0.21.1`, `lodash@4.17.20`), severities, fixed versions, the chain that introduces each one and how many packages
   are exposed. Switch on **Settings → Offline mode** to see the offline behaviour (stored results only, clearly labelled).
8. **Recovery Analysis** → `lodash` has verified candidates (`lodash-es`, `es-toolkit`) with evidence and migration complexity;
   `debug` has none and the page says so plainly.
9. **Reports** → generate PDF and JSON.

## Sample C — problematic network (cycles, hubs, isolated nodes)

* **Cycle Detection**: three cycles (3, 4 and 3 packages), e.g. `auth-lib → session-lib → token-lib → auth-lib`, with the
  strongly connected components and ranked edges to review manually (nothing is modified).
* **Criticality**: `core-hub` first; weights are adjustable live. **Dependency Explorer → Highlight → Cycle members**.
* **Simulator → C3 token-lib fails (inside a cycle)** shows propagation through a cycle terminating correctly.
* Three isolated packages (`orphan-helper`, `unused-polyfill`, `stale-shim`) appear as unreachable.
* **Scenario Comparison → custom scenario** with a hypothetical removed edge shows how breaking a coupling would change impact —
  simulated only.

## Sample B — enterprise application (≈ 80 packages)

Layered modules/services/platform/foundation packages, a deep 8-hop chain
(`ent-order-engine → … → ent-utf8-codec`), shared hubs (`ent-logger`, `ent-config-loader`), dev-only tooling, optional plugins and a
peer dependency. **B4 – test-runner fails (dev only)** vs **B1 – logger fails** shows how dependency types change the
classification (dev/optional dependents become *potentially affected* / *requires runtime verification*).

## Import your own project

**Projects → Import** (or `/projects/import`): drop `package.json` + `package-lock.json`, `requirements.txt`,
`pyproject.toml` (+ `poetry.lock`), `pom.xml`, `build.gradle`, or a ZIP. The import notice lists warnings such as "declared
dependencies only". A lockfile is what turns a shallow list into a resolved transitive graph.

## Algorithm Laboratory

Choose *Sorting*, tick Insertion + Merge + Quick, sizes 250/500/1000, *Run benchmark*: median times, memory, comparison
counts and measured-vs-predicted growth (theory predicts ×4 per doubling for insertion sort, a little over ×2 for merge and
quick sort; the measured ratios approach those values as n grows). Seeds make every run reproducible.
Other suites: traversal (BFS vs DFS), cycle detection / SCC, failure propagation, hash table, searching; vary graph
size and density.
