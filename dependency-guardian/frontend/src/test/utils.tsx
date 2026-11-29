import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { ReactElement } from "react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { DEFAULT_SETTINGS, useApp } from "../stores/appStore";
import type { GraphData, Project } from "../types/api";

export const project: Project = {
  id: 1, name: "Demo project", source_type: "sample", sample_key: "demo", description: "", ecosystems: ["npm"], root_key: "app:demo",
  synthetic: false, scannable: true, warnings: [], sources: ["package.json"], package_count: 4, edge_count: 4, created_at: "2026-01-01T00:00:00Z",
};

const node = (id: string, name: string, extra: Record<string, unknown> = {}) => ({
  id, name, version: "1.0.0", ecosystem: "npm", kind: "package", resolution: "resolved", constraint: null, depth: 1, direct: true,
  criticality: 10, critical: false, in_cycle: false, isolated: false, vulnerability_count: 0, ...extra,
});

export const graph: GraphData = {
  project_id: 1, root: "app:demo", convention: "source -> target means: source depends on target",
  nodes: [
    node("app:demo", "demo", { kind: "application", version: "1.0.0", depth: 0, direct: false }),
    node("npm:web@1.0.0", "web"), node("npm:core@1.0.0", "core", { depth: 2, direct: false, criticality: 80, critical: true }),
    node("npm:util@1.0.0", "util", { depth: 3, direct: false }),
  ] as GraphData["nodes"],
  edges: [
    { source: "app:demo", target: "npm:web@1.0.0", dep_type: "runtime", relation: "declared", constraint: null },
    { source: "npm:web@1.0.0", target: "npm:core@1.0.0", dep_type: "runtime", relation: "resolved", constraint: null },
    { source: "npm:core@1.0.0", target: "npm:util@1.0.0", dep_type: "dev", relation: "resolved", constraint: null },
  ],
};

type Handler = unknown | ((init: RequestInit | undefined, url: URL) => unknown);

/** Route-based fetch mock: keys are "METHOD /path". Values may be functions. Unmatched routes fail loudly. */
export function mockApi(routes: Record<string, Handler>) {
  const calls: { key: string; body: unknown }[] = [];
  const fn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(String(input), "http://localhost");
    const key = `${(init?.method ?? "GET").toUpperCase()} ${url.pathname}`;
    let body: unknown = init?.body;
    if (typeof body === "string") { try { body = JSON.parse(body); } catch { /* keep raw */ } }
    calls.push({ key, body });
    if (!(key in routes)) return new Response(JSON.stringify({ error: { code: "not_found", message: `unmocked ${key}` } }), { status: 404 });
    const h = routes[key];
    const value = typeof h === "function" ? (h as (i: RequestInit | undefined, u: URL) => unknown)(init, url) : h;
    if (value instanceof Response) return value;
    return new Response(value === undefined ? null : JSON.stringify(value), { status: value === undefined ? 204 : 200, headers: { "Content-Type": "application/json" } });
  });
  vi.stubGlobal("fetch", fn);
  return { fn, calls };
}

export function apiError(status: number, code: string, message: string) {
  return new Response(JSON.stringify({ error: { code, message, details: null } }), { status, headers: { "Content-Type": "application/json" } });
}

export function renderApp(ui: ReactElement, { route = "/", projectId = 1 as number | null } = {}) {
  useApp.setState({ projectId, selected: {}, failed: {}, settings: DEFAULT_SETTINGS });
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: 0 } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[route]}>{ui}</MemoryRouter>
    </QueryClientProvider>,
  );
}
