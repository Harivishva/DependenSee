import { Link } from "react-router-dom";
import { BarsH, BarsV } from "../components/charts";
import { ProjectGate } from "../components/ProjectGate";
import { EmptyState, ErrorState, Loading, Notice, PageHeader, Section, Stat } from "../components/ui";
import { useOverview } from "../hooks/queries";
import { DEP_TYPE_LABEL, SEVERITY_COLOR, when } from "../utils/format";
import type { DepType, Project } from "../types/api";

function OverviewBody({ project }: { project: Project }) {
  const q = useOverview(project.id);
  if (q.isLoading) return <Loading label="Computing graph analysis…" />;
  if (q.isError) return <ErrorState error={q.error} retry={() => q.refetch()} />;
  const o = q.data!;
  const s = o.statistics;
  const v = o.vulnerabilities;
  const scanned = v.scanned_at !== null;

  return (
    <>
      <dl className="mb-6 flex flex-wrap gap-x-9 gap-y-3 border-y border-line py-3" aria-label="Project metrics">
        <Stat label="Packages" value={s.total_packages} />
        <Stat label="Direct" value={s.direct_dependencies} />
        <Stat label="Transitive" value={s.transitive_dependencies} hint="Reachable from the application but not declared directly" />
        <Stat label="Max depth" value={s.max_depth} />
        <Stat label="Cycles" value={s.cycle_count} tone={s.cycle_count ? "warn" : undefined} />
        <Stat label="Critical packages" value={o.critical_count} hint="Criticality score at or above the threshold" />
        <Stat label="Known vulnerabilities" value={scanned ? v.finding_count : "—"} tone={scanned && v.finding_count ? "bad" : undefined} hint={scanned ? `Scan ${when(v.scanned_at)}` : "No scan has been run"} />
        <Stat label="Last simulation affected" value={o.last_simulation_affected ?? "—"} hint="Packages potentially affected in the latest saved simulation" />
        <Stat label="Graph density" value={s.density.toFixed(4)} />
      </dl>

      {project.synthetic && <Notice tone="warn" className="mb-5">Synthetic sample: package names are fabricated and vulnerability scanning is disabled for this project.</Notice>}
      {s.unreachable_packages > 0 && <Notice className="mb-5">{s.unreachable_packages} package(s) are not reachable from the application root (isolated or orphaned).</Notice>}

      <div className="grid gap-x-10 gap-y-2 xl:grid-cols-2">
        <Section title="Criticality ranking" aside={<Link className="text-accent hover:underline" to="/criticality">Details</Link>}>
          <BarsH data={o.top_critical.slice(0, 8).map((r) => ({ name: r.name, value: r.score }))} />
          <p className="mt-1 text-[11.5px] text-muted">Relative structural score, 0–100. Not a failure probability.</p>
        </Section>
        <Section title="Dependency composition" aside="edges by type">
          <BarsH color="#6f7f99" data={s.edge_type_distribution.map((d) => ({ name: DEP_TYPE_LABEL[d.type as DepType] ?? d.type, value: d.count }))} />
        </Section>
        <Section title="Dependency depth distribution" aside="packages per hop from the application">
          <BarsV data={s.depth_distribution.map((d) => ({ name: `${d.depth}`, value: d.count }))} />
        </Section>
        <Section title="Ecosystem distribution">
          <BarsH color="#6f7f99" data={s.ecosystem_distribution.map((d) => ({ name: d.ecosystem, value: d.count }))} />
        </Section>
        <Section title="Vulnerability severity" aside={<Link className="text-accent hover:underline" to="/vulnerabilities">Details</Link>}>
          {v.synthetic_project ? (
            <p className="text-muted">Not applicable: synthetic projects are never scanned.</p>
          ) : !scanned ? (
            <EmptyState title="Not scanned yet" hint="No vulnerability data exists for this project. Run a scan from the Vulnerabilities page." />
          ) : (
            <BarsV data={v.severity_distribution.map((d) => ({ name: d.severity.toLowerCase(), value: d.count, color: SEVERITY_COLOR[d.severity] }))} />
          )}
        </Section>
        <Section title="Simulation history" aside="impact % of saved runs">
          {o.simulations.length === 0 ? (
            <EmptyState title="No saved simulations" hint={<>Run a failure in the <Link className="text-accent underline" to="/simulator">simulator</Link> and save it.</>} />
          ) : (
            <BarsV unit="%" data={o.simulations.map((m, i) => ({ name: `#${i + 1}`, value: m.impact_percent }))} />
          )}
        </Section>
      </div>

      <Section title="Recent activity">
        {o.history.length === 0 ? <p className="text-muted">No activity yet.</p> : (
          <ol className="divide-y divide-line border-y border-line">
            {o.history.map((h) => (
              <li key={h.id} className="flex items-baseline gap-4 py-1.5">
                <span className="w-36 shrink-0 text-muted num">{when(h.created_at)}</span>
                <span className="w-32 shrink-0 text-muted">{h.kind.replace("_", " ")}</span>
                <span>{h.summary}</span>
              </li>
            ))}
          </ol>
        )}
      </Section>
    </>
  );
}

export default function Overview() {
  return (
    <div className="p-6">
      <ProjectGate>
        {(p) => (
          <>
            <PageHeader title={p.name} description={`${p.ecosystems.join(", ")} · ${p.package_count} packages · ${p.edge_count} edges · ${p.source_type === "sample" ? "bundled sample" : "uploaded"}`} />
            <OverviewBody project={p} />
          </>
        )}
      </ProjectGate>
    </div>
  );
}
