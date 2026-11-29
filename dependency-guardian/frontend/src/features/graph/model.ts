import type { DepType, GraphData, GraphEdgeData, GraphNodeData } from "../../types/api";

export interface GraphFilter {
  types: Set<DepType>;
  ecosystems: Set<string> | null; // null = all
  hideDev: boolean;
  /** when set, only these node ids (plus the application root) are shown */
  subset?: Set<string> | null;
  query?: string;
}

export const ALL_TYPES: DepType[] = ["runtime", "build", "peer", "optional", "dev"];

export const defaultFilter = (): GraphFilter => ({ types: new Set(ALL_TYPES), ecosystems: null, hideDev: false, subset: null, query: "" });

export interface FilteredGraph {
  nodes: GraphNodeData[];
  edges: GraphEdgeData[];
}

export const edgeKey = (s: string, t: string) => `${s}>${t}`;

/** Apply type / ecosystem / subset filters. Nodes that lose all visible edges stay visible unless filtered by ecosystem/subset. */
export function filterGraph(graph: GraphData, f: GraphFilter): FilteredGraph {
  const typeOk = (t: DepType) => f.types.has(t) && !(f.hideDev && t === "dev");
  const nodeOk = (n: GraphNodeData) => {
    if (n.kind !== "package") return !f.subset || f.subset.has(n.id) || n.id === graph.root;
    if (f.ecosystems && !f.ecosystems.has(n.ecosystem)) return false;
    if (f.subset && !f.subset.has(n.id)) return false;
    return true;
  };
  const nodes = graph.nodes.filter(nodeOk);
  const ids = new Set(nodes.map((n) => n.id));
  const edges = graph.edges.filter((e) => typeOk(e.dep_type) && ids.has(e.source) && ids.has(e.target));
  return { nodes, edges };
}

/** Column layout by dependency depth (hop distance from the application). Unreachable packages go last. */
export function depthPositions(nodes: GraphNodeData[], dx = 170, dy = 34): Record<string, { x: number; y: number }> {
  const cols = new Map<number, GraphNodeData[]>();
  let maxDepth = 0;
  for (const n of nodes) if (n.depth !== null) maxDepth = Math.max(maxDepth, n.depth);
  for (const n of nodes) {
    const d = n.depth ?? maxDepth + 1;
    if (!cols.has(d)) cols.set(d, []);
    cols.get(d)!.push(n);
  }
  const pos: Record<string, { x: number; y: number }> = {};
  for (const [d, list] of cols) {
    list.sort((a, b) => a.name.localeCompare(b.name));
    list.forEach((n, i) => {
      pos[n.id] = { x: d * dx, y: (i - (list.length - 1) / 2) * dy };
    });
  }
  return pos;
}

export function neighborhood(graph: GraphData, id: string, hops = 1, direction: "both" | "out" | "in" = "both"): Set<string> {
  const out = new Map<string, string[]>();
  const inn = new Map<string, string[]>();
  for (const e of graph.edges) {
    (out.get(e.source) ?? out.set(e.source, []).get(e.source)!).push(e.target);
    (inn.get(e.target) ?? inn.set(e.target, []).get(e.target)!).push(e.source);
  }
  const seen = new Set<string>([id]);
  let frontier = [id];
  for (let h = 0; h < hops; h++) {
    const next: string[] = [];
    for (const u of frontier) {
      const adj = [...(direction !== "in" ? out.get(u) ?? [] : []), ...(direction !== "out" ? inn.get(u) ?? [] : [])];
      for (const v of adj) if (!seen.has(v)) { seen.add(v); next.push(v); }
    }
    frontier = next;
  }
  return seen;
}

/** Display helper: transitive closure in one direction ("dependents" follows edges backwards). Analysis is done server-side. */
export function closure(graph: GraphData, id: string, dir: "dependents" | "dependencies"): { nodes: Set<string>; edges: Set<string> } {
  const adj = new Map<string, GraphEdgeData[]>();
  for (const e of graph.edges) {
    const from = dir === "dependents" ? e.target : e.source;
    (adj.get(from) ?? adj.set(from, []).get(from)!).push(e);
  }
  const nodes = new Set<string>([id]);
  const edges = new Set<string>();
  const stack = [id];
  while (stack.length) {
    const u = stack.pop()!;
    for (const e of adj.get(u) ?? []) {
      edges.add(edgeKey(e.source, e.target));
      const v = dir === "dependents" ? e.source : e.target;
      if (!nodes.has(v)) { nodes.add(v); stack.push(v); }
    }
  }
  return { nodes, edges };
}

export function pathHighlight(path: string[] | null | undefined): { nodes: Set<string>; edges: Set<string> } {
  const nodes = new Set<string>(path ?? []);
  const edges = new Set<string>();
  for (let i = 0; path && i < path.length - 1; i++) edges.add(edgeKey(path[i], path[i + 1]));
  return { nodes, edges };
}

export function shortLabel(n: { name: string; version: string | null }, max = 26): string {
  const s = n.name;
  return s.length > max ? `${s.slice(0, max - 1)}…` : s;
}
