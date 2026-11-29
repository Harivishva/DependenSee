import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ConfirmButton, EmptyState, ErrorState } from "../components/ui";
import { PackagePicker } from "../components/PackagePicker";
import { useApp } from "../stores/appStore";
import { apiError, graph, mockApi, project, renderApp } from "../test/utils";
import type { SimResult } from "../types/api";

// Cytoscape needs a real canvas: replace the renderer with a keyboard-accessible stand-in that exposes the same props.
vi.mock("../features/graph/GraphCanvas", () => ({
  GraphCanvas: (p: any) => (
    <div data-testid="graph-canvas" data-nodes={p.graph.nodes.length} data-sim={p.sim ? "yes" : "no"} data-layout={p.layout} data-playhead={String(p.playhead)}>
      {p.graph.nodes.map((n: any) => (
        <button key={n.id} onClick={() => p.onSelect?.(n.id)} data-state={p.sim?.nodes[n.id]?.category ?? "none"}>{`node ${n.name}`}</button>
      ))}
    </div>
  ),
}));

import Comparison from "./Comparison";
import Explorer from "./Explorer";
import Overview from "./Overview";
import Projects from "./Projects";
import Reports from "./Reports";
import Simulator from "./Simulator";
import Vulnerabilities from "./Vulnerabilities";
import Cycles from "./Cycles";
import Recovery from "./Recovery";

const stats = {
  total_packages: 3, total_nodes: 4, total_edges: 3, direct_dependencies: 1, transitive_dependencies: 2, unreachable_packages: 0, max_depth: 3,
  average_depth: 2, depth_distribution: [{ depth: 1, count: 1 }, { depth: 2, count: 1 }, { depth: 3, count: 1 }],
  ecosystem_distribution: [{ ecosystem: "npm", count: 3 }], edge_type_distribution: [{ type: "runtime", count: 2 }, { type: "dev", count: 1 }],
  relation_distribution: [], resolution_distribution: [], density: 0.25, isolated_packages: [], connected_components: 1, cycle_count: 0,
  cyclic_component_count: 0, packages_in_cycles: 0, is_acyclic: true, max_dependents: 1, max_dependencies: 1, average_dependencies: 0.7,
};

const sim: SimResult = {
  failed: ["npm:core@1.0.0"],
  nodes: {
    "npm:core@1.0.0": { category: "initially_failed", depth: 0, order: 0, via: null, edge_type: null, path: ["npm:core@1.0.0"], kind: "package" },
    "npm:web@1.0.0": { category: "directly_dependent", depth: 1, order: 1, via: "npm:core@1.0.0", edge_type: "runtime", path: ["npm:core@1.0.0", "npm:web@1.0.0"], kind: "package" },
    "app:demo": { category: "indirectly_affected", depth: 2, order: 2, via: "npm:web@1.0.0", edge_type: "runtime", path: ["npm:core@1.0.0", "npm:web@1.0.0", "app:demo"], kind: "application" },
  },
  sequence: [], causal_edges: [], components_affected: ["app:demo"], critical_affected_ids: [],
  metrics: {
    total_packages: 3, initially_failed: 1, directly_affected: 1, indirectly_affected: 0, total_potentially_affected: 1, impact_percent: 33.33,
    max_depth: 1, affected_paths: 1, affected_edges: 2, critical_affected: 0, entry_modules_affected: 1,
    category_counts: { initially_failed: 1, directly_dependent: 1, indirectly_affected: 0, potentially_affected: 0, requires_runtime_verification: 0 },
    application_affected: true, application_category: "indirectly_affected", confirmed_runtime_failures: 0,
  },
  failed_info: [{ id: "npm:core@1.0.0", label: "core@1.0.0", criticality: 80, mitigated: false }],
  timeline: [{ step: 0, packages: ["npm:core@1.0.0"], labels: ["core@1.0.0"] }, { step: 1, packages: ["npm:web@1.0.0"], labels: ["web@1.0.0"] }],
  labels: { "npm:core@1.0.0": "core@1.0.0", "npm:web@1.0.0": "web@1.0.0", "app:demo": "demo@1.0.0" },
  scenario: { name: "x", failed_keys: ["npm:core@1.0.0"], modifications: { remove_edges: [], mitigated: [] } }, hypothetical: false,
  metric_definitions: { directly_affected: "def" }, note: "Simulated result. Structural only.", stats: { nodes_processed: 3, edges_examined: 3 },
};

const base = () => ({
  "GET /api/projects": [project],
  "GET /api/projects/1/graph": graph,
  "GET /api/projects/1/statistics": stats,
  "GET /api/projects/1/scenarios": [
    { id: 10, project_id: 1, name: "Preset A", failed_keys: ["npm:core@1.0.0"], modifications: {}, is_preset: true, created_at: null },
    { id: 11, project_id: 1, name: "Preset B", failed_keys: ["npm:util@1.0.0"], modifications: {}, is_preset: true, created_at: null },
  ],
});

beforeEach(() => { vi.unstubAllGlobals(); });

describe("shared UI states", () => {
  it("ConfirmButton needs two clicks and can be cancelled", async () => {
    const onConfirm = vi.fn();
    const u = userEvent.setup();
    renderApp(<ConfirmButton label="Delete" confirmLabel="Really delete" onConfirm={onConfirm} />);
    await u.click(screen.getByRole("button", { name: "Delete" }));
    expect(onConfirm).not.toHaveBeenCalled();
    await u.click(screen.getByRole("button", { name: "Cancel" }));
    expect(screen.getByRole("button", { name: "Delete" })).toBeInTheDocument();
    await u.click(screen.getByRole("button", { name: "Delete" }));
    await u.click(screen.getByRole("button", { name: "Really delete" }));
    expect(onConfirm).toHaveBeenCalledTimes(1);
  });

  it("ErrorState explains a missing backend and offers retry", async () => {
    const retry = vi.fn();
    const { ApiError } = await import("../services/api");
    renderApp(<ErrorState error={new ApiError(0, "network", "Cannot reach the API")} retry={retry} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Backend unavailable");
    await userEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(retry).toHaveBeenCalled();
  });

  it("EmptyState renders title and hint", () => {
    renderApp(<EmptyState title="Nothing here" hint="Try again" />);
    expect(screen.getByText("Nothing here")).toBeInTheDocument();
    expect(screen.getByText("Try again")).toBeInTheDocument();
  });
});

describe("PackagePicker", () => {
  it("searches the API and returns the chosen package id with the keyboard", async () => {
    mockApi({ "GET /api/projects/1/search": () => [{ id: "npm:lodash@4.17.20", name: "lodash", version: "4.17.20", ecosystem: "npm" }] });
    const onPick = vi.fn();
    const u = userEvent.setup();
    renderApp(<PackagePicker projectId={1} onPick={onPick} />);
    await u.type(screen.getByRole("combobox"), "lod");
    expect(await screen.findByRole("option", { name: /lodash/ })).toBeInTheDocument();
    await u.keyboard("{Enter}");
    expect(onPick).toHaveBeenCalledWith("npm:lodash@4.17.20");
  });

  it("says when nothing matches", async () => {
    mockApi({ "GET /api/projects/1/search": [] });
    renderApp(<PackagePicker projectId={1} onPick={() => {}} />);
    await userEvent.type(screen.getByRole("combobox"), "zzz");
    expect(await screen.findByText(/No package matches/)).toBeInTheDocument();
  });
});

describe("Projects page", () => {
  it("shows the empty state, loads a sample on click and selects it", async () => {
    let projects: unknown[] = [];
    mockApi({
      "GET /api/projects": () => projects,
      "GET /api/samples": [{ key: "small-web-app", title: "Sample A", description: "desc", synthetic: false, scannable: true, files: [], scenario_count: 4 }],
      "POST /api/samples/small-web-app/load": () => { projects = [project]; return project; },
    });
    renderApp(<Projects />, { projectId: null });
    expect(await screen.findByText("No projects yet")).toBeInTheDocument();
    await userEvent.click(await screen.findByRole("button", { name: "Load" }));
    await waitFor(() => expect(useApp.getState().projectId).toBe(1));
    expect(await screen.findByText(/Loaded “Demo project”/)).toBeInTheDocument();
  });

  it("deletes a project only after confirmation", async () => {
    const { calls } = mockApi({ "GET /api/projects": [project], "GET /api/samples": [], "DELETE /api/projects/1": undefined });
    const u = userEvent.setup();
    renderApp(<Projects />);
    await u.click(await screen.findByRole("button", { name: "Delete" }));
    expect(calls.some((c) => c.key === "DELETE /api/projects/1")).toBe(false);
    await u.click(screen.getByRole("button", { name: "Delete project" }));
    await waitFor(() => expect(calls.some((c) => c.key === "DELETE /api/projects/1")).toBe(true));
  });

  it("imports selected files and shows parser errors from the API", async () => {
    mockApi({ "GET /api/projects": [], "GET /api/samples": [], "POST /api/projects/upload": () => apiError(422, "invalid_input", "package.json: invalid JSON at line 1") });
    const u = userEvent.setup();
    renderApp(<Projects />, { projectId: null });
    const input = await screen.findByLabelText("Choose manifest files");
    await u.upload(input, new File(["{bad"], "package.json", { type: "application/json" }));
    expect(screen.getByRole("list", { name: "Selected files" })).toHaveTextContent("package.json");
    await u.click(screen.getByRole("button", { name: "Import and analyse" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("invalid JSON at line 1");
  });

  it("disables import until a file is chosen", async () => {
    mockApi({ "GET /api/projects": [], "GET /api/samples": [] });
    renderApp(<Projects />, { projectId: null });
    expect(await screen.findByRole("button", { name: "Import and analyse" })).toBeDisabled();
  });
});

describe("Overview", () => {
  const overview = {
    statistics: stats, critical_count: 1, top_critical: [{ id: "npm:core@1.0.0", rank: 1, name: "core", score: 88.5 }],
    vulnerabilities: { status: "stored", scanned_at: null, finding_count: 0, vulnerable_package_count: 0, severity_distribution: [], packages_scanned: 0, packages_skipped: 0, synthetic_project: false },
    simulations: [], last_simulation_affected: null, history: [{ id: 1, kind: "import", summary: "Imported 3 packages / 3 edges", details: {}, created_at: "2026-01-01T00:00:00Z" }],
  };

  it("renders metrics from the backend response and never invents a vulnerability count", async () => {
    mockApi({ ...base(), "GET /api/projects/1/overview": overview });
    renderApp(<Overview />);
    const metrics = await screen.findByLabelText("Project metrics");
    expect(within(metrics).getByText("Packages").nextSibling).toHaveTextContent("3");
    expect(within(metrics).getByText("Max depth").nextSibling).toHaveTextContent("3");
    expect(within(metrics).getByText("Known vulnerabilities").nextSibling).toHaveTextContent("—");
    expect(await screen.findByText("Not scanned yet")).toBeInTheDocument();
    expect(screen.getByText("No saved simulations")).toBeInTheDocument();
    expect(screen.getByText("Imported 3 packages / 3 edges")).toBeInTheDocument();
  });

  it("shows an error state with retry when the backend fails", async () => {
    mockApi({ ...base(), "GET /api/projects/1/overview": () => apiError(500, "internal_error", "An internal error occurred.") });
    renderApp(<Overview />);
    expect(await screen.findByRole("alert")).toHaveTextContent("An internal error occurred.");
    expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
  });

  it("guides the user when there is no project", async () => {
    mockApi({ "GET /api/projects": [] });
    renderApp(<Overview />, { projectId: null });
    expect(await screen.findByText("No project selected")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Open Projects" })).toHaveAttribute("href", "/projects");
  });
});

describe("Explorer", () => {
  it("renders the graph and opens the inspector for a selected node", async () => {
    mockApi({
      ...base(),
      "GET /api/projects/1/package": () => ({
        id: "npm:core@1.0.0", name: "core", version: "1.0.0", ecosystem: "npm", kind: "package", resolution: "resolved", constraint: null, depth: 2,
        direct_dependencies: [{ id: "npm:util@1.0.0", name: "util", version: "1.0.0", ecosystem: "npm", kind: "package", resolution: "resolved", depth: 3, dep_type: "dev", relation: "resolved" }],
        direct_dependents: [{ id: "npm:web@1.0.0", name: "web", version: "1.0.0", ecosystem: "npm", kind: "package", resolution: "resolved", depth: 1, dep_type: "runtime", relation: "resolved" }],
        transitive_dependents_count: 2, transitive_dependencies_count: 1, criticality: { rank: 1, score: 80, critical: true, single_point_of_failure: false, hotspot: false, shared: false },
        shortest_path_from_root: ["app:demo", "npm:web@1.0.0", "npm:core@1.0.0"], cheapest_path_from_root: null, vulnerabilities: [],
      }),
    });
    const u = userEvent.setup();
    renderApp(<Explorer />);
    expect(await screen.findByTestId("graph-canvas")).toHaveAttribute("data-nodes", "4");
    await u.click(screen.getByRole("button", { name: "node core" }));
    const inspector = await screen.findByRole("complementary", { name: "Package inspector" });
    expect(await within(inspector).findByText("Transitive dependents")).toBeInTheDocument();
    expect(within(inspector).getByText(/Direct dependencies/)).toBeInTheDocument();
    expect(within(inspector).getByRole("button", { name: /Simulate failure/ })).toBeInTheDocument();
    await u.click(within(inspector).getByRole("button", { name: "Close inspector" }));
    expect(screen.queryByRole("complementary", { name: "Package inspector" })).not.toBeInTheDocument();
  });

  it("changes layout and dependency-type filters", async () => {
    mockApi(base());
    const u = userEvent.setup();
    renderApp(<Explorer />);
    await screen.findByTestId("graph-canvas");
    await u.selectOptions(screen.getByLabelText("Layout"), "force");
    expect(screen.getByTestId("graph-canvas")).toHaveAttribute("data-layout", "force");
    await u.click(screen.getByRole("checkbox", { name: "Show Development edges" }));
    expect(screen.getByRole("checkbox", { name: "Show Development edges" })).not.toBeChecked();
  });
});

describe("Simulator", () => {
  it("simulates a failed package, shows computed metrics and supports restore", async () => {
    const { calls } = mockApi({ ...base(), "POST /api/projects/1/simulate": () => sim });
    const u = userEvent.setup();
    renderApp(<Simulator />);
    expect(await screen.findByText(/No package failed yet/)).toBeInTheDocument();
    await u.click(await screen.findByRole("button", { name: "node core" }));
    await u.click(await screen.findByRole("button", { name: "Fail package" }));
    const results = await screen.findByRole("complementary", { name: "Simulation results" });
    await waitFor(() => expect(within(results).getByText("Total potentially affected")).toBeInTheDocument());
    expect(within(results).getByText("33.33%")).toBeInTheDocument();
    expect(within(results).getByText("Max propagation depth").nextSibling).toHaveTextContent("1");
    expect(within(results).getByText(/Simulated result\. Structural only\./)).toBeInTheDocument();
    const call = calls.find((c) => c.key === "POST /api/projects/1/simulate")!;
    expect((call.body as any).failed).toEqual(["npm:core@1.0.0"]);
    expect(screen.getByTestId("graph-canvas")).toHaveAttribute("data-sim", "yes");
    expect(screen.getByRole("button", { name: "node web" })).toHaveAttribute("data-state", "directly_dependent");
    // restore removes the failure and the result disappears
    await u.click(screen.getByRole("button", { name: "Restore core@1.0.0" }));
    await waitFor(() => expect(screen.getByTestId("graph-canvas")).toHaveAttribute("data-sim", "no"));
    expect(screen.getByText(/No package failed yet/)).toBeInTheDocument();
  });

  it("loads a preset scenario's failed packages", async () => {
    mockApi({ ...base(), "POST /api/projects/1/simulate": () => sim });
    const u = userEvent.setup();
    renderApp(<Simulator />);
    const select = await screen.findByLabelText("Scenario");
    await waitFor(() => expect(within(select).getByRole("option", { name: "Preset A" })).toBeInTheDocument());
    await u.selectOptions(select, "10");
    expect(await screen.findByRole("list", { name: "Failed packages" })).toHaveTextContent("core@1.0.0");
    expect(useApp.getState().failed[1]).toEqual(["npm:core@1.0.0"]);
  });

  it("saves a named scenario through the API", async () => {
    const { calls } = mockApi({ ...base(), "POST /api/projects/1/simulate": () => ({ ...sim, scenario_id: 99 }) });
    const u = userEvent.setup();
    renderApp(<Simulator />);
    await u.click(await screen.findByRole("button", { name: "node core" }));
    await u.click(await screen.findByRole("button", { name: "Fail package" }));
    await u.type(screen.getByLabelText("Scenario name"), "My failure");
    await u.click(screen.getByRole("button", { name: /Save scenario/ }));
    await waitFor(() => expect(calls.filter((c) => c.key === "POST /api/projects/1/simulate").some((c) => (c.body as any).save === true && (c.body as any).name === "My failure")).toBe(true));
    expect(await screen.findByText(/Saved\./)).toBeInTheDocument();
  });

  it("surfaces simulation errors", async () => {
    mockApi({ ...base(), "POST /api/projects/1/simulate": () => apiError(404, "not_found", "package 'x' not found in this project") });
    useApp.setState({ failed: { 1: ["npm:core@1.0.0"] } });
    renderApp(<Simulator />, { projectId: 1 });
    useApp.setState({ failed: { 1: ["npm:core@1.0.0"] } });
    expect(await screen.findByText(/not found in this project/)).toBeInTheDocument();
  });

  it("offers playback controls for the propagation animation", async () => {
    mockApi({ ...base(), "POST /api/projects/1/simulate": () => sim });
    renderApp(<Simulator />);
    useApp.setState({ failed: { 1: ["npm:core@1.0.0"] } });
    expect(await screen.findByRole("group", { name: "Propagation playback" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Show full result" })).toBeInTheDocument();
  });
});

describe("Comparison", () => {
  const cmp = {
    same_graph: true, note: "same graph snapshot", affected_in_all: ["a"], affected_in_any: ["a", "b"], labels: { a: "a@1", b: "b@1" },
    scenarios: [0, 1].map((i) => ({
      name: i ? "Preset B" : "Preset A", failed: ["npm:core@1.0.0"], failed_labels: ["core@1.0.0"], hypothetical: false, modifications: { remove_edges: [], mitigated: [] },
      metrics: { ...sim.metrics, total_potentially_affected: i ? 5 : 2, impact_percent: i ? 50 : 20, max_depth: 1 + i }, affected_ids: ["a"], impacted_modules: [{ id: "m", label: "web@1" }],
      criticality: { max_failed_score: 80, affected_score_sum: 10, critical_affected: i }, recovery: { total_points: 3, covered: 1, uncovered: 0, level: "medium" },
      diff_vs_first: { only_in_this: i ? ["b"] : [], only_in_first: [], in_both: 1, jaccard: i ? 0.5 : 1 },
    })),
  };

  it("requires two scenarios, compares them and shows both columns", async () => {
    const { calls } = mockApi({ ...base(), "POST /api/projects/1/compare-scenarios": () => cmp });
    const u = userEvent.setup();
    renderApp(<Comparison />);
    const run = await screen.findByRole("button", { name: "Compare scenarios" });
    expect(run).toBeDisabled();
    const list = await screen.findByRole("list", { name: "Saved scenarios" });
    await u.click(await within(list).findByRole("checkbox", { name: /Preset A/ }));
    expect(run).toBeDisabled();
    await u.click(await within(list).findByRole("checkbox", { name: /Preset B/ }));
    expect(run).toBeEnabled();
    await u.click(run);
    const table = await screen.findByRole("table", { name: "Scenario comparison" });
    expect(within(table).getByText("Affected packages").closest("tr")).toHaveTextContent("2");
    expect(within(table).getByText("Affected packages").closest("tr")).toHaveTextContent("5");
    expect(within(table).getByText("Impact percentage").closest("tr")).toHaveTextContent("50%");
    expect(calls.find((c) => c.key === "POST /api/projects/1/compare-scenarios")!.body).toEqual({ scenarios: [{ scenario_id: 10 }, { scenario_id: 11 }] });
    expect(screen.getByRole("button", { name: "Export JSON" })).toBeInTheDocument();
  });

  it("shows API validation errors", async () => {
    mockApi({ ...base(), "POST /api/projects/1/compare-scenarios": () => apiError(422, "invalid_input", "edge a -> b does not exist in this project") });
    const u = userEvent.setup();
    renderApp(<Comparison />);
    const list = await screen.findByRole("list", { name: "Saved scenarios" });
    await u.click(await within(list).findByRole("checkbox", { name: /Preset A/ }));
    await u.click(await within(list).findByRole("checkbox", { name: /Preset B/ }));
    await u.click(screen.getByRole("button", { name: "Compare scenarios" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("does not exist");
  });
});

describe("Vulnerabilities", () => {
  const empty = {
    status: "not_scanned", message: "No scan has been run yet. No vulnerability data exists for this project - this is not evidence that it is free of vulnerabilities.",
    error: null, source: "OSV.dev", scanned_at: null, scan_status: null, synthetic_project: false, packages_scanned: 0, packages_skipped: 0,
    skipped_reasons: { version_unresolved: 0, unsupported_ecosystem: 0 }, failures: [], finding_count: 0, vulnerable_package_count: 0,
    severity_distribution: [], findings: [], packages: [], disclaimer: "A package with no finding is not proven safe.",
  };

  it("never claims safety before a scan", async () => {
    mockApi({ ...base(), "GET /api/projects/1/vulnerabilities": empty });
    renderApp(<Vulnerabilities />);
    expect(await screen.findByText(/not evidence that it is free of vulnerabilities/)).toBeInTheDocument();
    expect(screen.getByText("Findings").nextSibling).toHaveTextContent("—");
    expect(screen.getByRole("button", { name: "Run scan" })).toBeInTheDocument();
  });

  it("scans, shows findings with severity and expandable detail", async () => {
    const scanned = {
      ...empty, status: "complete", message: "Scan complete.", scanned_at: "2026-02-02T10:00:00Z", scan_status: "complete", packages_scanned: 3, finding_count: 1, vulnerable_package_count: 1,
      severity_distribution: [{ severity: "HIGH", count: 1 }],
      findings: [{ package_id: "npm:core@1.0.0", package: "core", version: "1.0.0", ecosystem: "npm", vuln_id: "GHSA-xxxx", aliases: ["CVE-1"], summary: "Prototype pollution", details: "Long text",
        severity: "HIGH", cvss_score: 7.5, fixed_versions: ["1.0.1"], references: ["https://example.com/a"], published: null, source: "OSV.dev", scanned_at: "2026-02-02T10:00:00Z",
        direct_dependency: false, introduced_via: ["demo", "web", "core"], dependents_exposed: 2, impact_percent: 66.67, recommendation: "Upgrade to 1.0.1 or later." }],
    };
    const { calls } = mockApi({ ...base(), "GET /api/projects/1/vulnerabilities": empty, "POST /api/projects/1/vulnerabilities/scan": () => scanned });
    const u = userEvent.setup();
    renderApp(<Vulnerabilities />);
    await u.click(await screen.findByRole("button", { name: "Run scan" }));
    const table = await screen.findByRole("table", { name: "Vulnerability findings" });
    expect(within(table).getByText("GHSA-xxxx")).toBeInTheDocument();
    expect(within(table).getByText("HIGH")).toBeInTheDocument();
    expect((calls.find((c) => c.key === "POST /api/projects/1/vulnerabilities/scan")!.body as any)).toEqual({ offline: false, force: false });
    await u.click(within(table).getByRole("button", { name: "Expand GHSA-xxxx" }));
    expect(screen.getByText("Upgrade to 1.0.1 or later.")).toBeInTheDocument();
    expect(screen.getByText("demo → web → core")).toBeInTheDocument();
  });

  it("honours offline mode and flags a failed scan as unverified", async () => {
    const failed = { ...empty, status: "offline_no_cache", message: "Offline mode and no previous scan exists. Nothing was checked - this is NOT evidence that the packages are free of vulnerabilities." };
    const { calls } = mockApi({ ...base(), "GET /api/projects/1/vulnerabilities": empty, "POST /api/projects/1/vulnerabilities/scan": () => failed });
    const u = userEvent.setup();
    renderApp(<Vulnerabilities />);
    useApp.getState().updateSettings({ offline: true });
    expect(await screen.findByText(/Offline mode is on/)).toBeInTheDocument();
    await u.click(screen.getByRole("button", { name: "Run scan" }));
    expect(await screen.findByText(/NOT evidence/)).toBeInTheDocument();
    expect((calls.find((c) => c.key === "POST /api/projects/1/vulnerabilities/scan")!.body as any).offline).toBe(true);
  });

  it("explains synthetic projects are never scanned", async () => {
    mockApi({ "GET /api/projects": [{ ...project, synthetic: true, scannable: false }], "GET /api/projects/1/vulnerabilities": { ...empty, status: "not_scanned_synthetic", message: "Synthetic project: never sent to OSV.dev.", synthetic_project: true } });
    renderApp(<Vulnerabilities />);
    expect(await screen.findByText(/never sent to OSV\.dev/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run scan" })).toBeDisabled();
  });
});

describe("Reports", () => {
  it("generates a report, lists it and links to the download", async () => {
    let list: unknown[] = [];
    const { calls } = mockApi({
      ...base(),
      "GET /api/projects/1/reports": () => list,
      "POST /api/projects/1/reports": () => { const r = { id: 5, format: "pdf", filename: "report.pdf", size: 5000, created_at: "2026-01-01T00:00:00Z" }; list = [r]; return r; },
    });
    const u = userEvent.setup();
    renderApp(<Reports />);
    expect(await screen.findByText("No reports yet")).toBeInTheDocument();
    await u.click(screen.getByRole("button", { name: /Generate PDF/ }));
    const link = await screen.findByRole("link", { name: /Download/ });
    expect(link).toHaveAttribute("href", "/api/projects/1/reports/5/download");
    expect(calls.find((c) => c.key === "POST /api/projects/1/reports")!.body).toEqual({ format: "pdf" });
  });
});

describe("Cycles and Recovery pages", () => {
  it("states clearly when there are no cycles", async () => {
    mockApi({ ...base(), "GET /api/projects/1/cycles": { has_cycles: false, cycle_count: 0, cycle_count_truncated: false, dfs_back_edge_count: 0, cycles: [], cycle_lengths: [], strongly_connected_components: [], total_scc_count: 3, packages_in_cycles: [], suggested_edges_for_review: [], stats: { nodes_processed: 4, edges_examined: 3 }, notes: [] } });
    renderApp(<Cycles />);
    expect(await screen.findByText("No circular dependencies found")).toBeInTheDocument();
  });

  it("shows the exact cycle path", async () => {
    mockApi({ ...base(), "GET /api/projects/1/cycles": {
      has_cycles: true, cycle_count: 1, cycle_count_truncated: false, dfs_back_edge_count: 1, cycle_lengths: [3], total_scc_count: 1, packages_in_cycles: ["a", "b", "c"], stats: { nodes_processed: 3, edges_examined: 3 }, notes: [],
      cycles: [{ path: ["a", "b", "c", "a"], path_labels: ["a", "b", "c", "a"], length: 3, display: "a@1 -> b@1 -> c@1 -> a@1", edges: [] }],
      strongly_connected_components: [{ size: 3, members: ["a", "b", "c"], labels: ["a@1", "b@1", "c@1"], cycle_count: 1 }],
      suggested_edges_for_review: [{ source: "c", target: "a", source_label: "c@1", target_label: "a@1", dep_type: "runtime", cycles_containing_edge: 1, dfs_back_edge: true, reason: "r" }] } });
    renderApp(<Cycles />);
    const list = await screen.findByRole("list", { name: "Detected cycles" });
    expect(within(list).getByText("a@1 -> b@1 -> c@1 -> a@1")).toBeInTheDocument();
    expect(screen.getByRole("table", { name: "Suggested edges" })).toHaveTextContent("c@1 → a@1");
  });

  it("recovery says plainly when there is no verified candidate", async () => {
    mockApi({ ...base(), "GET /api/projects/1/recovery": { coverage_note: null, dataset: { source: "x", disclaimer: "Curated mappings are guidance." }, results: [{
      failed_id: "npm:core@1.0.0", name: "core", version: "1.0.0", ecosystem: "npm", functionality: null, affected_packages: 2, direct_dependents: ["web"], in_dependency_cycle: false,
      candidates: [], verified_count: 0, best: null, message: "No curated alternatives are recorded for core (npm). No replacement can be recommended on evidence.", plan: [{ title: "Contain", detail: "Pin it." }] }] } });
    renderApp(<Recovery />);
    expect(await screen.findByText(/No replacement can be recommended on evidence/)).toBeInTheDocument();
    expect(screen.getByText("Recovery plan (for developer review)")).toBeInTheDocument();
  });

  it("recovery ranks verified candidates with evidence", async () => {
    mockApi({ ...base(), "GET /api/projects/1/recovery": { coverage_note: "1 of 3 packages have curated alternatives.", dataset: { source: "x", disclaimer: "d" }, results: [{
      failed_id: "npm:core@1.0.0", name: "core", version: "1.0.0", ecosystem: "npm", functionality: "Utility library", affected_packages: 2, direct_dependents: [], in_dependency_cycle: false, verified_count: 1, message: "1 verified-compatible candidate(s) found.", plan: [],
      best: null, candidates: [{ name: "core-es", builtin: false, label: "verified_compatible", api_compat: "drop-in", verified_mapping: true, evidence: "Same API as ES modules.", tested_range: ">=1", reasons: ["mapping verified"], already_in_project: false,
        migration_complexity: { points: 1, level: "low", rules_applied: ["API compatibility 'drop-in': 1"] }, reference: "https://www.npmjs.com/package/core-es" }] }] } });
    renderApp(<Recovery />);
    const table = await screen.findByRole("table", { name: "Candidates for core" });
    expect(within(table).getByText("Verified compatible")).toBeInTheDocument();
    expect(within(table).getByText("Same API as ES modules.")).toBeInTheDocument();
    expect(within(table).getByText("low")).toBeInTheDocument();
  });
});
