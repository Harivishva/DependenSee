import { useMutation } from "@tanstack/react-query";
import { Plus, X } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { BarsV } from "../components/charts";
import { PackagePicker } from "../components/PackagePicker";
import { ProjectGate } from "../components/ProjectGate";
import { Button, ErrorState, Field, inputCls, Loading, Notice, PageHeader, Section, Tag } from "../components/ui";
import { useGraph, useScenarios } from "../hooks/queries";
import { api, Modifications } from "../services/api";
import type { CompareResult, Project } from "../types/api";
import { download } from "../utils/format";

interface Adhoc { name: string; failed: string[]; mods: Modifications }

function Builder({ projectId, onAdd, nameOf }: { projectId: number; onAdd: (a: Adhoc) => void; nameOf: (id: string) => string }) {
  const [name, setName] = useState("");
  const [failed, setFailed] = useState<string[]>([]);
  const [mitigated, setMitigated] = useState<string[]>([]);
  const [edges, setEdges] = useState<string[][]>([]);
  const [from, setFrom] = useState<string | null>(null);
  const [to, setTo] = useState<string | null>(null);
  const chip = (id: string, remove: () => void) => (
    <span key={id} className="mono inline-flex items-center gap-1 rounded border border-line bg-surface px-1.5 py-0.5">{nameOf(id)}<button aria-label={`Remove ${nameOf(id)}`} className="text-muted hover:text-ink" onClick={remove}><X size={11} /></button></span>
  );
  const reset = () => { setName(""); setFailed([]); setMitigated([]); setEdges([]); setFrom(null); setTo(null); };
  return (
    <div className="rounded-md border border-line bg-surface p-3" role="group" aria-label="Custom scenario builder">
      <div className="grid gap-3 md:grid-cols-2">
        <Field label="Scenario name"><input className={inputCls} value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Two critical packages fail" maxLength={200} /></Field>
        <div className="flex flex-col gap-1 text-[12px] text-muted">
          <span>Failed packages</span>
          <PackagePicker projectId={projectId} placeholder="Add failed package…" ariaLabel="Add failed package to custom scenario" onPick={(id) => setFailed((f) => (f.includes(id) ? f : [...f, id]))} />
          <div className="flex flex-wrap gap-1">{failed.map((id) => chip(id, () => setFailed(failed.filter((x) => x !== id))))}</div>
        </div>
        <div className="flex flex-col gap-1 text-[12px] text-muted">
          <span>Hypothetical: treat as replaced / mitigated (optional)</span>
          <PackagePicker projectId={projectId} placeholder="Mitigated package…" ariaLabel="Add mitigated package" onPick={(id) => setMitigated((f) => (f.includes(id) ? f : [...f, id]))} />
          <div className="flex flex-wrap gap-1">{mitigated.map((id) => chip(id, () => setMitigated(mitigated.filter((x) => x !== id))))}</div>
        </div>
        <div className="flex flex-col gap-1 text-[12px] text-muted">
          <span>Hypothetical: remove a dependency edge (optional)</span>
          <div className="flex items-center gap-1.5">
            <PackagePicker projectId={projectId} placeholder="Dependent…" ariaLabel="Edge: dependent package" clearOnPick={false} className="flex-1" onPick={setFrom} />
            <span>→</span>
            <PackagePicker projectId={projectId} placeholder="Dependency…" ariaLabel="Edge: dependency package" clearOnPick={false} className="flex-1" onPick={setTo} />
            <Button disabled={!from || !to} aria-label="Add edge removal" onClick={() => { setEdges([...edges, [from!, to!]]); setFrom(null); setTo(null); }}><Plus size={13} /></Button>
          </div>
          <div className="flex flex-wrap gap-1">{edges.map(([a, b], i) => chip(`${a}→${b}`, () => setEdges(edges.filter((_, k) => k !== i))))}</div>
        </div>
      </div>
      <div className="mt-3 flex items-center gap-2">
        <Button variant="primary" disabled={failed.length === 0} onClick={() => { onAdd({ name: name.trim() || `Custom ${failed.map(nameOf).join(" + ")}`, failed, mods: { remove_edges: edges, mitigated } }); reset(); }}>Add to comparison</Button>
        <span className="text-[11.5px] text-muted">Hypothetical edits apply to an in-memory copy only. Your project and manifests never change.</span>
      </div>
    </div>
  );
}

function Body({ project }: { project: Project }) {
  const scenarios = useScenarios(project.id);
  const graph = useGraph(project.id);
  const [chosen, setChosen] = useState<number[]>([]);
  const [adhoc, setAdhoc] = useState<Adhoc[]>([]);
  const nameOf = (id: string): string => {
    if (id.includes("→")) { const [a, b] = id.split("→"); return `${nameOf(a)} → ${nameOf(b)}`; }
    const n = graph.data?.nodes.find((x) => x.id === id);
    return n ? (n.version ? `${n.name}@${n.version}` : n.name) : id;
  };
  const cmp = useMutation({
    mutationFn: () => api.compare(project.id, [
      ...chosen.map((scenario_id) => ({ scenario_id })),
      ...adhoc.map((a) => ({ name: a.name, failed: a.failed, modifications: a.mods.remove_edges.length || a.mods.mitigated.length ? a.mods : undefined })),
    ]),
  });
  const total = chosen.length + adhoc.length;
  const r: CompareResult | undefined = cmp.data;

  return (
    <>
      <Section title="1. Choose scenarios" aside={<span className="num">{total} selected (2–6)</span>}>
        {scenarios.isLoading && <Loading />}
        {scenarios.isError && <ErrorState error={scenarios.error} />}
        {scenarios.data && scenarios.data.length === 0 && <p className="text-muted">No saved scenarios yet. Save one in the <Link className="text-accent underline" to="/simulator">simulator</Link> or build a custom one below.</p>}
        <ul className="grid gap-x-8 md:grid-cols-2" aria-label="Saved scenarios">
          {scenarios.data?.map((s) => (
            <li key={s.id} className="border-b border-line py-1.5">
              <label className="flex cursor-pointer items-start gap-2">
                <input type="checkbox" className="mt-0.5 accent-[#315eab]" checked={chosen.includes(s.id)} onChange={() => setChosen((c) => (c.includes(s.id) ? c.filter((x) => x !== s.id) : [...c, s.id]))} />
                <span>
                  <span className="font-medium">{s.name}</span> {s.is_preset && <Tag>preset</Tag>} {(s.modifications?.remove_edges?.length || s.modifications?.mitigated?.length) ? <Tag tone="warn">hypothetical</Tag> : null}
                  <span className="mono block text-muted">{s.failed_keys.map(nameOf).join(", ")}</span>
                </span>
              </label>
            </li>
          ))}
        </ul>
      </Section>

      <Section title="2. Or build a custom scenario">
        <Builder projectId={project.id} onAdd={(a) => setAdhoc([...adhoc, a])} nameOf={nameOf} />
        {adhoc.length > 0 && (
          <ul className="mt-2" aria-label="Custom scenarios">{adhoc.map((a, i) => (
            <li key={i} className="flex items-center justify-between border-b border-line py-1">
              <span><b>{a.name}</b> <span className="mono text-muted">{a.failed.map(nameOf).join(", ")}</span> {(a.mods.remove_edges.length > 0 || a.mods.mitigated.length > 0) && <Tag tone="warn">hypothetical</Tag>}</span>
              <button aria-label={`Remove ${a.name}`} className="text-muted hover:text-ink" onClick={() => setAdhoc(adhoc.filter((_, k) => k !== i))}><X size={13} /></button>
            </li>))}</ul>
        )}
      </Section>

      <div className="mb-8 flex items-center gap-3">
        <Button variant="primary" disabled={total < 2 || total > 6} busy={cmp.isPending} onClick={() => cmp.mutate()}>Compare scenarios</Button>
        {total < 2 && <span className="text-muted">Select at least two scenarios.</span>}
        {total > 6 && <span className="text-bad">At most six scenarios can be compared.</span>}
      </div>
      {cmp.isError && <ErrorState error={cmp.error} />}

      {r && (
        <>
          <Section title="Results" aside={
            <span className="flex gap-2">
              <Button onClick={() => download(`scenario-comparison-${project.id}.json`, JSON.stringify({ project: project.name, generated_at: new Date().toISOString(), ...r }, null, 2))}>Export JSON</Button>
              <Link to="/reports" className="inline-flex h-7 items-center rounded-md border border-line bg-surface px-2.5 text-[12.5px] font-medium hover:bg-hover">Full report</Link>
            </span>}>
            <Notice tone={r.same_graph ? "info" : "warn"} className="mb-3">{r.same_graph ? "All scenarios ran against the same unmodified graph." : "Some scenarios include hypothetical edits (simulated only)."} {r.note}</Notice>
            <table className="dg" aria-label="Scenario comparison">
              <thead><tr><th>Metric</th>{r.scenarios.map((s, i) => <th key={i}>{s.name}{s.hypothetical && <> <Tag tone="warn">hypothetical</Tag></>}</th>)}</tr></thead>
              <tbody>
                <tr><td>Failed packages</td>{r.scenarios.map((s, i) => <td key={i} className="mono">{s.failed_labels.join(", ")}</td>)}</tr>
                <tr><td>Affected packages</td>{r.scenarios.map((s, i) => <td key={i} className="num font-medium">{s.metrics.total_potentially_affected}</td>)}</tr>
                <tr><td>Impact percentage</td>{r.scenarios.map((s, i) => <td key={i} className="num">{s.metrics.impact_percent}%</td>)}</tr>
                <tr><td>Propagation depth</td>{r.scenarios.map((s, i) => <td key={i} className="num">{s.metrics.max_depth}</td>)}</tr>
                <tr><td>Critical packages affected</td>{r.scenarios.map((s, i) => <td key={i} className="num">{s.criticality.critical_affected}</td>)}</tr>
                <tr><td>Criticality of failed (max)</td>{r.scenarios.map((s, i) => <td key={i} className="num">{s.criticality.max_failed_score.toFixed(1)}</td>)}</tr>
                <tr><td>Σ criticality of affected</td>{r.scenarios.map((s, i) => <td key={i} className="num">{s.criticality.affected_score_sum.toFixed(1)}</td>)}</tr>
                <tr><td>Entry modules impacted</td>{r.scenarios.map((s, i) => <td key={i} className="mono">{s.impacted_modules.map((m) => m.label).join(", ") || "—"}</td>)}</tr>
                <tr><td>Recovery complexity</td>{r.scenarios.map((s, i) => <td key={i}><span className="capitalize">{s.recovery.level}</span> <span className="num text-muted">({s.recovery.total_points} pts, {s.recovery.uncovered} without verified candidate)</span></td>)}</tr>
                <tr><td>Overlap with first (Jaccard)</td>{r.scenarios.map((s, i) => <td key={i} className="num">{i === 0 ? "—" : s.diff_vs_first.jaccard.toFixed(2)}</td>)}</tr>
              </tbody>
            </table>
          </Section>

          <div className="grid gap-10 xl:grid-cols-2">
            <Section title="Affected packages"><BarsV data={r.scenarios.map((s, i) => ({ name: s.name.length > 14 ? `${s.name.slice(0, 13)}…` : s.name || `#${i + 1}`, value: s.metrics.total_potentially_affected }))} /></Section>
            <Section title="Impact percentage"><BarsV unit="%" data={r.scenarios.map((s, i) => ({ name: s.name.length > 14 ? `${s.name.slice(0, 13)}…` : s.name || `#${i + 1}`, value: s.metrics.impact_percent }))} /></Section>
          </div>

          <Section title="Differences in affected sets">
            <p className="mb-2 text-muted"><span className="num">{r.affected_in_all.length}</span> package(s) are affected in every scenario; <span className="num">{r.affected_in_any.length}</span> in at least one.</p>
            {r.scenarios.slice(1).map((s, i) => (
              <div key={i} className="mb-3">
                <b>{s.name}</b> vs <b>{r.scenarios[0].name}</b>:
                <div className="mono mt-0.5 text-[11.5px]"><span className="text-bad">+{s.diff_vs_first.only_in_this.length} only here</span> {s.diff_vs_first.only_in_this.slice(0, 8).map((id) => r.labels[id] ?? id).join(", ")}{s.diff_vs_first.only_in_this.length > 8 && " …"}</div>
                <div className="mono text-[11.5px]"><span className="text-ok">−{s.diff_vs_first.only_in_first.length} only in first</span> {s.diff_vs_first.only_in_first.slice(0, 8).map((id) => r.labels[id] ?? id).join(", ")}{s.diff_vs_first.only_in_first.length > 8 && " …"}</div>
                {s.modified_graph && <div className="text-[11.5px] text-muted">Hypothetical graph: critical packages {s.modified_graph.original_critical_count} → {s.modified_graph.critical_count}; top score {s.modified_graph.original_max_score.toFixed(1)} → {s.modified_graph.max_score.toFixed(1)} (removed {s.modified_graph.edges_removed.length} edge(s), simulated only).</div>}
              </div>
            ))}
          </Section>
        </>
      )}
    </>
  );
}

export default function Comparison() {
  return (
    <div className="p-6">
      <PageHeader title="Scenario comparison" description="Compare failure scenarios on the same graph snapshot — including hypothetical edits — without touching your project." />
      <ProjectGate>{(p) => <Body key={p.id} project={p} />}</ProjectGate>
    </div>
  );
}
