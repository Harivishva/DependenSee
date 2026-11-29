import { useMemo, useState } from "react";
import { ProjectGate } from "../components/ProjectGate";
import { EmptyState, ErrorState, Loading, Notice, PageHeader, Section, Stat, Tag } from "../components/ui";
import { GraphCanvas } from "../features/graph/GraphCanvas";
import { defaultFilter, pathHighlight } from "../features/graph/model";
import { useCycles, useGraph } from "../hooks/queries";
import type { Project } from "../types/api";
import { DEP_TYPE_LABEL } from "../utils/format";

function Body({ project }: { project: Project }) {
  const cq = useCycles(project.id);
  const gq = useGraph(project.id);
  const [sel, setSel] = useState(0);
  const c = cq.data;
  const cycle = c?.cycles[Math.min(sel, (c?.cycles.length ?? 1) - 1)];
  const scc = useMemo(() => c?.strongly_connected_components.find((s) => cycle && s.members.includes(cycle.path[0])), [c, cycle]);
  const filter = useMemo(() => ({ ...defaultFilter(), subset: new Set(scc?.members ?? cycle?.path ?? []) }), [scc, cycle]);
  const hl = useMemo(() => pathHighlight(cycle?.path), [cycle]);

  if (cq.isLoading) return <Loading label="Running DFS cycle detection and Tarjan SCC…" />;
  if (cq.isError) return <ErrorState error={cq.error} retry={() => cq.refetch()} />;
  if (!c) return null;

  return (
    <>
      <dl className="mb-6 flex flex-wrap gap-x-9 gap-y-3 border-y border-line py-3">
        <Stat label="Cycles" value={c.cycle_count} tone={c.cycle_count ? "warn" : "ok"} hint={c.cycle_count_truncated ? "Enumeration reached its cap; SCCs remain exact" : undefined} />
        <Stat label="Cycle lengths" value={c.cycle_lengths.length ? c.cycle_lengths.join(", ") : "—"} />
        <Stat label="Cyclic components (SCC)" value={c.strongly_connected_components.length} />
        <Stat label="Packages in cycles" value={c.packages_in_cycles.length} />
        <Stat label="DFS back edges" value={c.dfs_back_edge_count} />
        <Stat label="Nodes / edges examined" value={`${c.stats.nodes_processed} / ${c.stats.edges_examined}`} hint="Single DFS pass: O(V + E)" />
      </dl>

      {!c.has_cycles ? (
        <EmptyState title="No circular dependencies found" hint="The dependency graph is a directed acyclic graph, so a topological order of packages exists." />
      ) : (
        <>
          {c.cycle_count_truncated && <Notice tone="warn" className="mb-4">Cycle path enumeration was capped. The strongly connected components below are still complete.</Notice>}
          <div className="grid gap-8 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
            <div>
              <Section title="Cycle paths" aside="select to inspect">
                <ol className="divide-y divide-line border-y border-line" aria-label="Detected cycles">
                  {c.cycles.map((cy, i) => (
                    <li key={i}>
                      <button onClick={() => setSel(i)} aria-current={i === sel} className={`block w-full px-2 py-2 text-left ${i === sel ? "bg-accent-soft" : "hover:bg-hover"}`}>
                        <div className="mb-0.5 text-[11.5px] text-muted">Cycle {i + 1} · length <span className="num">{cy.length}</span></div>
                        <div className="mono break-words leading-snug">{cy.display}</div>
                        <div className="mt-1 flex flex-wrap gap-1">
                          {cy.edges.filter((e) => e.dep_type !== "runtime").map((e, k) => <Tag key={k} tone="neutral">{DEP_TYPE_LABEL[e.dep_type]} edge</Tag>)}
                        </div>
                      </button>
                    </li>
                  ))}
                </ol>
              </Section>
              <Section title="Strongly connected components">
                <table className="dg"><thead><tr><th>Size</th><th>Members</th><th className="text-right">Cycles</th></tr></thead>
                  <tbody>{c.strongly_connected_components.map((s, i) => (
                    <tr key={i}><td className="num">{s.size}</td><td className="mono">{s.labels.join(", ")}</td><td className="num text-right">{s.cycle_count}</td></tr>
                  ))}</tbody></table>
              </Section>
            </div>
            <div>
              <Section title="Selected cycle" aside={scc ? `component of ${scc.size} packages` : undefined}>
                <div className="dark-zone h-[320px] overflow-hidden rounded-md border border-cv-line">
                  {gq.data && cycle ? (
                    <GraphCanvas graph={gq.data} layout="circular" filter={filter} highlightNodes={hl.nodes} highlightEdges={hl.edges} label="Selected cycle" />
                  ) : <Loading dark />}
                </div>
                {cycle && <p className="mono mt-2 break-words">{cycle.display}</p>}
              </Section>
              <Section title="Edges to review manually" aside="no changes are applied">
                <table className="dg" aria-label="Suggested edges">
                  <thead><tr><th>Dependency edge</th><th>Type</th><th className="text-right">In cycles</th></tr></thead>
                  <tbody>{c.suggested_edges_for_review.slice(0, 10).map((e, i) => (
                    <tr key={i} title={e.reason}><td className="mono">{e.source_label} → {e.target_label}</td><td>{DEP_TYPE_LABEL[e.dep_type]}</td><td className="num text-right">{e.cycles_containing_edge}</td></tr>
                  ))}</tbody></table>
                <p className="mt-2 text-[11.5px] text-muted">Ranked by how many detected cycles contain the edge, then by how cheap the dependency type is to restructure. These are review candidates only.</p>
              </Section>
            </div>
          </div>
        </>
      )}
      <ul className="mt-2 list-disc pl-5 text-[11.5px] text-muted">{c.notes.map((n) => <li key={n}>{n}</li>)}</ul>
    </>
  );
}

export default function Cycles() {
  return (
    <div className="p-6">
      <PageHeader title="Cycle detection" description="Circular dependencies found with iterative DFS (back-edge path reconstruction) and Tarjan's strongly connected components." />
      <ProjectGate>{(p) => <Body key={p.id} project={p} />}</ProjectGate>
    </div>
  );
}
