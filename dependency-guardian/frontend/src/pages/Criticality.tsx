import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { BarsH } from "../components/charts";
import { ProjectGate } from "../components/ProjectGate";
import { Button, ErrorState, Loading, Notice, PageHeader, Section, Stat, Tag } from "../components/ui";
import { useCriticality } from "../hooks/queries";
import { useApp, DEFAULT_SETTINGS } from "../stores/appStore";
import type { CriticalityRow, Project } from "../types/api";

type Filter = "all" | "critical" | "spof" | "shared" | "hotspot" | "high";

const WEIGHT_LABELS: [keyof typeof DEFAULT_SETTINGS.weights, string][] = [
  ["w_direct", "Direct dependents"], ["w_transitive", "Transitive dependents"], ["w_modules", "Entry modules affected"], ["w_structural", "Structural importance"],
];

function Body({ project }: { project: Project }) {
  const settings = useApp((s) => s.settings);
  const update = useApp((s) => s.updateSettings);
  const select = useApp((s) => s.select);
  const navigate = useNavigate();
  const [filter, setFilter] = useState<Filter>("all");
  const [limit, setLimit] = useState(25);
  const q = useCriticality(project.id, { ...settings.weights, threshold: settings.threshold });
  const rows = useMemo(() => {
    const r = q.data?.ranking ?? [];
    const f: Record<Filter, (x: CriticalityRow) => boolean> = {
      all: () => true, critical: (x) => x.critical, spof: (x) => x.single_point_of_failure, shared: (x) => x.shared, hotspot: (x) => x.hotspot, high: (x) => x.high_impact,
    };
    return r.filter(f[filter]);
  }, [q.data, filter]);

  if (q.isLoading) return <Loading label="Computing transitive dependents…" />;
  if (q.isError) return <ErrorState error={q.error} retry={() => q.refetch()} />;
  const c = q.data!;
  const total = Object.values(settings.weights).reduce((a, b) => a + b, 0) || 1;
  const open = (id: string) => { select(project.id, id); navigate("/explorer"); };

  return (
    <>
      <dl className="mb-6 flex flex-wrap gap-x-9 gap-y-3 border-y border-line py-3">
        <Stat label="Packages scored" value={c.total_packages} />
        <Stat label="Critical" value={c.critical_ids.length} hint={`score ≥ ${c.config.threshold}`} />
        <Stat label="Single points of failure" value={c.single_points_of_failure.length} tone={c.single_points_of_failure.length ? "warn" : undefined} />
        <Stat label="High impact" value={c.high_impact.length} hint="Transitive dependents ≥ 20% of packages" />
        <Stat label="Hotspots" value={c.hotspots.length} />
        <Stat label="Shared dependencies" value={c.shared_dependencies.length} />
      </dl>

      <div className="grid gap-10 xl:grid-cols-[minmax(0,1fr)_340px]">
        <div>
          <Section title="Ranking" aside={
            <label className="flex items-center gap-1.5">Show
              <select aria-label="Filter ranking" className="h-6 rounded-md border border-line bg-surface px-1.5 text-[12px] text-ink" value={filter} onChange={(e) => setFilter(e.target.value as Filter)}>
                <option value="all">All packages</option><option value="critical">Critical</option><option value="spof">Single points of failure</option>
                <option value="hotspot">Hotspots</option><option value="shared">Shared dependencies</option><option value="high">High impact</option>
              </select>
            </label>}>
            <table className="dg" aria-label="Criticality ranking">
              <thead><tr><th>#</th><th>Package</th><th className="min-w-[120px]">Score</th><th className="text-right" title="Packages directly depending on it">Direct</th><th className="text-right" title="Packages that directly or indirectly depend on it">Transitive</th><th className="text-right" title="Application entry packages that are or depend on it">Modules</th><th className="text-right">Depth</th><th>Flags</th></tr></thead>
              <tbody>
                {rows.slice(0, limit).map((r) => (
                  <tr key={r.id}>
                    <td className="num text-muted">{r.rank}</td>
                    <td><button className="mono text-left text-accent hover:underline" onClick={() => open(r.id)}>{r.name}</button> <span className="mono text-muted">{r.version ?? ""}</span></td>
                    <td><div className="flex items-center gap-2"><div className="h-1.5 w-20 rounded-full bg-hover"><div className="h-1.5 rounded-full" style={{ width: `${r.score}%`, background: r.critical ? "#b7791f" : "#315eab" }} /></div><span className="num w-9 text-right">{r.score.toFixed(1)}</span></div></td>
                    <td className="num text-right">{r.direct_dependents}</td><td className="num text-right">{r.transitive_dependents}</td><td className="num text-right">{r.modules_affected}</td><td className="num text-right">{r.depth ?? "—"}</td>
                    <td className="space-x-1 whitespace-nowrap">
                      {r.critical && <Tag tone="warn">critical</Tag>}{r.single_point_of_failure && <Tag tone="bad" title="Articulation point and critical">SPOF</Tag>}
                      {r.hotspot && <Tag tone="warn">hotspot</Tag>}{r.high_impact && <Tag tone="blue">high impact</Tag>}
                    </td>
                  </tr>
                ))}
                {rows.length === 0 && <tr><td colSpan={8} className="py-6 text-center text-muted">No packages match this filter.</td></tr>}
              </tbody>
            </table>
            {rows.length > limit && <div className="mt-2"><Button onClick={() => setLimit((l) => l + 25)}>Show more ({rows.length - limit} remaining)</Button></div>}
          </Section>
          <Section title="Top 10 by score">
            <BarsH data={c.top.map((r) => ({ name: r.name, value: r.score, color: r.critical ? "#b7791f" : "#315eab" }))} />
          </Section>
        </div>

        <aside aria-label="Scoring model">
          <Section title="Scoring model" aside="configurable">
            <p className="mb-3 text-muted">{c.formula.score}</p>
            <div className="flex flex-col gap-3">
              {WEIGHT_LABELS.map(([k, name]) => (
                <label key={k} className="block">
                  <span className="flex justify-between"><span>{name}</span><span className="num text-muted">{Math.round((settings.weights[k] / total) * 100)}%</span></span>
                  <input type="range" min={0} max={1} step={0.05} value={settings.weights[k]} aria-label={`Weight: ${name}`} className="w-full accent-[#315eab]"
                    onChange={(e) => update({ weights: { ...settings.weights, [k]: Number(e.target.value) } })} />
                  <span className="block text-[11.5px] text-muted">{c.formula.metrics[{ w_direct: "direct", w_transitive: "transitive", w_modules: "modules", w_structural: "structural" }[k]]}</span>
                </label>
              ))}
              <label className="block"><span className="flex justify-between"><span>Critical threshold</span><span className="num text-muted">{settings.threshold}</span></span>
                <input type="range" min={10} max={95} step={5} value={settings.threshold} aria-label="Critical threshold" className="w-full accent-[#315eab]" onChange={(e) => update({ threshold: Number(e.target.value) })} /></label>
              <Button onClick={() => update({ weights: DEFAULT_SETTINGS.weights, threshold: DEFAULT_SETTINGS.threshold })}>Reset to defaults</Button>
            </div>
            <Notice className="mt-4">{c.formula.disclaimer} {c.formula.scaling}.</Notice>
            <p className="mt-3 text-[11.5px] text-muted">{c.articulation_note}</p>
          </Section>
        </aside>
      </div>
    </>
  );
}

export default function Criticality() {
  return (
    <div className="p-6">
      <PageHeader title="Criticality analysis" description="Which packages carry the most downstream influence. Scores are relative, transparent and recomputed from the graph when weights change." />
      <ProjectGate>{(p) => <Body key={p.id} project={p} />}</ProjectGate>
    </div>
  );
}
