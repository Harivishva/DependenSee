import { describe, expect, it } from "vitest";
import { graph } from "../../test/utils";
import { ALL_TYPES, closure, defaultFilter, depthPositions, edgeKey, filterGraph, neighborhood, pathHighlight, shortLabel } from "./model";

describe("graph model helpers", () => {
  it("keeps everything with the default filter", () => {
    const f = filterGraph(graph, defaultFilter());
    expect(f.nodes).toHaveLength(4);
    expect(f.edges).toHaveLength(3);
  });

  it("filters edges by dependency type", () => {
    const filter = defaultFilter();
    filter.types.delete("dev");
    const f = filterGraph(graph, filter);
    expect(f.edges.map((e) => e.dep_type)).not.toContain("dev");
    expect(f.edges).toHaveLength(2);
    expect(f.nodes).toHaveLength(4); // packages stay visible even if their edge is hidden
  });

  it("hideDev hides development edges", () => {
    expect(filterGraph(graph, { ...defaultFilter(), hideDev: true }).edges).toHaveLength(2);
  });

  it("filters packages by ecosystem but never drops the application root", () => {
    const f = filterGraph(graph, { ...defaultFilter(), ecosystems: new Set(["pypi"]) });
    expect(f.nodes.map((n) => n.id)).toEqual(["app:demo"]);
    expect(f.edges).toHaveLength(0);
  });

  it("restricts to a subset plus the root", () => {
    const f = filterGraph(graph, { ...defaultFilter(), subset: new Set(["npm:web@1.0.0"]) });
    expect(f.nodes.map((n) => n.id).sort()).toEqual(["app:demo", "npm:web@1.0.0"]);
    expect(f.edges).toEqual([expect.objectContaining({ source: "app:demo", target: "npm:web@1.0.0" })]);
  });

  it("lists all five dependency types", () => {
    expect(ALL_TYPES).toEqual(["runtime", "build", "peer", "optional", "dev"]);
  });

  it("places nodes in columns by depth with unreachable nodes last", () => {
    const nodes = [...graph.nodes, { ...graph.nodes[1], id: "x", name: "orphan", depth: null }];
    const pos = depthPositions(nodes as typeof graph.nodes);
    expect(pos["app:demo"].x).toBe(0);
    expect(pos["npm:web@1.0.0"].x).toBeLessThan(pos["npm:core@1.0.0"].x);
    expect(pos["x"].x).toBeGreaterThan(pos["npm:util@1.0.0"].x);
  });

  it("computes neighbourhoods in both directions", () => {
    expect([...neighborhood(graph, "npm:web@1.0.0", 1)].sort()).toEqual(["app:demo", "npm:core@1.0.0", "npm:web@1.0.0"]);
    expect([...neighborhood(graph, "npm:web@1.0.0", 1, "out")].sort()).toEqual(["npm:core@1.0.0", "npm:web@1.0.0"]);
    expect(neighborhood(graph, "npm:web@1.0.0", 2).size).toBe(4);
  });

  it("highlights dependents by walking edges backwards", () => {
    const c = closure(graph, "npm:core@1.0.0", "dependents");
    expect([...c.nodes].sort()).toEqual(["app:demo", "npm:core@1.0.0", "npm:web@1.0.0"]);
    expect(c.edges.has(edgeKey("npm:web@1.0.0", "npm:core@1.0.0"))).toBe(true);
    expect(c.edges.has(edgeKey("npm:core@1.0.0", "npm:util@1.0.0"))).toBe(false);
  });

  it("highlights dependencies by walking edges forwards", () => {
    expect([...closure(graph, "npm:web@1.0.0", "dependencies").nodes].sort()).toEqual(["npm:core@1.0.0", "npm:util@1.0.0", "npm:web@1.0.0"]);
  });

  it("builds a path highlight", () => {
    const h = pathHighlight(["a", "b", "c"]);
    expect([...h.nodes]).toEqual(["a", "b", "c"]);
    expect([...h.edges]).toEqual(["a>b", "b>c"]);
    expect(pathHighlight(null).nodes.size).toBe(0);
  });

  it("truncates long labels", () => {
    expect(shortLabel({ name: "a".repeat(40), version: null }, 10)).toBe("aaaaaaaaa…");
    expect(shortLabel({ name: "short", version: "1" })).toBe("short");
  });
});
