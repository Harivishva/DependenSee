import cytoscape, { Core, ElementDefinition, StylesheetJson } from "cytoscape";
import { forwardRef, useEffect, useImperativeHandle, useMemo, useRef } from "react";
import type { GraphData, SimResult } from "../../types/api";
import type { LayoutName } from "../../stores/appStore";
import { depthPositions, edgeKey, filterGraph, GraphFilter, shortLabel } from "./model";

export type ColorBy = "none" | "criticality" | "vulnerabilities" | "cycles";

export interface GraphCanvasHandle {
  fit: () => void;
  zoom: (factor: number) => void;
  focus: (id: string) => void;
  nodeCount: () => number;
}

interface Props {
  graph: GraphData;
  layout: LayoutName;
  filter: GraphFilter;
  selectedId?: string | null;
  onSelect?: (id: string | null) => void;
  colorBy?: ColorBy;
  sim?: SimResult | null;
  /** nodes with simulation depth <= playhead show their result (animation); Infinity = all */
  playhead?: number;
  highlightNodes?: Set<string> | null;
  highlightEdges?: Set<string> | null;
  /** nodes matching a text query are emphasised */
  query?: string;
  label?: string;
}

const C = {
  bg: "#15181d", node: "#2b323c", nodeBorder: "#566170", text: "#c9d0da", edge: "#3b4450", edgeDim: "#2a313a",
  fail: "#e5484d", direct: "#f5a524", indirect: "#c98a2e", potential: "#8f98a6", verify: "#6f8fbf", sel: "#4c8dff",
  hl: "#79a6ff", cyc: "#e5484d", vuln: "#e5484d", crit: "#f5a524",
};

const stylesheet = (large: boolean): StylesheetJson => [
  { selector: "node", style: {
      "background-color": C.node, "border-width": 1, "border-color": C.nodeBorder, width: "data(size)", height: "data(size)",
      label: "data(label)", color: C.text, "font-size": 9, "font-family": "IBM Plex Mono, monospace", "text-valign": "bottom",
      "text-margin-y": 3, "min-zoomed-font-size": large ? 10 : 6, "text-outline-width": 2, "text-outline-color": C.bg,
      "transition-property": "background-color, border-color, opacity, border-width", "transition-duration": 180,
    } },
  { selector: 'node[kind = "application"]', style: { shape: "round-rectangle", "background-color": "#e8ecf2", "border-color": "#e8ecf2", color: "#e8ecf2", "font-size": 10, "min-zoomed-font-size": 0 } },
  { selector: 'node[kind = "module"]', style: { shape: "round-rectangle", "background-color": "#3a4350", "border-color": "#8d97a5", "min-zoomed-font-size": 0 } },
  { selector: "edge", style: {
      width: 1, "line-color": C.edge, "target-arrow-color": C.edge, "target-arrow-shape": large ? "none" : "triangle", "arrow-scale": 0.6,
      "curve-style": large ? "haystack" : "bezier", opacity: 0.85,
      "transition-property": "line-color, target-arrow-color, opacity, width", "transition-duration": 180,
    } },
  { selector: 'edge[dep = "dev"]', style: { "line-style": "dashed", "line-dash-pattern": [5, 3] } },
  { selector: 'edge[dep = "optional"]', style: { "line-style": "dotted" } },
  { selector: 'edge[dep = "peer"]', style: { "line-style": "dashed", "line-dash-pattern": [2, 3] } },
  { selector: 'edge[dep = "build"]', style: { width: 0.8, "line-color": "#4a5461", "target-arrow-color": "#4a5461" } },
  // colour-by modes
  { selector: "node.crit", style: { "border-color": C.crit, "border-width": 2 } },
  { selector: "node.vuln", style: { "border-color": C.vuln, "border-width": 2 } },
  { selector: "node.cyc", style: { "border-color": C.cyc, "border-width": 2, "border-style": "double" } },
  // simulation results
  { selector: "node.failed", style: { "background-color": C.fail, "border-color": "#ffb4b6", "border-width": 2, color: "#ffd5d6", "min-zoomed-font-size": 0 } },
  { selector: "node.direct", style: { "background-color": C.direct, "border-color": "#ffe0a3", "border-width": 2, color: "#ffe9c2" } },
  { selector: "node.indirect", style: { "background-color": "#4a3a1f", "border-color": C.indirect, "border-width": 2.5, color: "#e8cf9f" } },
  { selector: "node.potential", style: { "background-color": "#2f3640", "border-color": C.potential, "border-width": 2, "border-style": "dashed" } },
  { selector: "node.verify", style: { "background-color": "#2a3547", "border-color": C.verify, "border-width": 2, "border-style": "dotted" } },
  { selector: "node.unaffected", style: { opacity: 0.38 } },
  { selector: "edge.unaffected", style: { opacity: 0.18 } },
  { selector: "edge.causal", style: { "line-color": C.fail, "target-arrow-color": C.fail, width: 2, opacity: 1 } },
  { selector: "edge.causal-weak", style: { "line-color": C.direct, "target-arrow-color": C.direct, width: 1.6, opacity: 1 } },
  // emphasis / selection
  { selector: "node.hl", style: { "border-color": C.hl, "border-width": 2.5, opacity: 1 } },
  { selector: "edge.hl", style: { "line-color": C.hl, "target-arrow-color": C.hl, width: 2, opacity: 1 } },
  { selector: "node.faded", style: { opacity: 0.22 } },
  { selector: "edge.faded", style: { opacity: 0.1 } },
  { selector: "node.match", style: { "border-color": C.sel, "border-width": 3, opacity: 1 } },
  { selector: "node:selected", style: { "border-color": C.sel, "border-width": 3.5, "overlay-color": C.sel, "overlay-opacity": 0.12, "overlay-padding": 5 } },
  { selector: "node.hover", style: { "z-index": 10, "text-background-color": C.bg, "text-background-opacity": 1, "text-background-padding": "2", "min-zoomed-font-size": 0 } },
];

function elementsFor(graph: GraphData, filter: GraphFilter): ElementDefinition[] {
  const { nodes, edges } = filterGraph(graph, filter);
  const small = nodes.length <= 80;
  const els: ElementDefinition[] = nodes.map((n) => ({
    group: "nodes",
    data: {
      id: n.id, label: n.kind === "package" ? (small ? shortLabel(n) : shortLabel(n, 18)) : n.name, kind: n.kind,
      size: n.kind === "application" ? 24 : n.kind === "module" ? 18 : 11 + n.criticality * 0.13,
      crit: n.critical, vuln: n.vulnerability_count > 0, cyc: n.in_cycle,
    },
  }));
  for (const e of edges) {
    els.push({ group: "edges", data: { id: edgeKey(e.source, e.target), source: e.source, target: e.target, dep: e.dep_type } });
  }
  return els;
}

function runLayout(cy: Core, layout: LayoutName, graph: GraphData, filter: GraphFilter, fit = true) {
  const n = cy.nodes().length;
  const common = { animate: false, fit, padding: 28 };
  if (layout === "depth") {
    const pos = depthPositions(filterGraph(graph, filter).nodes);
    cy.layout({ name: "preset", positions: (node: any) => pos[node.id()] ?? { x: 0, y: 0 }, ...common } as any).run();
  } else if (layout === "force") {
    // cose costs ~O(n^2) per iteration (measured ~150 ms/iteration at 1,000 nodes), so large graphs are seeded
    // with the hierarchical layout and relaxed for only a few iterations to keep the UI responsive.
    const seeded = n > 150;
    if (seeded) cy.layout({ name: "breadthfirst", animate: false, fit: false, directed: true, roots: [graph.root], spacingFactor: 0.75 } as any).run();
    cy.layout({ name: "cose", ...common, numIter: n > 400 ? 10 : n > 150 ? 50 : 700, nodeRepulsion: () => 9000, idealEdgeLength: () => 55,
      randomize: !seeded, componentSpacing: 60, gravity: 0.6 } as any).run();
  } else if (layout === "circular") {
    cy.layout({ name: "circle", ...common, spacingFactor: n > 200 ? 1.1 : 1.0 } as any).run();
  } else {
    cy.layout({ name: "breadthfirst", ...common, directed: true, roots: [graph.root], spacingFactor: n > 300 ? 0.75 : 1.0, nodeDimensionsIncludeLabels: false } as any).run();
  }
}

export const GraphCanvas = forwardRef<GraphCanvasHandle, Props>(function GraphCanvas(props, ref) {
  const { graph, layout, filter, selectedId, onSelect, colorBy = "none", sim, playhead = Infinity, highlightNodes, highlightEdges, query } = props;
  const host = useRef<HTMLDivElement>(null);
  const cyRef = useRef<Core | null>(null);
  const onSelectRef = useRef(onSelect);
  onSelectRef.current = onSelect;
  const interacted = useRef(false);

  const structureKey = useMemo(
    () => JSON.stringify([graph.project_id, graph.nodes.length, graph.edges.length, [...filter.types].sort(), filter.ecosystems ? [...filter.ecosystems].sort() : null,
      filter.hideDev, filter.subset ? [...filter.subset].sort() : null, layout]),
    [graph, filter, layout],
  );

  useImperativeHandle(ref, () => ({
    fit: () => cyRef.current?.fit(undefined, 28),
    zoom: (factor) => { const cy = cyRef.current; if (cy) cy.zoom({ level: cy.zoom() * factor, renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 } }); },
    focus: (id) => { const cy = cyRef.current; const el = cy?.getElementById(id); if (cy && el && el.nonempty()) cy.animate({ center: { eles: el }, zoom: Math.max(cy.zoom(), 1.1) }, { duration: 220 }); },
    nodeCount: () => cyRef.current?.nodes().length ?? 0,
  }), []);

  // create once
  useEffect(() => {
    if (!host.current) return;
    const cy = cytoscape({
      container: host.current, elements: [], style: stylesheet(false), wheelSensitivity: 0.25, minZoom: 0.05, maxZoom: 4,
      hideEdgesOnViewport: false, textureOnViewport: false, boxSelectionEnabled: false, autoungrabify: false,
    });
    cy.on("tap", "node", (e) => onSelectRef.current?.(e.target.id()));
    cy.on("tap", (e) => { if (e.target === cy) onSelectRef.current?.(null); });
    cy.on("mouseover", "node", (e) => e.target.addClass("hover"));
    cy.on("mouseout", "node", (e) => e.target.removeClass("hover"));
    cyRef.current = cy;
    cy.on("userzoom userpanned dragfree", () => { interacted.current = true; });
    // keep the whole graph in view while the container settles or the window resizes, until the user pans/zooms
    const ro = new ResizeObserver(() => { cy.resize(); if (!interacted.current && cy.nodes().length) cy.fit(undefined, 28); });
    ro.observe(host.current);
    return () => { ro.disconnect(); cy.destroy(); cyRef.current = null; };
  }, []);

  // rebuild structure + layout when the visible set or layout changes
  useEffect(() => {
    const cy = cyRef.current;
    if (!cy) return;
    const els = elementsFor(graph, filter);
    const large = els.length > 900;
    cy.batch(() => { cy.elements().remove(); cy.add(els); });
    cy.style(stylesheet(large) as any);
    interacted.current = false;
    runLayout(cy, layout, graph, filter);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [structureKey]);

  // cheap re-styling (no relayout): colour mode, simulation, highlight, selection
  useEffect(() => {
    const cy = cyRef.current;
    if (!cy) return;
    cy.batch(() => {
      cy.elements().removeClass("crit vuln cyc failed direct indirect potential verify unaffected causal causal-weak hl faded match");
      if (colorBy === "criticality") cy.nodes('[?crit]').addClass("crit");
      if (colorBy === "vulnerabilities") cy.nodes('[?vuln]').addClass("vuln");
      if (colorBy === "cycles") cy.nodes('[?cyc]').addClass("cyc");
      if (sim) {
        cy.nodes().forEach((n) => {
          const r = sim.nodes[n.id()];
          if (!r || r.depth > playhead) { n.addClass("unaffected"); return; }
          n.addClass({ initially_failed: "failed", directly_dependent: "direct", indirectly_affected: "indirect", potentially_affected: "potential", requires_runtime_verification: "verify" }[r.category]);
        });
        cy.edges().addClass("unaffected");
        for (const ce of sim.causal_edges) {
          const edge = cy.getElementById(edgeKey(ce.source, ce.target));
          const dep = sim.nodes[ce.source];
          if (edge.nonempty() && dep && dep.depth <= playhead) {
            edge.removeClass("unaffected").addClass(["runtime", "build"].includes(ce.dep_type) ? "causal" : "causal-weak");
          }
        }
      }
      if (highlightNodes && highlightNodes.size) {
        cy.nodes().forEach((n) => { if (highlightNodes.has(n.id())) n.addClass("hl"); else n.addClass("faded"); });
        cy.edges().forEach((e) => { if (highlightEdges?.has(e.id())) e.addClass("hl"); else e.addClass("faded"); });
      }
      const q = (query ?? "").trim().toLowerCase();
      if (q) cy.nodes().forEach((n) => { if (String(n.data("label")).toLowerCase().includes(q) || n.id().toLowerCase().includes(q)) n.addClass("match"); });
      cy.nodes().unselect();
      if (selectedId) cy.getElementById(selectedId).select();
    });
  }, [colorBy, sim, playhead, highlightNodes, highlightEdges, selectedId, query, structureKey]);

  const onKey = (e: React.KeyboardEvent) => {
    const cy = cyRef.current;
    if (!cy) return;
    if (e.key === "+" || e.key === "=") cy.zoom({ level: cy.zoom() * 1.2, renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 } });
    else if (e.key === "-") cy.zoom({ level: cy.zoom() / 1.2, renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 } });
    else if (e.key === "0" || e.key.toLowerCase() === "f") cy.fit(undefined, 28);
    else if (e.key === "Escape") onSelectRef.current?.(null);
  };

  return (
    <div
      ref={host}
      role="application"
      aria-label={props.label ?? "Dependency graph. Press plus or minus to zoom, F to fit, Escape to clear selection."}
      tabIndex={0}
      onKeyDown={onKey}
      data-testid="graph-canvas"
      className="h-full w-full outline-offset-[-2px]"
      style={{ background: C.bg }}
    />
  );
});
