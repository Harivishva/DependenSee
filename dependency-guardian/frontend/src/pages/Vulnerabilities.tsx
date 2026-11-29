import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, ChevronRight, ExternalLink, WifiOff } from "lucide-react";
import { Fragment, useMemo, useState } from "react";
import { BarsV } from "../components/charts";
import { ProjectGate } from "../components/ProjectGate";
import { Button, ErrorState, Loading, Notice, PageHeader, Section, Stat } from "../components/ui";
import { useInvalidateProject, useVulns } from "../hooks/queries";
import { api } from "../services/api";
import { useApp } from "../stores/appStore";
import type { Finding, Project } from "../types/api";
import { SEVERITY_COLOR, when } from "../utils/format";

const STATUS_TEXT: Record<string, string> = {
  complete: "Scan complete", partial: "Scan partially complete", cached: "Cached scan", stored: "Stored results",
  offline_cached: "Offline: showing last scan", offline_no_cache: "Offline: nothing scanned", error_stale_cache: "Scan failed: showing previous results",
  error_no_cache: "Scan failed: nothing scanned", not_scanned: "Not scanned", not_scanned_synthetic: "Synthetic data: not scanned",
};

function FindingRow({ f, open, toggle }: { f: Finding; open: boolean; toggle: () => void }) {
  return (
    <>
      <tr className="cursor-pointer" onClick={toggle}>
        <td><button aria-expanded={open} aria-label={`${open ? "Collapse" : "Expand"} ${f.vuln_id}`} className="text-muted">{open ? <ChevronDown size={13} /> : <ChevronRight size={13} />}</button></td>
        <td><span className="mono">{f.package}</span><span className="mono text-muted">@{f.version}</span> {f.direct_dependency ? "" : <span className="text-[11px] text-muted">(transitive)</span>}</td>
        <td className="mono">{f.vuln_id}</td>
        <td><span className="font-medium" style={{ color: SEVERITY_COLOR[f.severity] }}>{f.severity}</span> {f.cvss_score !== null && <span className="num text-muted">{f.cvss_score.toFixed(1)}</span>}</td>
        <td className="max-w-[360px] truncate" title={f.summary}>{f.summary || "—"}</td>
        <td className="mono">{f.fixed_versions.slice(0, 2).join(", ") || "—"}</td>
        <td className="num text-right">{f.dependents_exposed}</td>
      </tr>
      {open && (
        <tr><td /><td colSpan={6} className="bg-bg">
          <div className="grid gap-4 py-1 md:grid-cols-2">
            <div>
              {f.details && <p className="mb-2 whitespace-pre-line text-ink/80">{f.details.slice(0, 700)}{f.details.length > 700 && "…"}</p>}
              {f.aliases.length > 0 && <p className="mb-1"><span className="text-muted">Aliases:</span> <span className="mono">{f.aliases.join(", ")}</span></p>}
              {f.published && <p className="mb-1"><span className="text-muted">Published:</span> {when(f.published)}</p>}
              <p className="text-muted">Source: {f.source}, scanned {when(f.scanned_at)}</p>
              {f.references.length > 0 && (
                <ul className="mt-1.5 space-y-0.5">{f.references.slice(0, 5).map((u) => <li key={u}><a className="inline-flex items-center gap-1 text-accent hover:underline" href={u} target="_blank" rel="noreferrer">{u.replace(/^https?:\/\//, "").slice(0, 70)}<ExternalLink size={10} /></a></li>)}</ul>
              )}
            </div>
            <div>
              <h4 className="mb-1 text-[11.5px] font-semibold uppercase tracking-wide text-muted">Introduced via</h4>
              <p className="mono mb-2">{f.introduced_via.join(" → ") || "not reachable from the application"}</p>
              <p className="mb-2"><span className="num">{f.dependents_exposed}</span> package(s) depend on it ({f.impact_percent}% of the project).</p>
              {f.recommendation && <p className="rounded-md border border-line bg-surface px-2 py-1.5">{f.recommendation}</p>}
            </div>
          </div>
        </td></tr>
      )}
    </>
  );
}

function Body({ project }: { project: Project }) {
  const q = useVulns(project.id);
  const offline = useApp((s) => s.settings.offline);
  const qc = useQueryClient();
  const invalidate = useInvalidateProject();
  const [open, setOpen] = useState<string | null>(null);
  const [sev, setSev] = useState("all");
  const scan = useMutation({
    mutationFn: (force: boolean) => api.scan(project.id, offline, force),
    onSuccess: (r) => { qc.setQueryData(["vulns", project.id], r); invalidate(project.id); },
  });
  const report = scan.data ?? q.data;
  const findings = useMemo(() => (report?.findings ?? []).filter((f) => sev === "all" || f.severity === sev), [report, sev]);

  if (q.isLoading) return <Loading />;
  if (q.isError) return <ErrorState error={q.error} retry={() => q.refetch()} />;
  const r = report!;
  const scannedAt = r.scanned_at;
  const failedScan = r.status.startsWith("error") || r.status === "offline_no_cache";

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <Button variant="primary" busy={scan.isPending} disabled={!project.scannable} onClick={() => scan.mutate(false)}>{scannedAt ? "Scan (use cache if fresh)" : "Run scan"}</Button>
        {scannedAt && <Button busy={scan.isPending} disabled={!project.scannable || offline} onClick={() => scan.mutate(true)}>Rescan now</Button>}
        {offline && <span className="inline-flex items-center gap-1.5 text-warn"><WifiOff size={13} /> Offline mode is on (Settings): no request will be sent.</span>}
        <span className="ml-auto text-muted">Source: {r.source} · Last scan: <span className="num">{when(scannedAt)}</span></span>
      </div>

      <Notice tone={failedScan ? "bad" : r.status === "partial" || r.status.startsWith("offline") || r.status === "cached" ? "warn" : r.synthetic_project ? "info" : "info"} className="mb-5">
        <b>{STATUS_TEXT[r.status] ?? r.status}.</b> {r.message}
      </Notice>
      {scan.isError && <div className="mb-4"><ErrorState error={scan.error} /></div>}

      {!project.scannable ? null : (
        <>
          <dl className="mb-6 flex flex-wrap gap-x-9 gap-y-3 border-y border-line py-3">
            <Stat label="Findings" value={scannedAt ? r.finding_count : "—"} tone={r.finding_count ? "bad" : undefined} />
            <Stat label="Vulnerable packages" value={scannedAt ? r.vulnerable_package_count : "—"} />
            <Stat label="Packages scanned" value={r.packages_scanned} />
            <Stat label="Skipped" value={r.packages_skipped} tone={r.packages_skipped ? "warn" : undefined} hint="Unresolved versions or unsupported ecosystems are never reported as safe" />
          </dl>
          {r.packages_skipped > 0 && (
            <Notice tone="warn" className="mb-5">
              {r.packages_skipped} package(s) were not checked ({r.skipped_reasons.version_unresolved} without a resolved version, {r.skipped_reasons.unsupported_ecosystem} in unsupported ecosystems). Upload a lockfile for exact versions. Skipped packages are <b>not</b> reported as safe.
            </Notice>
          )}
          {r.failures.length > 0 && <Notice tone="warn" className="mb-5">Some advisory details could not be retrieved: {r.failures.slice(0, 3).join("; ")}</Notice>}

          {scannedAt && (
            <div className="grid gap-10 xl:grid-cols-[320px_minmax(0,1fr)]">
              <Section title="Severity distribution">
                <BarsV data={r.severity_distribution.map((d) => ({ name: d.severity.toLowerCase(), value: d.count, color: SEVERITY_COLOR[d.severity] }))} />
              </Section>
              <Section title="Findings" aside={
                <label className="flex items-center gap-1.5">Severity
                  <select aria-label="Severity filter" className="h-6 rounded-md border border-line bg-surface px-1.5 text-[12px] text-ink" value={sev} onChange={(e) => setSev(e.target.value)}>
                    <option value="all">All</option>{["CRITICAL", "HIGH", "MEDIUM", "LOW", "UNKNOWN"].map((s) => <option key={s} value={s}>{s.toLowerCase()}</option>)}
                  </select>
                </label>}>
                {findings.length === 0 ? <p className="py-4 text-muted">No findings{sev !== "all" ? " at this severity" : ""} in the {r.packages_scanned} package(s) that were scanned.</p> : (
                  <table className="dg" aria-label="Vulnerability findings">
                    <thead><tr><th /><th>Package</th><th>Advisory</th><th>Severity</th><th>Summary</th><th>Fixed in</th><th className="text-right" title="Packages that depend on the vulnerable package">Exposed</th></tr></thead>
                    <tbody>{findings.map((f) => {
                      const k = f.package_id + f.vuln_id;
                      return <Fragment key={k}><FindingRow f={f} open={open === k} toggle={() => setOpen(open === k ? null : k)} /></Fragment>;
                    })}</tbody>
                  </table>
                )}
              </Section>
            </div>
          )}
        </>
      )}
      <p className="text-[11.5px] text-muted">{r.disclaimer} Only package names, ecosystems and versions are sent to OSV.dev; no source code is uploaded.</p>
    </>
  );
}

export default function Vulnerabilities() {
  return (
    <div className="p-6">
      <PageHeader title="Vulnerability intelligence" description="Known advisories for resolved package versions from OSV.dev, traced to the dependents they expose." />
      <ProjectGate>{(p) => <Body key={p.id} project={p} />}</ProjectGate>
    </div>
  );
}
