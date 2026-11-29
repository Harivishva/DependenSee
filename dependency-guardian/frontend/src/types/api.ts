export type DepType = "runtime" | "build" | "peer" | "optional" | "dev";
export type NodeKind = "application" | "module" | "package";
export type Category =
  | "initially_failed"
  | "directly_dependent"
  | "indirectly_affected"
  | "potentially_affected"
  | "requires_runtime_verification";

export interface Project {
  id: number;
  name: string;
  source_type: "upload" | "sample";
  sample_key: string | null;
  description: string;
  ecosystems: string[];
  root_key: string;
  synthetic: boolean;
  scannable: boolean;
  warnings: string[];
  sources: string[];
  package_count: number;
  edge_count: number;
  created_at: string | null;
}

export interface Sample {
  key: string;
  title: string;
  description: string;
  synthetic: boolean;
  scannable: boolean;
  files: string[];
  scenario_count: number;
}

export interface GraphNodeData {
  id: string;
  name: string;
  version: string | null;
  ecosystem: string;
  kind: NodeKind;
  resolution: string;
  constraint: string | null;
  depth: number | null;
  direct: boolean;
  criticality: number;
  critical: boolean;
  in_cycle: boolean;
  isolated: boolean;
  vulnerability_count: number;
}

export interface GraphEdgeData {
  source: string;
  target: string;
  dep_type: DepType;
  relation: string;
  constraint: string | null;
}

export interface GraphData {
  project_id: number;
  root: string;
  nodes: GraphNodeData[];
  edges: GraphEdgeData[];
  convention: string;
}

export interface Statistics {
  total_packages: number;
  total_nodes: number;
  total_edges: number;
  direct_dependencies: number;
  transitive_dependencies: number;
  unreachable_packages: number;
  max_depth: number;
  average_depth: number;
  depth_distribution: { depth: number; count: number }[];
  ecosystem_distribution: { ecosystem: string; count: number }[];
  edge_type_distribution: { type: string; count: number }[];
  relation_distribution: { relation: string; count: number }[];
  resolution_distribution: { resolution: string; count: number }[];
  density: number;
  isolated_packages: { id: string; name: string; version: string | null }[];
  connected_components: number;
  cycle_count: number;
  cyclic_component_count: number;
  packages_in_cycles: number;
  is_acyclic: boolean;
  max_dependents: number;
  max_dependencies: number;
  average_dependencies: number;
}

export interface CriticalityRow {
  id: string;
  rank: number;
  name: string;
  version: string | null;
  ecosystem: string;
  depth: number | null;
  direct_dependents: number;
  transitive_dependents: number;
  transitive_dependencies: number;
  modules_affected: number;
  structural_raw: number;
  score: number;
  impact_percent: number;
  critical: boolean;
  articulation_point: boolean;
  shared: boolean;
  single_point_of_failure: boolean;
  hotspot: boolean;
  high_impact: boolean;
  used_by_application: boolean;
  components: { direct: number; transitive: number; modules: number; structural: number };
}

export interface Criticality {
  config: { w_direct: number; w_transitive: number; w_modules: number; w_structural: number; threshold: number };
  formula: { score: string; scaling: string; metrics: Record<string, string>; disclaimer: string };
  total_packages: number;
  ranking: CriticalityRow[];
  top: CriticalityRow[];
  critical_ids: string[];
  single_points_of_failure: CriticalityRow[];
  high_impact: CriticalityRow[];
  shared_dependencies: CriticalityRow[];
  hotspots: CriticalityRow[];
  articulation_note: string;
}

export interface CycleItem {
  path: string[];
  path_labels: string[];
  length: number;
  display: string;
  edges: { source: string; target: string; dep_type: DepType }[];
}

export interface CycleReport {
  has_cycles: boolean;
  cycle_count: number;
  cycle_count_truncated: boolean;
  dfs_back_edge_count: number;
  cycles: CycleItem[];
  cycle_lengths: number[];
  strongly_connected_components: { size: number; members: string[]; labels: string[]; cycle_count: number }[];
  total_scc_count: number;
  packages_in_cycles: string[];
  suggested_edges_for_review: {
    source: string;
    target: string;
    source_label: string;
    target_label: string;
    dep_type: DepType;
    cycles_containing_edge: number;
    dfs_back_edge: boolean;
    reason: string;
  }[];
  stats: { nodes_processed: number; edges_examined: number };
  notes: string[];
}

export interface SimNode {
  category: Category;
  depth: number;
  order: number;
  via: string | null;
  edge_type: DepType | null;
  path: string[];
  kind: NodeKind;
}

export interface SimMetrics {
  total_packages: number;
  initially_failed: number;
  directly_affected: number;
  indirectly_affected: number;
  total_potentially_affected: number;
  impact_percent: number;
  max_depth: number;
  affected_paths: number;
  affected_edges: number;
  critical_affected: number;
  entry_modules_affected: number;
  category_counts: Record<Category, number>;
  application_affected: boolean;
  application_category: Category | "unaffected";
  confirmed_runtime_failures: number;
}

export interface SimResult {
  failed: string[];
  nodes: Record<string, SimNode>;
  sequence: { order: number; id: string; category: Category; depth: number; via: string | null; edge_type: DepType | null; kind: NodeKind }[];
  metrics: SimMetrics;
  causal_edges: { source: string; target: string; dep_type: DepType }[];
  components_affected: string[];
  critical_affected_ids: string[];
  failed_info: { id: string; label: string; criticality: number | null; mitigated: boolean }[];
  timeline: { step: number; packages: string[]; labels: string[] }[];
  labels: Record<string, string>;
  scenario: { name: string; failed_keys: string[]; modifications: { remove_edges: string[][]; mitigated: string[] } };
  hypothetical: boolean;
  metric_definitions: Record<string, string>;
  note: string;
  scenario_id?: number;
  result_id?: number;
  stats: { nodes_processed: number; edges_examined: number };
}

export interface Scenario {
  id: number;
  project_id: number;
  name: string;
  failed_keys: string[];
  modifications: { remove_edges?: string[][]; mitigated?: string[] };
  is_preset: boolean;
  created_at: string | null;
}

export interface CompareRun {
  name: string;
  failed: string[];
  failed_labels: string[];
  hypothetical: boolean;
  modifications: { remove_edges: string[][]; mitigated: string[] };
  metrics: SimMetrics;
  affected_ids: string[];
  impacted_modules: { id: string; label: string }[];
  criticality: { max_failed_score: number; affected_score_sum: number; critical_affected: number };
  recovery: { total_points: number; covered: number; uncovered: number; level: string };
  diff_vs_first: { only_in_this: string[]; only_in_first: string[]; in_both: number; jaccard: number };
  modified_graph?: { critical_count: number; original_critical_count: number; max_score: number; original_max_score: number; edges_removed: string[][] };
}

export interface CompareResult {
  scenarios: CompareRun[];
  affected_in_all: string[];
  affected_in_any: string[];
  labels: Record<string, string>;
  same_graph: boolean;
  note: string;
}

export interface Finding {
  package_id: string;
  package: string;
  version: string | null;
  ecosystem: string;
  vuln_id: string;
  aliases: string[];
  summary: string;
  details: string;
  severity: "CRITICAL" | "HIGH" | "MEDIUM" | "LOW" | "UNKNOWN";
  cvss_score: number | null;
  fixed_versions: string[];
  references: string[];
  published: string | null;
  source: string;
  scanned_at: string | null;
  direct_dependency: boolean;
  introduced_via: string[];
  dependents_exposed: number;
  impact_percent: number;
  recommendation: string | null;
}

export interface VulnReport {
  status: string;
  message: string;
  error: string | null;
  source: string;
  scanned_at: string | null;
  scan_status: string | null;
  synthetic_project: boolean;
  packages_scanned: number;
  packages_skipped: number;
  skipped_reasons: { version_unresolved: number; unsupported_ecosystem: number };
  failures: string[];
  finding_count: number;
  vulnerable_package_count: number;
  severity_distribution: { severity: string; count: number }[];
  findings: Finding[];
  packages: { package_id: string; package: string; version: string | null; count: number; worst_severity: string }[];
  disclaimer: string;
}

export interface RecoveryCandidate {
  name: string;
  builtin: boolean;
  label: "verified_compatible" | "potential_alternative" | "compatibility_unknown" | "incompatible";
  api_compat: string;
  verified_mapping: boolean;
  evidence: string;
  tested_range: string | null;
  reasons: string[];
  already_in_project: boolean;
  migration_complexity: { points: number; level: "low" | "medium" | "high"; rules_applied: string[] };
  reference: string | null;
}

export interface RecoveryResult {
  failed_id: string;
  name: string;
  version: string | null;
  ecosystem: string;
  functionality: string | null;
  affected_packages: number;
  direct_dependents: string[];
  in_dependency_cycle: boolean;
  candidates: RecoveryCandidate[];
  verified_count: number;
  best: RecoveryCandidate | null;
  message: string;
  plan: { title: string; detail: string }[];
}

export interface RecoveryReport {
  results: RecoveryResult[];
  coverage_note: string | null;
  dataset: { source: string; disclaimer: string };
}

export interface PackageDetail {
  id: string;
  name: string;
  version: string | null;
  ecosystem: string;
  kind: NodeKind;
  resolution: string;
  constraint: string | null;
  depth: number | null;
  direct_dependencies: (PackageBrief & { dep_type: DepType; relation: string })[];
  direct_dependents: (PackageBrief & { dep_type: DepType; relation: string })[];
  transitive_dependents_count: number;
  transitive_dependencies_count: number;
  criticality: CriticalityRow | null;
  shortest_path_from_root: string[] | null;
  cheapest_path_from_root: string[] | null;
  vulnerabilities: { vuln_id: string; severity: string; summary: string; fixed_versions: string[]; scanned_at: string | null }[];
}

export interface PackageBrief {
  id: string;
  name: string;
  version: string | null;
  ecosystem: string;
  kind: NodeKind;
  resolution: string;
  depth: number | null;
}

export interface HistoryEvent {
  id: number;
  kind: string;
  summary: string;
  details: Record<string, unknown>;
  created_at: string | null;
}

export interface Overview {
  statistics: Statistics;
  critical_count: number;
  top_critical: CriticalityRow[];
  vulnerabilities: {
    status: string;
    scanned_at: string | null;
    finding_count: number;
    vulnerable_package_count: number;
    severity_distribution: { severity: string; count: number }[];
    packages_scanned: number;
    packages_skipped: number;
    synthetic_project: boolean;
  };
  simulations: { id: number; summary: string; created_at: string | null; impact_percent: number; affected: number; failed: string[]; scenario_id: number }[];
  last_simulation_affected: number | null;
  history: HistoryEvent[];
}

export interface ReportMeta {
  id: number;
  format: "json" | "pdf";
  filename: string;
  size: number;
  created_at: string | null;
}

export interface BenchmarkCatalog {
  suites: { id: string; title: string; input: string; algorithms: { id: string; label: string; time: string; space: string; growth: string }[] }[];
  limits: Record<string, number>;
  patterns: string[];
  note: string;
}

export interface BenchmarkRow {
  algorithm: string;
  label: string;
  size: number;
  time_complexity: string;
  space_complexity: string;
  skipped?: string;
  nodes?: number;
  edges?: number;
  input_size?: number;
  runs?: number;
  min_ms?: number;
  median_ms?: number;
  mean_ms?: number;
  max_ms?: number;
  stdev_ms?: number;
  peak_memory_kb?: number | null;
  operations?: Record<string, number>;
  growth?: { from_size: number; measured_ratio: number; predicted_ratio: number };
}

export interface BenchmarkResult {
  suite: string;
  seed: number;
  repeats: number;
  sizes: number[];
  truncated: boolean;
  elapsed_seconds: number;
  rows: BenchmarkRow[];
  notes: string[];
}

export interface PathsResult {
  source: string;
  target: string;
  shortest_hop_path: string[] | null;
  cheapest_path: string[] | null;
  cheapest_cost: number | null;
  cost_model: string;
  reachable: boolean;
}
