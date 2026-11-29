import { useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ErrorState, Loading } from "../components/ui";
import { ProjectGate } from "../components/ProjectGate";
import { ColorBy, GraphCanvas, GraphCanvasHandle } from "../features/graph/GraphCanvas";
import { closure, defaultFilter, filterGraph, GraphFilter, neighborhood, pathHighlight } from "../features/graph/model";
import { PackageInspector } from "../features/graph/PackageInspector";
import { GraphToolbar, Legend } from "../features/graph/Toolbar";
import { useGraph, usePackage } from "../hooks/queries";
import { useApp } from "../stores/appStore";
import type { Project } from "../types/api";

type Highlight = "none" | "path" | "dependents" | "dependencies";

function ExplorerBody({ project }: { project: Project }) {
  const pid = project.id;
  const graphQ = useGraph(pid);
  const layout = useApp((s) => s.settings.layout);
  const updateSettings = useApp((s) => s.updateSettings);
  const selected = useApp((s) => s.selected[pid] ?? null);
  const select = useApp((s) => s.select);
  const setFailed = useApp((s) => s.setFailed);
  const navigate = useNavigate();
  const canvas = useRef<GraphCanvasHandle>(null);
  const [filter, setFilter] = useState<GraphFilter>(defaultFilter);
  const [colorBy, setColorBy] = useState<ColorBy>("none");
  const [query, setQuery] = useState("");
  const [highlight, setHighlight] = useState<Highlight>("none");
  const [focus, setFocus] = useState<0 | 1 | 2>(0);
  const detail = usePackage(pid, selected && highlight === "path" ? selected : null);

  const graph = graphQ.data;
  const effectiveFilter = useMemo<GraphFilter>(() => {
    if (!graph || !selected || focus === 0) return filter;
    return { ...filter, subset: neighborhood(graph, selected, focus) };
  }, [graph, selected, focus, filter]);

  const hl = useMemo(() => {
    if (!graph || !selected || highlight === "none") return null;
    if (highlight === "path") return pathHighlight(detail.data?.shortest_path_from_root);
    return closure(graph, selected, highlight);
  }, [graph, selected, highlight, detail.data]);

  if (graphQ.isLoading) return <div className="p-6"><Loading dark label="Building graph…" /></div>;
  if (graphQ.isError) return <div className="p-6"><ErrorState dark error={graphQ.error} retry={() => graphQ.refetch()} /></div>;
  if (!graph) return null;
  const shown = filterGraph(graph, effectiveFilter).nodes.length;

  const onSelect = (id: string | null) => select(pid, id);
  const simulate = (id: string) => { setFailed(pid, [id]); navigate("/simulator"); };

  return (
    <div className="flex h-full min-h-[560px] min-w-[860px] flex-col">
      <GraphToolbar
        graph={graph} layout={layout} onLayout={(l) => updateSettings({ layout: l })} filter={filter} onFilter={setFilter}
        canvas={canvas} colorBy={colorBy} onColorBy={setColorBy} shown={shown} query={query} onQuery={setQuery}
      >
        <label className="flex items-center gap-1.5">Focus
          <select aria-label="Focus on selection" className="h-7 rounded-md border border-cv-line bg-cv-surface px-2 text-[12px] text-cv-ink" disabled={!selected}
            value={focus} onChange={(e) => setFocus(Number(e.target.value) as 0 | 1 | 2)}>
            <option value={0}>Whole graph</option>
            <option value={1}>Selection ±1 hop</option>
            <option value={2}>Selection ±2 hops</option>
          </select>
        </label>
      </GraphToolbar>
      <div className="relative flex min-h-0 flex-1">
        <div className="relative min-w-0 flex-1">
          <GraphCanvas ref={canvas} graph={graph} layout={layout} filter={effectiveFilter} selectedId={selected} onSelect={onSelect}
            colorBy={colorBy} query={query} highlightNodes={hl?.nodes} highlightEdges={hl?.edges} />
          <Legend items={[
            { color: "#e8ecf2", label: "Application" }, { color: "#8d97a5", label: "Module" }, { color: "#566170", label: "Package" },
            ...(colorBy === "criticality" ? [{ color: "#f5a524", label: "Critical", style: "solid" as const }] : []),
            ...(colorBy === "vulnerabilities" ? [{ color: "#e5484d", label: "Known vulnerability", style: "solid" as const }] : []),
            ...(colorBy === "cycles" ? [{ color: "#e5484d", label: "In a cycle", style: "double" as const }] : []),
          ]} note="Edge A → B: A depends on B. Dashed = dev, dotted = optional. Click a node to inspect it." />
        </div>
        {selected && (
          <PackageInspector projectId={pid} nodeId={selected} onSelect={(id) => { select(pid, id); canvas.current?.focus(id); }} onClose={() => { select(pid, null); setHighlight("none"); }}
            onSimulate={simulate} highlight={highlight} onHighlight={(h) => setHighlight(h)} />
        )}
      </div>
    </div>
  );
}

export default function Explorer() {
  return (
    <div className="dark-zone h-full bg-cv-bg text-cv-ink">
      <ProjectGate dark>{(p) => <ExplorerBody project={p} />}</ProjectGate>
    </div>
  );
}
