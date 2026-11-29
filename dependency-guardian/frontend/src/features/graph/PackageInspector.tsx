import { motion, useReducedMotion } from "framer-motion";
import { Siren, X } from "lucide-react";
import { usePackage } from "../../hooks/queries";
import { Button, ErrorState, Loading, Tag } from "../../components/ui";
import type { PackageDetail } from "../../types/api";
import { DEP_TYPE_LABEL, SEVERITY_COLOR } from "../../utils/format";

type Highlight = "none" | "path" | "dependents" | "dependencies";

function Row({ k, children }: { k: string; children: React.ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-3 border-b border-cv-line py-1">
      <dt className="text-cv-muted">{k}</dt>
      <dd className="text-right">{children}</dd>
    </div>
  );
}

function PackageLinks({ title, items, onSelect }: { title: string; items: PackageDetail["direct_dependencies"]; onSelect: (id: string) => void }) {
  return (
    <div className="mt-4">
      <h3 className="mb-1 text-[11.5px] font-semibold uppercase tracking-wide text-cv-muted">{title} <span className="num">({items.length})</span></h3>
      {items.length === 0 ? <p className="text-cv-muted">None</p> : (
        <ul className="max-h-40 overflow-y-auto">
          {items.map((d) => (
            <li key={d.id} className="flex items-center justify-between gap-2 py-0.5">
              <button className="mono truncate text-left text-[#8fb4f0] hover:underline" onClick={() => onSelect(d.id)}>{d.name}<span className="text-cv-muted">@{d.version ?? "?"}</span></button>
              {d.dep_type !== "runtime" && <span className="shrink-0 text-[10.5px] text-cv-muted">{DEP_TYPE_LABEL[d.dep_type].toLowerCase()}</span>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function PackageInspector({ projectId, nodeId, onSelect, onClose, onSimulate, highlight, onHighlight }: {
  projectId: number;
  nodeId: string;
  onSelect: (id: string) => void;
  onClose: () => void;
  onSimulate?: (id: string) => void;
  highlight: Highlight;
  onHighlight: (h: Highlight, detail: PackageDetail | undefined) => void;
}) {
  const q = usePackage(projectId, nodeId);
  const d = q.data;
  const reduce = useReducedMotion();
  return (
    <motion.aside
      aria-label="Package inspector"
      initial={reduce ? false : { opacity: 0, x: 14 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ duration: 0.14, ease: "easeOut" }}
      className="flex h-full w-[320px] shrink-0 flex-col overflow-y-auto border-l border-cv-line bg-cv-surface p-3 text-[12.5px]"
    >
      <div className="mb-2 flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="mono truncate text-[14px] font-medium text-cv-ink">{d?.name ?? "…"}</div>
          <div className="mono text-cv-muted">{d?.version ?? (d ? "version not resolved" : "")}</div>
        </div>
        <button aria-label="Close inspector" className="text-cv-muted hover:text-cv-ink" onClick={onClose}><X size={15} /></button>
      </div>
      {q.isLoading && <Loading dark />}
      {q.isError && <ErrorState dark error={q.error} retry={() => q.refetch()} />}
      {d && (
        <>
          <dl>
            <Row k="Ecosystem"><span className="mono">{d.ecosystem}</span></Row>
            <Row k="Kind">{d.kind}</Row>
            <Row k="Resolution"><Tag tone={d.resolution === "resolved" ? "ok" : d.resolution === "unresolved" ? "warn" : "neutral"}>{d.resolution}</Tag></Row>
            {d.constraint && <Row k="Constraint"><span className="mono">{d.constraint}</span></Row>}
            <Row k="Dependency depth"><span className="num">{d.depth ?? "unreachable"}</span></Row>
            {d.kind === "package" && (
              <>
                <Row k="Transitive dependents"><span className="num">{d.transitive_dependents_count}</span></Row>
                <Row k="Transitive dependencies"><span className="num">{d.transitive_dependencies_count}</span></Row>
              </>
            )}
            {d.criticality && (
              <Row k="Criticality">
                <span className="num">{d.criticality.score.toFixed(1)}</span>{" "}
                <span className="text-cv-muted">(rank {d.criticality.rank})</span>{" "}
                {d.criticality.critical && <Tag tone="warn">critical</Tag>}
              </Row>
            )}
          </dl>

          {d.criticality && (d.criticality.single_point_of_failure || d.criticality.hotspot || d.criticality.shared) && (
            <div className="mt-2 flex flex-wrap gap-1">
              {d.criticality.single_point_of_failure && <Tag tone="bad" title="Articulation point and critical (heuristic)">single point of failure</Tag>}
              {d.criticality.hotspot && <Tag tone="warn">hotspot</Tag>}
              {d.criticality.shared && <Tag>shared dependency</Tag>}
            </div>
          )}

          <div className="mt-3 flex flex-wrap gap-1.5">
            {d.kind === "package" && onSimulate && <Button variant="darkDanger" onClick={() => onSimulate(d.id)}><Siren size={13} /> Simulate failure</Button>}
            {(["path", "dependents", "dependencies"] as const).map((h) => (
              <Button key={h} variant="dark" aria-pressed={highlight === h} className={highlight === h ? "!border-[#3b7ddd]" : ""}
                onClick={() => onHighlight(highlight === h ? "none" : h, d)}>
                {h === "path" ? "Path from root" : h === "dependents" ? "All dependents" : "All dependencies"}
              </Button>
            ))}
          </div>

          {d.shortest_path_from_root && d.shortest_path_from_root.length > 1 && (
            <div className="mt-4">
              <h3 className="mb-1 text-[11.5px] font-semibold uppercase tracking-wide text-cv-muted">Shortest path from application</h3>
              <ol className="mono text-[11.5px]">
                {d.shortest_path_from_root.map((p, i) => (
                  <li key={p + i} style={{ paddingLeft: i * 8 }} className="truncate">
                    <button className="text-left text-[#8fb4f0] hover:underline" onClick={() => onSelect(p)}>{p.replace(/^(app|npm|pypi|maven|module):/, "")}</button>
                  </li>
                ))}
              </ol>
              {d.cheapest_path_from_root && d.cheapest_path_from_root.join() !== d.shortest_path_from_root.join() && (
                <p className="mt-1 text-[11.5px] text-cv-muted">A lower-cost path (Dijkstra, edge-type weights) of {d.cheapest_path_from_root.length - 1} hops also exists.</p>
              )}
            </div>
          )}

          <PackageLinks title="Direct dependencies" items={d.direct_dependencies} onSelect={onSelect} />
          <PackageLinks title="Direct dependents" items={d.direct_dependents} onSelect={onSelect} />

          <div className="mt-4">
            <h3 className="mb-1 text-[11.5px] font-semibold uppercase tracking-wide text-cv-muted">Vulnerabilities</h3>
            {d.vulnerabilities.length === 0 ? (
              <p className="text-cv-muted">No stored findings. This does not prove the package is safe — run or check a scan on the Vulnerabilities page.</p>
            ) : (
              <ul>
                {d.vulnerabilities.map((v) => (
                  <li key={v.vuln_id} className="py-0.5">
                    <span className="mono">{v.vuln_id}</span>{" "}
                    <span style={{ color: SEVERITY_COLOR[v.severity] }} className="text-[11px] font-medium">{v.severity}</span>
                    {v.fixed_versions[0] && <span className="text-cv-muted"> · fixed in {v.fixed_versions[0]}</span>}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </>
      )}
    </motion.aside>
  );
}
