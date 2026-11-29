import type {
  BenchmarkCatalog, BenchmarkResult, CompareResult, Criticality, CycleReport, GraphData, HistoryEvent, Overview,
  PackageDetail, PathsResult, Project, RecoveryReport, ReportMeta, Sample, Scenario, SimResult, Statistics, VulnReport,
} from "../types/api";

export class ApiError extends Error {
  status: number;
  code: string;
  details: unknown;
  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, {
      ...init,
      headers: init.body && !(init.body instanceof FormData) ? { "Content-Type": "application/json", ...init.headers } : init.headers,
    });
  } catch {
    throw new ApiError(0, "network", "Cannot reach the DependenSee API. Is the backend running?");
  }
  if (res.status === 204) return undefined as T;
  const text = await res.text();
  let body: any = null;
  try {
    body = text ? JSON.parse(text) : null;
  } catch {
    /* non-JSON error body */
  }
  if (!res.ok) {
    const err = body?.error;
    throw new ApiError(res.status, err?.code ?? "http_error", err?.message ?? `Request failed (${res.status})`, err?.details);
  }
  return body as T;
}

const json = (method: string, body?: unknown): RequestInit => ({ method, body: body === undefined ? undefined : JSON.stringify(body) });
const qs = (params: Record<string, string | number | boolean | undefined | string[]>): string => {
  const u = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined) continue;
    if (Array.isArray(v)) v.forEach((x) => u.append(k, x));
    else u.set(k, String(v));
  }
  const s = u.toString();
  return s ? `?${s}` : "";
};

export interface Weights { w_direct: number; w_transitive: number; w_modules: number; w_structural: number; threshold: number }
export interface Modifications { remove_edges: string[][]; mitigated: string[] }

export const api = {
  health: () => request<{ status: string; version: string; offline_mode_default: boolean }>("/api/health"),
  samples: () => request<Sample[]>("/api/samples"),
  loadSample: (key: string) => request<Project>(`/api/samples/${encodeURIComponent(key)}/load`, json("POST")),
  projects: () => request<Project[]>("/api/projects"),
  project: (id: number) => request<Project>(`/api/projects/${id}`),
  deleteProject: (id: number) => request<void>(`/api/projects/${id}`, json("DELETE")),
  upload: (files: File[], name: string) => {
    const form = new FormData();
    files.forEach((f) => form.append("files", f));
    if (name.trim()) form.append("name", name.trim());
    return request<Project>("/api/projects/upload", { method: "POST", body: form });
  },
  graph: (id: number) => request<GraphData>(`/api/projects/${id}/graph`),
  statistics: (id: number) => request<Statistics>(`/api/projects/${id}/statistics`),
  overview: (id: number) => request<Overview>(`/api/projects/${id}/overview`),
  history: (id: number) => request<HistoryEvent[]>(`/api/projects/${id}/history`),
  search: (id: number, q: string) => request<{ id: string; name: string; version: string | null; ecosystem: string }[]>(`/api/projects/${id}/search${qs({ q })}`),
  pkg: (id: number, ref: string) => request<PackageDetail>(`/api/projects/${id}/package${qs({ ref })}`),
  paths: (id: number, target: string, source?: string) => request<PathsResult>(`/api/projects/${id}/paths${qs({ target, source })}`),
  cycles: (id: number) => request<CycleReport>(`/api/projects/${id}/cycles`),
  criticality: (id: number, w?: Weights) => request<Criticality>(`/api/projects/${id}/criticality${qs(w ? { ...w } : {})}`),
  simulate: (id: number, body: { failed: string[]; name?: string; save?: boolean; scenario_id?: number; modifications?: Modifications }) =>
    request<SimResult>(`/api/projects/${id}/simulate`, json("POST", body)),
  scenarios: (id: number) => request<Scenario[]>(`/api/projects/${id}/scenarios`),
  createScenario: (id: number, body: { name: string; failed: string[]; modifications?: Modifications }) =>
    request<Scenario>(`/api/projects/${id}/scenarios`, json("POST", body)),
  duplicateScenario: (id: number, sid: number) => request<Scenario>(`/api/projects/${id}/scenarios/${sid}/duplicate`, json("POST")),
  deleteScenario: (id: number, sid: number) => request<void>(`/api/projects/${id}/scenarios/${sid}`, json("DELETE")),
  compare: (id: number, scenarios: { scenario_id?: number; name?: string; failed?: string[]; modifications?: Modifications }[]) =>
    request<CompareResult>(`/api/projects/${id}/compare-scenarios`, json("POST", { scenarios })),
  vulnerabilities: (id: number) => request<VulnReport>(`/api/projects/${id}/vulnerabilities`),
  scan: (id: number, offline: boolean, force: boolean) =>
    request<VulnReport>(`/api/projects/${id}/vulnerabilities/scan`, json("POST", { offline, force })),
  recovery: (id: number, failed?: string[]) => request<RecoveryReport>(`/api/projects/${id}/recovery${qs({ failed })}`),
  reports: (id: number) => request<ReportMeta[]>(`/api/projects/${id}/reports`),
  createReport: (id: number, format: "json" | "pdf") => request<ReportMeta>(`/api/projects/${id}/reports`, json("POST", { format })),
  reportUrl: (id: number, rid: number) => `/api/projects/${id}/reports/${rid}/download`,
  benchmarkCatalog: () => request<BenchmarkCatalog>("/api/algorithms/benchmarks"),
  runBenchmark: (body: Record<string, unknown>) => request<BenchmarkResult>("/api/algorithms/benchmarks/run", json("POST", body)),
};
