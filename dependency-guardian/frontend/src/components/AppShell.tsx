import {
  Activity, BarChart3, FileText, FlaskConical, FolderOpen, GitCompare, LayoutGrid, Network, RefreshCcw, Settings as Cog,
  ShieldAlert, Siren, Wrench,
} from "lucide-react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useCurrentProject, useStatistics } from "../hooks/queries";
import { useApp } from "../stores/appStore";
import { PackagePicker } from "./PackagePicker";

const NAV = [
  { group: "Workspace", items: [
    { to: "/", label: "Overview", icon: LayoutGrid, end: true },
    { to: "/projects", label: "Projects", icon: FolderOpen },
    { to: "/explorer", label: "Dependency Explorer", icon: Network },
  ] },
  { group: "Analysis", items: [
    { to: "/simulator", label: "Failure Simulator", icon: Siren },
    { to: "/cycles", label: "Cycle Detection", icon: RefreshCcw },
    { to: "/criticality", label: "Criticality Analysis", icon: BarChart3 },
    { to: "/recovery", label: "Recovery Analysis", icon: Wrench },
    { to: "/vulnerabilities", label: "Vulnerabilities", icon: ShieldAlert },
  ] },
  { group: "Tools", items: [
    { to: "/compare", label: "Scenario Comparison", icon: GitCompare },
    { to: "/lab", label: "Algorithm Laboratory", icon: FlaskConical },
    { to: "/reports", label: "Reports", icon: FileText },
  ] },
];

function AnalysisStatus({ projectId }: { projectId: number | null }) {
  const stats = useStatistics(projectId);
  if (projectId === null) return <span className="text-muted">No project</span>;
  if (stats.isLoading) return <span className="flex items-center gap-1.5 text-muted"><Activity size={13} className="animate-pulse" aria-hidden /> Analysing…</span>;
  if (stats.isError) return <span className="flex items-center gap-1.5 text-bad"><span className="h-1.5 w-1.5 rounded-full bg-bad" /> Analysis failed</span>;
  const s = stats.data!;
  return (
    <span className="flex items-center gap-1.5" title={`${s.total_packages} packages, ${s.total_edges} edges, ${s.cycle_count} cycle(s)`}>
      <span className={`h-1.5 w-1.5 rounded-full ${s.is_acyclic ? "bg-ok" : "bg-warn"}`} aria-hidden />
      <span className="num">{s.total_packages}</span> packages · {s.is_acyclic ? "acyclic" : `${s.cycle_count} cycle${s.cycle_count === 1 ? "" : "s"}`}
    </span>
  );
}

export function AppShell() {
  const { projectId, projects } = useCurrentProject();
  const setProject = useApp((s) => s.setProject);
  const select = useApp((s) => s.select);
  const navigate = useNavigate();

  return (
    <div className="flex h-full">
      <nav aria-label="Primary" className="flex w-[212px] shrink-0 flex-col border-r border-line bg-surface">
        <div className="flex h-12 items-center gap-2 border-b border-line px-3.5">
          <Network size={16} className="text-accent" aria-hidden />
          <span className="text-[13.5px] font-semibold tracking-tight">DependenSee</span>
        </div>
        <div className="flex-1 overflow-y-auto px-2 py-3">
          {NAV.map((g) => (
            <div key={g.group} className="mb-4">
              <div className="px-2 pb-1 text-[10.5px] font-semibold uppercase tracking-wider text-muted">{g.group}</div>
              {g.items.map((it) => (
                <NavLink
                  key={it.to}
                  to={it.to}
                  end={it.end}
                  className={({ isActive }) =>
                    `flex h-7 items-center gap-2 rounded-md px-2 text-[12.5px] ${isActive ? "bg-accent-soft font-medium text-accent" : "text-ink/80 hover:bg-hover"}`
                  }
                >
                  <it.icon size={14} strokeWidth={1.75} aria-hidden />
                  {it.label}
                </NavLink>
              ))}
            </div>
          ))}
        </div>
        <div className="border-t border-line p-2">
          <NavLink to="/settings" className={({ isActive }) => `flex h-7 items-center gap-2 rounded-md px-2 text-[12.5px] ${isActive ? "bg-accent-soft font-medium text-accent" : "text-ink/80 hover:bg-hover"}`}>
            <Cog size={14} strokeWidth={1.75} aria-hidden /> Settings
          </NavLink>
        </div>
      </nav>
      <div className="flex min-w-0 flex-1 flex-col">
        <div className="flex h-12 shrink-0 items-center gap-3 border-b border-line bg-surface px-4">
          <label className="flex items-center gap-2 text-[12px] text-muted">
            Project
            <select
              aria-label="Current project"
              value={projectId ?? ""}
              onChange={(e) => setProject(Number(e.target.value))}
              disabled={!projects.data?.length}
              className="h-7 max-w-[260px] rounded-md border border-line bg-surface px-2 text-[12.5px] text-ink"
            >
              {!projects.data?.length && <option value="">No projects</option>}
              {projects.data?.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
          </label>
          <PackagePicker
            projectId={projectId}
            className="w-64"
            placeholder="Find a package…"
            ariaLabel="Find a package"
            onPick={(id) => { if (projectId !== null) { select(projectId, id); navigate("/explorer"); } }}
          />
          <div className="ml-auto flex items-center gap-4 text-[12px]" aria-live="polite">
            <AnalysisStatus projectId={projectId} />
            <NavLink to="/settings" aria-label="Settings" className="text-muted hover:text-ink"><Cog size={15} aria-hidden /></NavLink>
          </div>
        </div>
        <main id="main" className="min-h-0 flex-1 overflow-y-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
