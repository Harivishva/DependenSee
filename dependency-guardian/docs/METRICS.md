# Metric definitions

Every figure shown in the product is computed in the backend from the stored graph. This page defines each one.
`A -> B` means A depends on B.

## Graph statistics (`/statistics`)

| Metric | Definition |
|---|---|
| Total packages | nodes with `kind = package` (the application root and module nodes are excluded) |
| Direct dependencies | packages with an incoming edge from the application or a module |
| Transitive dependencies | packages reachable from the application that are not direct |
| Unreachable packages | packages not reachable from the application (isolated/orphaned) |
| Dependency depth | shortest hop count from the application (application→module edges are free). Max depth = largest; the distribution is built in a binary search tree and read in order |
| Graph density | `E / (V (V − 1))` over all nodes of the directed graph |
| Connected components | components of the undirected projection (Kruskal spanning forest: `V − |forest edges|`) |
| Cycles / cyclic components | from DFS cycle detection and Tarjan SCC, see below |
| Is acyclic | Kahn topological sort consumed every node |
| Resolution / relation distribution | packages by `resolved`/`declared`/`inferred`/`unresolved`; edges by `declared`/`resolved`/`inferred` |

## Failure simulation (`/simulate`)

Failed packages F are the seeds. A reverse breadth-first search follows `in_edges` (dependents); forward adjacency is never
used for propagation. Time O(V + E).

| Category | Rule |
|---|---|
| `initially_failed` | in F |
| `directly_dependent` | reached at hop 1 over runtime/build edges |
| `indirectly_affected` | reached at hop ≥ 2 over runtime/build edges only |
| `potentially_affected` | no all-hard path exists, but a path using dev/peer edges does |
| `requires_runtime_verification` | every remaining path crosses an **optional** edge (a fallback may exist) |
| unaffected | not reached |

A node's class is the strongest available: all-hard path ▷ dev/peer path ▷ optional path. It never depends on traversal order.
Dependents of a weakly affected node inherit its weakness.

| Metric | Definition |
|---|---|
| Total packages | as above |
| Initially failed | distinct failed packages (after removing hypothetically mitigated ones) |
| Directly affected | reached packages at hop 1 (any category) |
| Indirectly affected | reached packages at hop ≥ 2 |
| **Total potentially affected** | unique reached packages **excluding** initially failed ones; a package reached through many paths counts once |
| **Impact percentage** | `total potentially affected / total packages × 100` (failed packages are not in the numerator) |
| Max propagation depth | largest hop distance from the nearest failed package to a reached package |
| Affected paths | reached packages, each with one recorded causal (shortest) path |
| Affected dependency edges | edges whose dependent end is reached and whose dependency end is failed/reached (all routes failure could travel) |
| Critical packages affected | reached packages whose criticality score ≥ the critical threshold (scores come from the unmodified graph) |
| Entry modules affected | application entry packages (declared by the application/module as runtime/build/peer) that are failed or reached |
| Confirmed runtime failures | always 0 — the analysis is structural |

Hypothetical edits (`remove_edges`, `mitigated`) are applied to an in-memory copy; the stored graph never changes.

## Criticality (`/criticality`)

Per package: direct dependents, transitive dependents, transitive dependencies, entry modules affected, structural raw
= `transitive dependents × transitive dependencies` (dependent→dependency pairs routed through the package).
Each raw metric is divided by its maximum over all packages, then

```
score = 100 × ( w_direct·direct' + w_transitive·transitive' + w_modules·modules' + w_structural·structural' )
```

defaults 0.20 / 0.40 / 0.25 / 0.15 (re-normalised to sum 1). Critical = score ≥ threshold (default 50).
Labels: *shared* ≥ 2 direct package dependents · *hotspot* critical ∧ shared · *high impact* transitive dependents ≥ 20 %
of packages · *single point of failure* critical ∧ articulation point of the undirected projection (application and modules
excluded). **The score is a relative structural heuristic, not a failure probability, and has not been statistically validated.**

## Cycles (`/cycles`)

Each DFS back edge yields one cycle path (witness); strongly connected components give the exact set of cycle
participants; simple cycles inside each SCC are enumerated up to a cap (200, length ≤ 12) and flagged when truncated.
Suggested edges are ranked by how many enumerated cycles contain them, then by how soft the dependency type is.

## Recovery (`/recovery`) and vulnerabilities

See the module headers in `analyzers/recovery.py` (labels and migration-complexity points) and
`services/vulnerabilities.py` (scan statuses, severity derivation: advisory database severity, else CVSS v3 base score
computed locally; CVSS v4 vectors are shown as `UNKNOWN` unless the advisory provides a severity).
