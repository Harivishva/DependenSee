import { ExternalLink, X } from "lucide-react";
import { useState } from "react";
import { PackagePicker } from "../components/PackagePicker";
import { ProjectGate } from "../components/ProjectGate";
import { Button, ErrorState, Loading, Notice, PageHeader, Section, Tag } from "../components/ui";
import { useGraph, useRecovery } from "../hooks/queries";
import { useApp } from "../stores/appStore";
import type { Project, RecoveryCandidate, RecoveryResult } from "../types/api";
import { LABEL_TEXT } from "../utils/format";

const TONE: Record<RecoveryCandidate["label"], "ok" | "neutral" | "warn" | "bad"> = {
  verified_compatible: "ok", potential_alternative: "neutral", compatibility_unknown: "warn", incompatible: "bad",
};

function Result({ r }: { r: RecoveryResult }) {
  return (
    <section className="mb-8" aria-label={`Recovery for ${r.name}`}>
      <div className="flex flex-wrap items-baseline gap-x-3 border-b border-line pb-1.5">
        <h2 className="mono text-[14px] font-semibold">{r.name}<span className="text-muted">@{r.version ?? "?"}</span></h2>
        <span className="text-muted">{r.functionality ?? "no curated record"}</span>
        <span className="ml-auto text-muted num">{r.affected_packages} dependent package(s){r.in_dependency_cycle && " · in a cycle"}</span>
      </div>
      {r.verified_count === 0
        ? <Notice tone={r.candidates.length ? "warn" : "info"} className="mt-2">{r.message}</Notice>
        : <p className="mt-2 text-ok">{r.message}</p>}
      {r.candidates.length > 0 && (
        <table className="dg mt-2" aria-label={`Candidates for ${r.name}`}>
          <thead><tr><th>Candidate</th><th>Status</th><th>Migration</th><th>Evidence</th></tr></thead>
          <tbody>
            {r.candidates.map((c) => (
              <tr key={c.name}>
                <td className="whitespace-nowrap">
                  <span className="mono font-medium">{c.name}</span>
                  {c.reference && <a href={c.reference} target="_blank" rel="noreferrer" aria-label={`${c.name} registry page`} className="ml-1 inline-block text-muted hover:text-ink"><ExternalLink size={11} /></a>}
                  {c.builtin && <span className="ml-1.5"><Tag>built-in</Tag></span>}
                  {c.already_in_project && <span className="ml-1.5"><Tag tone="blue">in project</Tag></span>}
                </td>
                <td><Tag tone={TONE[c.label]}>{LABEL_TEXT[c.label]}</Tag></td>
                <td className="whitespace-nowrap">
                  <span title={c.migration_complexity.rules_applied.join("\n")}><span className="capitalize">{c.migration_complexity.level}</span> <span className="num text-muted">({c.migration_complexity.points} pts)</span></span>
                  <div className="text-[11.5px] text-muted">API: {c.api_compat}</div>
                </td>
                <td className="max-w-[460px]">
                  <div>{c.evidence}</div>
                  <div className="mt-0.5 text-[11.5px] text-muted">{c.reasons.join(" ")}</div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <details className="mt-3">
        <summary className="cursor-pointer text-[12.5px] font-medium text-accent">Recovery plan (for developer review)</summary>
        <ol className="mt-2 list-decimal space-y-1.5 pl-5">
          {r.plan.map((s) => <li key={s.title}><b>{s.title}.</b> <span className="text-ink/80">{s.detail}</span></li>)}
        </ol>
      </details>
    </section>
  );
}

function Body({ project }: { project: Project }) {
  const [picked, setPicked] = useState<string[]>([]);
  const simFailed = useApp((s) => s.failed[project.id]) ?? [];
  const graph = useGraph(project.id);
  const q = useRecovery(project.id, picked.length ? picked : undefined);
  const name = (id: string) => graph.data?.nodes.find((n) => n.id === id)?.name ?? id;

  return (
    <>
      <div className="mb-5 flex flex-wrap items-center gap-3">
        <PackagePicker projectId={project.id} className="w-72" placeholder="Analyse a specific failed package…" onPick={(id) => setPicked((p) => (p.includes(id) ? p : [...p, id]))} />
        {simFailed.length > 0 && <Button onClick={() => setPicked(simFailed)}>Use simulator’s failed packages ({simFailed.length})</Button>}
        {picked.map((id) => (
          <span key={id} className="inline-flex items-center gap-1 rounded-md border border-line bg-surface px-2 py-0.5 mono">
            {name(id)}<button aria-label={`Remove ${name(id)}`} onClick={() => setPicked(picked.filter((x) => x !== id))} className="text-muted hover:text-ink"><X size={12} /></button>
          </span>
        ))}
        {picked.length > 0 && <Button variant="ghost" onClick={() => setPicked([])}>Show project-wide</Button>}
      </div>
      {q.isLoading && <Loading />}
      {q.isError && <ErrorState error={q.error} retry={() => q.refetch()} />}
      {q.data && (
        <>
          {q.data.coverage_note && <p className="mb-4 text-muted">{q.data.coverage_note}</p>}
          {q.data.results.length === 0 && <Notice>No package in this project has curated alternatives, so no replacement can be recommended on evidence.</Notice>}
          {q.data.results.map((r) => <Result key={r.failed_id} r={r} />)}
          <Section><p className="text-[11.5px] text-muted">{q.data.dataset.disclaimer} Candidates are never matched by name similarity. Nothing is installed and no manifest is modified.</p></Section>
        </>
      )}
    </>
  );
}

export default function Recovery() {
  return (
    <div className="p-6">
      <PageHeader title="Recovery analysis" description="Replacement options for a failed package, backed by a curated compatibility dataset with cited evidence. If no verified candidate exists, this page says so." />
      <ProjectGate>{(p) => <Body key={p.id} project={p} />}</ProjectGate>
    </div>
  );
}
