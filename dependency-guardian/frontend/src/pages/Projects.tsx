import { Link } from "react-router-dom";
import { Button, ConfirmButton, EmptyState, ErrorState, Loading, PageHeader, Section, Tag } from "../components/ui";
import { useDeleteProject, useLoadSample, useProjects, useSamples } from "../hooks/queries";
import { useApp } from "../stores/appStore";
import { when } from "../utils/format";
import { ImportPanel } from "./ProjectImport";

export default function Projects() {
  const projects = useProjects();
  const samples = useSamples();
  const load = useLoadSample();
  const del = useDeleteProject();
  const current = useApp((s) => s.projectId);
  const setProject = useApp((s) => s.setProject);

  return (
    <div className="p-6">
      <PageHeader title="Projects" description="Each project is an isolated dependency graph. Switch projects from here or the top bar." />

      <Section title="Your projects" aside={projects.data ? `${projects.data.length} total` : undefined}>
        {projects.isLoading && <Loading />}
        {projects.isError && <ErrorState error={projects.error} retry={() => projects.refetch()} />}
        {projects.data && projects.data.length === 0 && (
          <EmptyState title="No projects yet" hint="Load a sample below for an instant demo, or import your own manifests." />
        )}
        {projects.data && projects.data.length > 0 && (
          <table className="dg" aria-label="Projects">
            <thead><tr><th>Name</th><th>Source</th><th>Ecosystem</th><th className="text-right">Packages</th><th className="text-right">Edges</th><th>Imported</th><th /></tr></thead>
            <tbody>
              {projects.data.map((p) => (
                <tr key={p.id} className={p.id === current ? "sel" : ""}>
                  <td>
                    <button className="text-left font-medium text-accent hover:underline" onClick={() => setProject(p.id)}>{p.name}</button>
                    {p.id === current && <span className="ml-2"><Tag tone="blue">current</Tag></span>}
                    {p.synthetic && <span className="ml-2"><Tag tone="warn" title="Fabricated package names">synthetic</Tag></span>}
                  </td>
                  <td>{p.source_type}</td>
                  <td className="mono">{p.ecosystems.join(", ")}</td>
                  <td className="num text-right">{p.package_count}</td>
                  <td className="num text-right">{p.edge_count}</td>
                  <td className="text-muted">{when(p.created_at)}</td>
                  <td className="text-right">
                    <ConfirmButton label="Delete" confirmLabel="Delete project" busy={del.isPending}
                      onConfirm={() => del.mutate(p.id, { onSuccess: () => { if (current === p.id) setProject(null); } })} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {del.isError && <div className="mt-2"><ErrorState error={del.error} /></div>}
      </Section>

      <Section title="Sample projects" aside="One click, deterministic data">
        {samples.isError && <ErrorState error={samples.error} retry={() => samples.refetch()} />}
        <table className="dg" aria-label="Sample projects">
          <thead><tr><th>Sample</th><th>Description</th><th /></tr></thead>
          <tbody>
            {samples.data?.map((s) => (
              <tr key={s.key}>
                <td className="whitespace-nowrap font-medium">
                  {s.title} {s.synthetic ? <Tag tone="warn" title="Fabricated package names; never scanned for vulnerabilities">synthetic</Tag> : <Tag tone="neutral">real names</Tag>}
                </td>
                <td className="text-muted">{s.description} <span className="num">({s.scenario_count} preset scenarios)</span></td>
                <td className="text-right">
                  <Button variant="primary" busy={load.isPending && load.variables === s.key} onClick={() => load.mutate(s.key)}>Load</Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {load.isError && <div className="mt-2"><ErrorState error={load.error} /></div>}
        {load.isSuccess && <p className="mt-2 text-[12.5px] text-ok">Loaded “{load.data.name}”. <Link className="underline" to="/explorer">Open in Explorer</Link></p>}
      </Section>

      <Section title="Import your own">
        <ImportPanel />
      </Section>
    </div>
  );
}
