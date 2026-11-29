# DEPENDENCY GUARDIAN
# COMPLETE MASTER SOFTWARE DEVELOPMENT PROMPT

## 0. YOUR ROLE AND MISSION

Act as a Principal Software Architect, Senior Full-Stack Engineer, DSA Specialist, Graph Algorithm Engineer, Cybersecurity Engineer, Product Designer, Database Architect, QA Automation Engineer and Technical Documentation Specialist.

Your mission is to independently design, architect, implement, test, debug, optimize and deliver a complete working software application named:

# DEPENDENCY GUARDIAN

**Product description:** Software Dependency Intelligence, Failure Simulation and Recovery Analysis Platform.

**Tagline:** Understand your dependencies. Predict failures. Protect your software.

This is an advanced Data Structures and Algorithms course project.

The application must demonstrate how fundamental and advanced DSA concepts solve an actual software engineering problem.

This is NOT:
- A basic CRUD application.
- A static dependency visualizer.
- A generic AI dashboard.
- A frontend-only prototype.
- A collection of disconnected algorithm demonstrations.

It must be a cohesive, functional developer tool.

The defining feature is an interactive **WHAT-IF DEPENDENCY SIMULATOR** that allows developers to deliberately fail software dependencies, visualize cascading effects, measure impact, compare failure scenarios and investigate recovery strategies.

Build the actual software. Do not stop at planning, scaffolding, mockups or generating frontend screens.

---

# 1. PRODUCT VISION

Modern software applications depend on hundreds or thousands of internal and external packages.

A failure, vulnerability, incompatibility or removal of a critical dependency can affect multiple components.

Developers often lack a simple interactive way to understand these relationships and simulate their consequences.

Dependency Guardian addresses this problem.

The user should be able to:

1. Import an existing software project.
2. Extract its dependency information.
3. Construct a directed dependency graph.
4. Explore direct and transitive dependencies.
5. Identify circular dependencies.
6. Detect critical packages and structural weaknesses.
7. Simulate the failure of one or more packages.
8. Understand cascading impact.
9. Compare multiple failure scenarios.
10. Investigate potential recovery options.
11. Review known security vulnerabilities.
12. Generate professional analysis reports.
13. Experiment with and benchmark DSA algorithms.

The application must make complex dependency relationships understandable through excellent visualization and precise analysis.

---

# 2. NON-NEGOTIABLE DEVELOPMENT PRINCIPLES

Follow these principles throughout implementation.

1. Algorithmic correctness takes priority over visual appearance.
2. All major functionality must be connected to actual backend logic.
3. All required DSA implementations must be independently implemented and tested.
4. No fabricated analysis results.
5. No fake dashboard metrics.
6. No dead buttons.
7. No unnecessary AI integrations.
8. No paid API dependency.
9. No automatic execution of uploaded code.
10. No automatic package installation.
11. No unnecessary architectural complexity.
12. Every feature must have a clear purpose.

Use third-party libraries for infrastructure, rendering and integration where appropriate, but never substitute them for the custom DSA implementations required by this project.

---

# 3. TECHNOLOGY STACK

Use this stack:

## Frontend
- React
- TypeScript
- Vite
- Tailwind CSS
- React Flow or Cytoscape.js
- Framer Motion
- Lucide React
- TanStack Query
- Zustand
- Recharts

## Backend
- Python
- FastAPI
- Pydantic
- SQLAlchemy
- Alembic

## Database
- SQLite for local development.
- PostgreSQL-compatible database architecture.

## External intelligence
- OSV.dev vulnerability database.
- Ecosystem metadata APIs where appropriate.

## Testing
- Pytest
- Vitest
- React Testing Library
- Playwright

Use current stable, mutually compatible package versions.

Avoid unnecessary dependencies.

The application must run locally without paid APIs or mandatory cloud infrastructure.

---

# 4. MANDATORY VISUAL DESIGN SYSTEM

THIS SECTION IS CRITICAL.

The product must NOT look like an average AI-generated application.

I want an exceptionally neat, clean, minimal, premium developer tool.

The visual design should look professionally art-directed.

## 4.1 Design identity

Design philosophy:

**Minimalist Developer Intelligence.**

Visual benchmarks:
- Linear's clarity.
- GitHub's information architecture.
- Professional IDE interfaces.
- High-quality software observability tools.
- Premium productivity applications.

Use these as design-quality references, not templates to copy.

The product should feel like a mature engineering tool rather than a generic SaaS admin dashboard.

## 4.2 Strictly prohibited

DO NOT use:

- Generic AI dashboard templates.
- Purple-blue gradients.
- Neon glows.
- Glassmorphism-heavy interfaces.
- Gradient blobs.
- Excessively rounded cards.
- Oversized metric cards.
- Giant decorative headings.
- Random floating elements.
- Excessive shadows.
- Excessive status badges.
- Emoji navigation.
- Unnecessary illustrations.
- Repetitive card grids.
- Fake terminal decorations.
- Animated background effects.
- Decorative charts without analytical value.
- Excessive text.
- Every section inside a card.
- Unnecessary modals.
- Excessive animations.

Never fill empty space with decoration.

Whitespace is intentional.

## 4.3 Color palette

Primary application theme: Light.

Main background: #F8F9FA

Surface: #FFFFFF

Primary text: #191B1F

Secondary text: #777D87

Borders: #E7E9ED

Primary accent: #315EAB

Dark graph workspace:

Background: #15181D

Surface: #1D2229

Primary text: #E8ECF2

Secondary text: #929BA8

Borders: #303741

Semantic colors:
- Red: failed dependencies and critical errors.
- Amber: warnings.
- Green: healthy and verified states.
- Blue: active selections and interactions.

Use colors only when they communicate meaning.

## 4.4 Typography

Preferred:
- Inter.
- Geist.
- IBM Plex Sans.

Use consistent typography hierarchy.

Use monospace fonts for:
- Package names.
- Version numbers.
- IDs.
- Technical metadata.
- Dependency paths.

Use tabular numerals for metrics.

Avoid unnecessarily large text.

## 4.5 Layout

Create a compact application shell.

Sidebar sections:

WORKSPACE
- Overview
- Projects
- Dependency Explorer

ANALYSIS
- Failure Simulator
- Cycle Detection
- Criticality Analysis
- Recovery Analysis
- Vulnerabilities

TOOLS
- Scenario Comparison
- Algorithm Laboratory
- Reports

Sidebar:
- Compact.
- Fixed width on desktop.
- Simple line icons.
- Minimal active states.
- No unnecessary nested navigation.

Top navigation:
- Current project selector.
- Search.
- Analysis status.
- Settings.

Main content:
- Clear page titles.
- Short descriptions.
- Well-aligned tables.
- Minimal separators.
- Contextual panels.
- Consistent spacing.

## 4.6 Distinctive workspace design

Use a light interface for the overall product.

Use a dedicated dark canvas for:
- Dependency Explorer.
- What-If Simulator.

This distinction is intentional and should become part of Dependency Guardian's visual identity.

The graph should occupy most of the available workspace.

Use compact contextual inspectors instead of navigating away whenever possible.

## 4.7 Interaction quality

Implement:
- Subtle hover states.
- Consistent focus indicators.
- Small transition durations.
- Clear selection states.
- Proper loading indicators.
- Useful empty states.
- Helpful error messages.
- Keyboard accessibility.
- Confirmation for destructive actions.

The interface should remain predictable and calm.

## 4.8 Design acceptance criteria

Inspect every page and ask:

1. Does it look like a generic AI-generated dashboard?
2. Is there unnecessary text?
3. Are cards being used unnecessarily?
4. Is the spacing consistent?
5. Are colors meaningful?
6. Is the information hierarchy clear?
7. Is the graph the visual priority?
8. Can a developer understand the interface immediately?

If the answer reveals poor design, redesign it.

Do not compromise this section.

---

# 5. SYSTEM ARCHITECTURE

Use a modular full-stack architecture.

Recommended repository structure:

dependency-guardian/

frontend/
- src/components/
- src/features/
- src/pages/
- src/hooks/
- src/services/
- src/stores/
- src/types/
- src/utils/

backend/
- app/api/
- app/core/
- app/models/
- app/schemas/
- app/services/
- app/parsers/
- app/algorithms/
- app/simulators/
- app/analyzers/
- app/database/
- app/tests/

sample-projects/

docs/

scripts/

Separate:
1. Project ingestion.
2. Dependency normalization.
3. Graph construction.
4. Custom DSA engine.
5. Analysis services.
6. Simulation services.
7. API layer.
8. Frontend presentation.

Do not put all business logic inside API routes.

---

# 6. MODULE ONE — PROJECT IMPORT AND DEPENDENCY EXTRACTION

Build a fully functional project ingestion system.

Supported ecosystems:

### JavaScript / TypeScript
- package.json
- package-lock.json
- npm dependency declarations.

### Python
- requirements.txt
- pyproject.toml
- Poetry lock files where feasible.

### Java
- pom.xml
- Gradle build files where feasible.

Implement independent parsers.

Extract:

- Package name.
- Version.
- Version constraints.
- Ecosystem.
- Direct dependencies.
- Transitive dependencies where lockfile information exists.
- Development dependencies.
- Optional dependencies.
- Peer dependencies.
- Parent package.
- Dependency depth.
- Dependency relationship type.

Support:

1. Individual manifest uploads.
2. ZIP project uploads.
3. Included sample projects.
4. Multiple project workspaces.

Create a normalized dependency model independent of the source ecosystem.

IMPORTANT:

Do not claim that manifest declarations provide a fully resolved dependency tree.

Clearly distinguish:
- Declared dependencies.
- Resolved dependencies.
- Inferred relationships.
- Unresolved dependencies.

For ZIP uploads:
- Validate extensions and contents.
- Limit archive size.
- Prevent ZIP path traversal.
- Reject suspicious archives.
- Never execute uploaded code.
- Never install packages automatically.
- Never expose uploaded filesystem paths.

Provide useful parser errors.

---

# 7. MODULE TWO — DEPENDENCY GRAPH INTELLIGENCE

Represent the software project as a directed graph.

Convention:

A -> B means A depends on B.

This direction must remain consistent across the entire application.

Maintain:
- Forward adjacency: dependencies of a package.
- Reverse adjacency: packages depending on a package.

Implement a custom adjacency-list graph.

Features:

1. Interactive graph visualization.
2. Direct dependency identification.
3. Transitive dependency identification.
4. Dependency depth.
5. Dependency path exploration.
6. Package search.
7. Node selection.
8. Relationship inspection.
9. Graph filtering.
10. Zoom and pan.
11. Isolated node identification.
12. Graph statistics.
13. Dependency type filtering.
14. Package ecosystem filtering.

Graph layout options:
- Hierarchical.
- Force-directed.
- Circular.
- Depth-based.

Use React Flow or Cytoscape.js for rendering and layout only.

All graph algorithms must be implemented independently.

On selecting a node, open a contextual inspector showing:
- Name.
- Version.
- Ecosystem.
- Direct dependencies.
- Direct dependents.
- Transitive dependents.
- Dependency depth.
- Criticality.
- Vulnerability information.

Use subtle node styling.

Do not make every node a large colorful card.

---

# 8. MODULE THREE — WHAT-IF DEPENDENCY SIMULATOR

THIS IS THE SIGNATURE FEATURE OF DEPENDENCY GUARDIAN.

Give it the highest implementation priority.

Create a dedicated simulation workspace.

## 8.1 User capabilities

Allow users to:

- Select any package.
- Simulate its failure.
- Restore a failed package.
- Fail multiple packages simultaneously.
- Create named scenarios.
- Save scenarios.
- Duplicate scenarios.
- Reset simulations.
- Compare scenarios.
- Inspect propagation paths.

## 8.2 Core failure propagation algorithm

Given:

A -> B means A depends on B.

If B fails, A may be affected.

Therefore, traverse REVERSE dependency edges.

Implement BFS-based failure propagation using your custom queue.

Algorithm:

1. Accept one or more failed package IDs.
2. Initialize a visited set.
3. Insert initial failures into a custom queue.
4. Traverse reverse adjacency.
5. Identify all reachable dependents.
6. Avoid repeated processing.
7. Record propagation order.
8. Record the causal path for each affected package.
9. Calculate propagation depth.
10. Generate a structured simulation result.

Target complexity:

O(V + E).

Do not traverse forward adjacency for failure propagation.

## 8.3 Dependency type awareness

Consider:
- Runtime dependencies.
- Development dependencies.
- Optional dependencies.
- Peer dependencies.
- Build-time dependencies.

A failure in a development dependency does not necessarily imply runtime application failure.

An optional dependency may have fallback behavior.

An affected component is not automatically a confirmed runtime failure.

Use classifications:
- Initially failed.
- Directly dependent.
- Indirectly affected.
- Potentially affected.
- Unaffected.
- Requires runtime verification.

## 8.4 Impact analytics

Calculate:

- Total packages.
- Initially failed packages.
- Directly affected packages.
- Indirectly affected packages.
- Total potentially affected packages.
- Maximum propagation depth.
- Number of affected paths.
- Number of critical modules affected.
- Impact percentage.

Define:

Impact percentage =
Unique potentially affected packages / Total packages * 100.

Exclude initially failed packages from this numerator.

Avoid double-counting nodes reached through multiple paths.

Document every metric.

## 8.5 Simulation visualization

Create a large dark graph workspace.

During simulation:
- Failed nodes become red.
- Direct impacts become amber.
- Indirect impacts receive a distinct restrained treatment.
- Unaffected nodes remain neutral.
- Causal edges become highlighted.
- Propagation order is displayed.

Add subtle sequential propagation animation.

Include:
- Simulation controls.
- Scenario selector.
- Package search.
- Impact statistics.
- Event timeline.
- Results inspector.
- Reset and restore controls.

Animations must never compromise graph readability.

## 8.6 Multiple scenarios

Support:

Scenario A: One package failure.

Scenario B: Multiple package failures.

Scenario C: Critical package failure.

Scenario D: User-defined custom scenario.

Compare:
- Affected package count.
- Impact percentage.
- Critical components affected.
- Propagation depth.
- Impacted modules.
- Recovery estimates.

Use the same underlying project graph for fair comparisons.

Preserve scenario snapshots and prevent accidental mutation of the original project.

---

# 9. MODULE FOUR — CIRCULAR DEPENDENCY DETECTOR

Implement:

- DFS-based directed cycle detection.
- Cycle path reconstruction.
- Multiple cycle detection.
- Strongly connected components.
- Tarjan's or Kosaraju's algorithm.
- Cycle visualization.

Example:

A -> B -> C -> A.

Display the exact cycle path.

Show:
- Number of cycles.
- Cycle lengths.
- Involved packages.
- Strongly connected components.
- Suggested edges for manual architectural review.

Do not report a cycle without showing its path.

Do not automatically modify dependencies.

---

# 10. MODULE FIVE — CRITICAL DEPENDENCY ANALYZER

Identify packages with significant downstream influence.

Calculate:

1. Direct dependent count.
2. Transitive dependent count.
3. Downstream impact.
4. Dependency depth.
5. Structural importance.
6. Criticality score.

Create a transparent configurable scoring model.

Example:

Criticality score =
Weighted normalized combination of:
- Direct dependents.
- Transitive dependents.
- Critical application modules affected.
- Structural importance.

Normalize to 0–100.

Document weights and formulas.

Do not represent heuristic scores as statistically validated failure probabilities.

Identify:
- Top critical packages.
- Single points of failure.
- High-impact dependencies.
- Shared dependencies.
- Dependency hotspots.

Implement ranking using your custom sorting algorithms.

Optional: articulation-point analysis on an appropriately documented undirected projection. Clearly explain its limitations.

---

# 11. MODULE SIX — DEPENDENCY RECOVERY ANALYZER

Build a recovery recommendation engine.

When a package fails:

1. Identify affected packages.
2. Identify the functionality required.
3. Search a curated alternative-package dataset.
4. Evaluate ecosystem compatibility.
5. Check version compatibility.
6. Inspect available metadata.
7. Rank candidates.
8. Estimate migration complexity using documented rules.

Candidate labels:

- Verified compatible.
- Potential alternative.
- Compatibility unknown.
- Incompatible.

Do not recommend replacements based only on similar names.

Require actual evidence or curated compatibility mappings.

Generate a recovery plan for developer review.

Never automatically modify project files or install replacement packages.

If no verified candidate exists, say so.

---

# 12. MODULE SEVEN — VULNERABILITY INTELLIGENCE

Integrate OSV.dev.

For each supported dependency:

- Query correct ecosystem and package identifier.
- Check affected versions.
- Retrieve vulnerability IDs.
- Display severity where available.
- Display descriptions.
- Show source references.
- Show fixed versions where available.

Features:
- Vulnerability overview.
- Severity distribution.
- Package vulnerability inspector.
- Transitive vulnerability tracing.
- Vulnerability impact analysis.
- Recommended update information.

Handle:
- API errors.
- Rate limits.
- Timeouts.
- Missing results.
- Outdated cached results.
- Offline mode.

Never invent vulnerability findings.

Never interpret failed scanning as proof that a package is safe.

Show scan timestamps and source information.

Send only required package metadata to external APIs.

Never upload source code to OSV.

---

# 13. MODULE EIGHT — ANALYTICS DASHBOARD

Create a restrained analytical dashboard.

Display:
- Total packages.
- Direct dependencies.
- Transitive dependencies.
- Dependency depth.
- Circular dependency count.
- Critical packages.
- Known vulnerability findings.
- Potentially affected components.
- Graph density.
- Recent simulation activity.

Visualizations:
- Dependency composition.
- Ecosystem distribution.
- Criticality ranking.
- Dependency depth distribution.
- Vulnerability severity distribution.
- Simulation history.

Avoid decorative charts.

Every displayed number must be calculated from actual backend data.

Provide meaningful loading, empty and error states.

---

# 14. MODULE NINE — SCENARIO COMPARISON

Compare:

- Single-package failure scenarios.
- Multi-package failure scenarios.
- Critical package failures.
- Different recovery strategies.
- Original graph versus hypothetical modified graph.

Display:
- Affected-node differences.
- Impact percentage.
- Propagation depth.
- Criticality differences.
- Recovery complexity.
- Impacted modules.

Allow report export.

Clearly distinguish simulated changes from actual project changes.

---

# 15. MODULE TEN — REPORT GENERATION

Generate professional reports in PDF and JSON.

Include:

1. Project information.
2. Ecosystem.
3. Dependency summary.
4. Graph statistics.
5. Cycle detection results.
6. Critical package rankings.
7. Vulnerability findings.
8. Simulation results.
9. Recovery recommendations.
10. Complexity analysis.
11. Analysis timestamp.
12. Limitations and assumptions.

Reports must use real analysis results.

---

# 16. MODULE ELEVEN — CUSTOM DSA ENGINE

This is a mandatory academic requirement.

Create an independent algorithms package.

Do not use NetworkX or other graph libraries to implement core algorithms.

## Graph
- Adjacency-list representation.
- Forward and reverse adjacency.
- Insert and delete nodes.
- Insert and delete edges.
- Graph traversal.
- Graph statistics.

## Stack
Implement:
- Push.
- Pop.
- Peek.
- Is-empty.

Use in DFS and cycle detection.

## Queue
Implement:
- Enqueue.
- Dequeue.
- Front.
- Is-empty.

Use in BFS.

## Hash table
Implement separate chaining.

Support:
- Insert.
- Search.
- Update.
- Delete.

Use for package lookup and indexing.

## Linked list
Implement doubly linked list.

Use for simulation history and analysis event history.

## Sorting
Implement:
- Insertion sort.
- Merge sort.
- Quick sort.
- Heap sort.

Use for ranking and ordering analytical results.

## Searching
Implement:
- Linear search.
- Binary search on sorted data.

## Trees
Implement Binary Search Tree:
- Insert.
- Search.
- Delete.
- Inorder.
- Preorder.
- Postorder.

## Heap
Implement binary min-heap and max-heap where useful.

## Graph algorithms
Implement:
- BFS.
- DFS.
- Directed cycle detection.
- Topological sorting.
- Dijkstra shortest path.
- Prim's or Kruskal's MST on an appropriate undirected representation.
- Strongly connected components.
- Articulation points where applicable.

## Recursion
Implement recursive algorithms where appropriate.

Provide iterative alternatives for deep graphs.

## Complexity documentation

For each algorithm document:
- Purpose.
- Input assumptions.
- Time complexity.
- Space complexity.
- Best, average and worst cases where meaningful.

Python dictionaries and sets may be used for normal application bookkeeping, but they must not replace the custom DSA structures being demonstrated.

Every required implementation must have unit tests.

Only include algorithms in application workflows where their mathematical assumptions make sense.

---

# 17. MODULE TWELVE — ALGORITHM LABORATORY

Create an interactive Algorithm Laboratory.

Allow users to run and compare:

- BFS versus DFS.
- Sorting algorithms.
- Hash table operations.
- Graph traversal.
- Cycle detection.
- Failure propagation.
- Different graph sizes and densities.

Display:
- Execution time.
- Number of nodes processed.
- Number of edges examined.
- Input size.
- Memory usage where practical.
- Theoretical complexity.
- Measured performance.

Use repeated runs and meaningful statistics.

Generate deterministic datasets.

Do not confuse theoretical complexity with actual measured execution time.

Make the laboratory useful for academic demonstration.

---

# 18. REQUIRED APPLICATION PAGES

Build:

1. Overview.
2. Projects.
3. Project Import.
4. Dependency Explorer.
5. What-If Simulator.
6. Cycle Detection.
7. Criticality Analysis.
8. Recovery Analysis.
9. Vulnerability Intelligence.
10. Scenario Comparison.
11. Algorithm Laboratory.
12. Reports.
13. Settings.

Use consistent navigation and shared project state.

Preserve relevant selections while navigating.

---

# 19. API ARCHITECTURE

Create properly structured REST APIs.

Suggested endpoints:

POST /api/projects/upload

GET /api/projects

GET /api/projects/{project_id}

GET /api/projects/{project_id}/graph

GET /api/projects/{project_id}/statistics

GET /api/projects/{project_id}/cycles

GET /api/projects/{project_id}/criticality

POST /api/projects/{project_id}/simulate

POST /api/projects/{project_id}/compare-scenarios

GET /api/projects/{project_id}/vulnerabilities

GET /api/projects/{project_id}/recovery

GET /api/projects/{project_id}/reports

GET /api/algorithms/benchmarks

POST /api/algorithms/benchmarks/run

Use:
- Pydantic validation.
- Appropriate HTTP methods.
- Structured error responses.
- Response schemas.
- API documentation.
- Proper service boundaries.

---

# 20. DATABASE ARCHITECTURE

Create normalized entities:

- Projects.
- Packages.
- DependencyEdges.
- SimulationScenarios.
- SimulationResults.
- VulnerabilityFindings.
- RecoveryRecommendations.
- AnalysisHistory.
- GeneratedReports.

Use:
- Foreign keys.
- Appropriate indexes.
- Transactions.
- Database migrations.
- Efficient queries.

Design the persistence layer so PostgreSQL can replace SQLite later.

---

# 21. SAMPLE PROJECTS AND DEMO MODE

The application must be demonstrable immediately.

Create three deterministic sample projects.

### Sample A — Small Web Application
Approximately 15–25 packages.

Include:
- Direct dependencies.
- Transitive dependencies.
- Shared packages.

### Sample B — Enterprise Application
Approximately 60–100 packages.

Include:
- Deep dependency chains.
- Shared dependencies.
- High-impact nodes.
- Different dependency types.

### Sample C — Problematic Dependency Network
Include:
- Circular dependencies.
- Highly connected packages.
- Isolated nodes.
- Multiple failure paths.
- Critical dependencies.

Provide one-click demo loading.

Provide preconfigured simulation scenarios.

Label synthetic data clearly.

Never present synthetic vulnerability findings as actual vulnerabilities.

---

# 22. SECURITY AND RELIABILITY

Implement:
- Upload validation.
- ZIP extraction protection.
- File size limits.
- Path traversal protection.
- Safe file handling.
- Rate limiting where appropriate.
- CORS restrictions.
- API timeouts.
- Database transaction safety.
- Secure error handling.
- Logging without exposing sensitive source code.

Never execute uploaded project code.

Never install dependencies automatically.

Never expose server filesystem paths or internal stack traces.

---

# 23. TESTING AND QUALITY ASSURANCE

Use Pytest, Vitest, React Testing Library and Playwright.

Backend testing:
- All custom data structures.
- All major algorithms.
- Manifest parsers.
- Graph construction.
- Forward and reverse adjacency.
- BFS failure propagation.
- Cycle detection.
- SCC.
- Criticality.
- Scenario comparison.
- Vulnerability API handling.
- Recovery validation.
- Report generation.
- Upload security.

Frontend testing:
- Project import.
- Project selection.
- Graph rendering.
- Node selection.
- Failure simulation.
- Scenario comparison.
- Search and filtering.
- Report download.
- Error and empty states.

End-to-end workflow A:
1. Launch application.
2. Load sample project.
3. Explore graph.
4. Select a package.
5. Simulate failure.
6. Verify affected nodes.
7. Run second scenario.
8. Compare scenarios.
9. Export report.

Workflow B:
1. Load problematic sample.
2. Detect cycles.
3. Inspect cycle path.
4. Analyze criticality.
5. Review recovery candidates.

Workflow C:
1. Upload a real supported manifest.
2. Parse dependencies.
3. Construct graph.
4. Run analyses.
5. Execute failure simulation.

Do not mark a feature complete because its page loads.

Verify actual calculations and user interactions.

---

# 24. PERFORMANCE

Target:
- 100 nodes: comfortable interactive experience.
- 500 nodes: usable with optimized layouts and filtering.
- 1,000 nodes: performance target with rendering optimizations.

Use:
- Adjacency lists.
- Hash-based lookups.
- Efficient graph traversal.
- Memoization where appropriate.
- Pagination.
- Lazy loading.
- Graph rendering optimization.
- Avoid unnecessary graph reconstruction.

Benchmark actual performance.

---

# 25. DOCUMENTATION

Create:

- README.md.
- Architecture documentation.
- API documentation.
- Database documentation.
- DSA implementation documentation.
- Algorithm complexity reference.
- Installation guide.
- Testing guide.
- Demo guide.
- Limitations document.

Create a separate DSA syllabus mapping.

For every relevant syllabus concept explain:
- Where it is implemented.
- Why it is required.
- How it works.
- Time complexity.
- Space complexity.
- Why the selected structure or algorithm is appropriate.

Do not claim optional or theoretical algorithms are fully implemented.

---

# 26. DEVELOPMENT EXECUTION PROTOCOL

Work autonomously.

Do not stop after producing a plan.

### PHASE 1 — INSPECT
- Inspect existing repository.
- Identify available tools.
- Preserve useful files.
- Establish architecture.
- Create implementation roadmap.

### PHASE 2 — FOUNDATION
- Configure frontend.
- Configure backend.
- Configure database.
- Establish design system.
- Establish API structure.

### PHASE 3 — DSA ENGINE
- Implement graph.
- Implement stack.
- Implement queue.
- Implement linked list.
- Implement hash table.
- Implement heap.
- Implement trees.
- Implement algorithms.
- Write unit tests.

### PHASE 4 — INGESTION
- Implement parsers.
- Normalize dependencies.
- Construct graphs.
- Add sample projects.
- Validate graph correctness.

### PHASE 5 — CORE APPLICATION
- Build dashboard.
- Build graph explorer.
- Build failure simulator.
- Build cycle detection.
- Build criticality analysis.

### PHASE 6 — ADVANCED FEATURES
- Build recovery analysis.
- Integrate OSV.
- Build scenario comparison.
- Build report generation.

### PHASE 7 — ALGORITHM LABORATORY
- Build benchmarks.
- Build interactive algorithm comparisons.
- Validate performance measurements.

### PHASE 8 — INTEGRATION
- Connect every frontend feature to backend APIs.
- Implement loading and error states.
- Verify persistent project state.
- Polish all interactions.

### PHASE 9 — VERIFICATION
- Run backend tests.
- Run frontend tests.
- Run E2E tests.
- Launch complete application.
- Exercise actual user workflows.
- Fix failures.
- Repeat tests.

### PHASE 10 — FINAL DELIVERY
- Verify all modules.
- Verify no dead buttons.
- Verify no fabricated metrics.
- Verify simulation correctness.
- Verify API integration.
- Verify documentation.
- Produce final implementation report.

At every phase:

IMPLEMENT -> TEST -> INSPECT -> FIX -> RETEST -> CONTINUE.

Do not conceal failures.

Do not weaken tests to make them pass.

If an external API is unavailable, implement graceful offline functionality and document the limitation.

If a feature is incomplete, report it honestly and continue with other work.

---

# 27. FINAL ACCEPTANCE CRITERIA

The application is complete only when:

[ ] Application starts locally.

[ ] Sample projects load.

[ ] Supported manifests upload successfully.

[ ] Dependencies are correctly extracted.

[ ] Dependency graph reflects actual data.

[ ] Direct and transitive relationships are distinguishable.

[ ] Graph interactions work.

[ ] Custom stack, queue, linked list, hash table and heap work.

[ ] Custom tree implementation works.

[ ] BFS and DFS work.

[ ] Directed cycle detection reconstructs paths.

[ ] SCC detection works.

[ ] Criticality calculations are consistent.

[ ] Single-package failure simulation works.

[ ] Multiple-package failure simulation works.

[ ] Reverse-edge failure propagation is correct.

[ ] Impact metrics are consistent.

[ ] Scenario comparison works.

[ ] Recovery analysis is evidence-based.

[ ] Vulnerability integration works when online.

[ ] Offline mode works.

[ ] Dashboard metrics are dynamic.

[ ] Algorithm Laboratory works.

[ ] Reports export correctly.

[ ] Main workflows pass end-to-end tests.

[ ] Documentation is complete.

[ ] No major feature is merely a mockup.

[ ] UI follows the mandatory minimalist design specification.

---

# 28. FINAL PRODUCT EXPECTATION

Build Dependency Guardian as a serious, polished software engineering intelligence product.

Its distinguishing qualities must be:

1. A technically sound custom DSA engine.
2. An excellent interactive dependency graph.
3. A powerful What-If Failure Simulator.
4. Meaningful impact and criticality calculations.
5. Evidence-based recovery analysis.
6. Practical vulnerability intelligence.
7. A professional Algorithm Laboratory.
8. A clean, distinctive and minimalist interface.

The What-If Simulator must be the centerpiece.

The dependency graph must be the visual centerpiece.

The DSA engine must be the technical foundation.

The interface must be quiet, intuitive and exceptionally well-designed.

Do not add unnecessary features just to make the application look bigger.

Do not compromise algorithmic correctness.

Do not stop at a prototype.

**Build, execute, test, debug and deliver the complete working application.**

Begin by inspecting the current workspace and proceed autonomously through all development phases.

Your final response must report:
- Implemented features.
- Technology stack.
- Custom DSA implementations.
- Completed modules.
- Actual test results.
- Remaining limitations.
- Exact commands to run the application.

Only report features as complete when they have actually been implemented and verified.