import { Maximize2, Minus, Plus } from "lucide-react";
import type { RefObject } from "react";
import type { DepType, GraphData } from "../../types/api";
import type { LayoutName } from "../../stores/appStore";
import { DEP_TYPE_LABEL } from "../../utils/format";
import { ALL_TYPES, GraphFilter } from "./model";
import type { ColorBy, GraphCanvasHandle } from "./GraphCanvas";

const sel = "h-7 rounded-md border border-cv-line bg-cv-surface px-2 text-[12px] text-cv-ink";

export const LAYOUTS: { id: LayoutName; label: string }[] = [
  { id: "hierarchical", label: "Hierarchical" },
  { id: "force", label: "Force-directed" },
  { id: "circular", label: "Circular" },
  { id: "depth", label: "Depth columns" },
];

export function GraphToolbar({ graph, layout, onLayout, filter, onFilter, canvas, colorBy, onColorBy, shown, query, onQuery, children }: {
  graph: GraphData;
  layout: LayoutName;
  onLayout: (l: LayoutName) => void;
  filter: GraphFilter;
  onFilter: (f: GraphFilter) => void;
  canvas: RefObject<GraphCanvasHandle | null>;
  colorBy?: ColorBy;
  onColorBy?: (c: ColorBy) => void;
  shown?: number;
  query?: string;
  onQuery?: (q: string) => void;
  children?: React.ReactNode;
}) {
  const ecos = [...new Set(graph.nodes.filter((n) => n.kind === "package").map((n) => n.ecosystem))].sort();
  const toggleType = (t: DepType) => {
    const types = new Set(filter.types);
    if (types.has(t)) types.delete(t); else types.add(t);
    onFilter({ ...filter, types });
  };
  const toggleEco = (e: string) => {
    const cur = filter.ecosystems ?? new Set(ecos);
    const next = new Set(cur);
    if (next.has(e)) next.delete(e); else next.add(e);
    onFilter({ ...filter, ecosystems: next.size === ecos.length ? null : next });
  };
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5 border-b border-cv-line bg-cv-surface px-3 py-1.5 text-[12px] text-cv-muted" role="toolbar" aria-label="Graph controls">
      <label className="flex items-center gap-1.5">Layout
        <select aria-label="Layout" className={sel} value={layout} onChange={(e) => onLayout(e.target.value as LayoutName)}>
          {LAYOUTS.map((l) => <option key={l.id} value={l.id}>{l.label}</option>)}
        </select>
      </label>
      {onColorBy && (
        <label className="flex items-center gap-1.5">Highlight
          <select aria-label="Highlight by" className={sel} value={colorBy} onChange={(e) => onColorBy(e.target.value as ColorBy)}>
            <option value="none">Neutral</option>
            <option value="criticality">Critical packages</option>
            <option value="vulnerabilities">Known vulnerabilities</option>
            <option value="cycles">Cycle members</option>
          </select>
        </label>
      )}
      <fieldset className="flex items-center gap-2">
        <legend className="sr-only">Dependency types</legend>
        {ALL_TYPES.map((t) => (
          <label key={t} className="flex cursor-pointer items-center gap-1 text-cv-ink/90">
            <input type="checkbox" checked={filter.types.has(t)} onChange={() => toggleType(t)} className="accent-[#3b7ddd]" aria-label={`Show ${DEP_TYPE_LABEL[t]} edges`} />
            {DEP_TYPE_LABEL[t]}
          </label>
        ))}
      </fieldset>
      {ecos.length > 1 && (
        <fieldset className="flex items-center gap-2">
          <legend className="sr-only">Ecosystems</legend>
          {ecos.map((e) => (
            <label key={e} className="flex cursor-pointer items-center gap-1 text-cv-ink/90">
              <input type="checkbox" checked={!filter.ecosystems || filter.ecosystems.has(e)} onChange={() => toggleEco(e)} className="accent-[#3b7ddd]" aria-label={`Show ${e} packages`} />
              {e}
            </label>
          ))}
        </fieldset>
      )}
      {onQuery && (
        <input aria-label="Highlight packages by name" placeholder="Highlight by name…" value={query ?? ""} onChange={(e) => onQuery(e.target.value)}
          className="h-7 w-40 rounded-md border border-cv-line bg-cv-bg px-2 text-[12px] text-cv-ink placeholder:text-cv-muted" />
      )}
      {children}
      <div className="ml-auto flex items-center gap-1">
        {shown !== undefined && <span className="num mr-2">{shown} nodes</span>}
        <button aria-label="Zoom in" className="grid h-7 w-7 place-items-center rounded-md border border-cv-line hover:bg-[#262d36]" onClick={() => canvas.current?.zoom(1.25)}><Plus size={13} /></button>
        <button aria-label="Zoom out" className="grid h-7 w-7 place-items-center rounded-md border border-cv-line hover:bg-[#262d36]" onClick={() => canvas.current?.zoom(0.8)}><Minus size={13} /></button>
        <button aria-label="Fit graph to view" className="grid h-7 w-7 place-items-center rounded-md border border-cv-line hover:bg-[#262d36]" onClick={() => canvas.current?.fit()}><Maximize2 size={13} /></button>
      </div>
    </div>
  );
}

export function Legend({ items, note }: { items: { color: string; label: string; style?: "solid" | "dashed" | "dotted" | "double" }[]; note?: string }) {
  return (
    <div className="pointer-events-none absolute bottom-2 left-2 max-w-[70%] rounded-md border border-cv-line bg-[#15181dd9] px-2.5 py-1.5 text-[11px] text-cv-muted">
      <div className="flex flex-wrap gap-x-3 gap-y-1">
        {items.map((i) => (
          <span key={i.label} className="flex items-center gap-1.5">
            <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ border: `2px ${i.style ?? "solid"} ${i.color}`, background: i.style ? "transparent" : i.color }} />
            {i.label}
          </span>
        ))}
      </div>
      {note && <div className="mt-1">{note}</div>}
    </div>
  );
}
