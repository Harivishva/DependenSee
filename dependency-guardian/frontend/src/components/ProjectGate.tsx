import { ReactNode } from "react";
import { Link } from "react-router-dom";
import { useCurrentProject } from "../hooks/queries";
import type { Project } from "../types/api";
import { EmptyState, ErrorState, Loading } from "./ui";

/** Renders children only when a project is selected; otherwise a useful empty / loading / error state. */
export function ProjectGate({ children, dark = false }: { children: (p: Project) => ReactNode; dark?: boolean }) {
  const { project, projects, loading } = useCurrentProject();
  if (loading) return <div className="p-6"><Loading dark={dark} /></div>;
  if (projects.isError) return <div className="p-6"><ErrorState error={projects.error} retry={() => projects.refetch()} dark={dark} /></div>;
  if (!project) {
    return (
      <div className="p-6">
        <EmptyState
          dark={dark}
          title="No project selected"
          hint="Load a bundled sample or import your own manifests to start analysing dependencies."
          action={<Link to="/projects" className="mt-1 rounded-md bg-accent px-3 py-1.5 text-[12.5px] font-medium text-white hover:bg-[#284f93]">Open Projects</Link>}
        />
      </div>
    );
  }
  return <>{children(project)}</>;
}
