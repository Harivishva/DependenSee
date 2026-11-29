import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Download, FileJson, FileText } from "lucide-react";
import { ProjectGate } from "../components/ProjectGate";
import { Button, EmptyState, ErrorState, Loading, Notice, PageHeader, Section } from "../components/ui";
import { useReports } from "../hooks/queries";
import { api } from "../services/api";
import type { Project } from "../types/api";
import { bytes, when } from "../utils/format";

function Body({ project }: { project: Project }) {
  const q = useReports(project.id);
  const qc = useQueryClient();
  const make = useMutation({
    mutationFn: (format: "json" | "pdf") => api.createReport(project.id, format),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["reports", project.id] }),
  });
  return (
    <>
      <Section title="Generate">
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="primary" busy={make.isPending && make.variables === "pdf"} onClick={() => make.mutate("pdf")}><FileText size={13} /> Generate PDF</Button>
          <Button busy={make.isPending && make.variables === "json"} onClick={() => make.mutate("json")}><FileJson size={13} /> Generate JSON</Button>
        </div>
        <p className="mt-2 max-w-3xl text-[12px] text-muted">
          A report contains project information, dependency summary and graph statistics, cycle results, critical-package ranking, stored vulnerability findings (with scan time and source),
          saved simulation results, recovery recommendations, a complexity table and the limitations of the analysis. It is built from the current backend results — run a vulnerability scan
          and save simulations first to include them.
        </p>
        {project.synthetic && <Notice tone="warn" className="mt-3">This project uses synthetic data; the report states so.</Notice>}
        {make.isError && <div className="mt-3"><ErrorState error={make.error} /></div>}
      </Section>
      <Section title="Generated reports" aside={q.data ? `${q.data.length} stored` : undefined}>
        {q.isLoading && <Loading />}
        {q.isError && <ErrorState error={q.error} retry={() => q.refetch()} />}
        {q.data?.length === 0 && <EmptyState title="No reports yet" hint="Generate a PDF or JSON report above." />}
        {q.data && q.data.length > 0 && (
          <table className="dg" aria-label="Generated reports">
            <thead><tr><th>File</th><th>Format</th><th className="text-right">Size</th><th>Created</th><th /></tr></thead>
            <tbody>
              {q.data.map((r) => (
                <tr key={r.id}>
                  <td className="mono">{r.filename}</td><td className="uppercase">{r.format}</td><td className="num text-right">{bytes(r.size)}</td><td className="text-muted">{when(r.created_at)}</td>
                  <td className="text-right"><a className="inline-flex h-7 items-center gap-1.5 rounded-md border border-line bg-surface px-2.5 text-[12.5px] font-medium hover:bg-hover" href={api.reportUrl(project.id, r.id)} download={r.filename}><Download size={13} /> Download</a></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Section>
    </>
  );
}

export default function Reports() {
  return (
    <div className="p-6">
      <PageHeader title="Reports" description="Professional PDF and JSON analysis reports generated from real analysis results." />
      <ProjectGate>{(p) => <Body key={p.id} project={p} />}</ProjectGate>
    </div>
  );
}
