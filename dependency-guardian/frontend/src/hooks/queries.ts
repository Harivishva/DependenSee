import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { api, Weights } from "../services/api";
import { useApp } from "../stores/appStore";
import type { Project } from "../types/api";

export const useProjects = () => useQuery({ queryKey: ["projects"], queryFn: api.projects });
export const useSamples = () => useQuery({ queryKey: ["samples"], queryFn: api.samples });

/** Current project id, validated against the project list (stale ids are cleared). */
export function useCurrentProject() {
  const projectId = useApp((s) => s.projectId);
  const setProject = useApp((s) => s.setProject);
  const projects = useProjects();
  const project = projects.data?.find((p) => p.id === projectId) ?? null;
  useEffect(() => {
    if (!projects.data) return;
    if (projectId !== null && !project) setProject(projects.data[0]?.id ?? null);
    if (projectId === null && projects.data.length > 0) setProject(projects.data[0].id);
  }, [projects.data, projectId, project, setProject]);
  return { project, projectId: project?.id ?? null, projects, loading: projects.isLoading };
}

const enabled = (id: number | null) => ({ enabled: id !== null });

export const useGraph = (id: number | null) =>
  useQuery({ queryKey: ["graph", id], queryFn: () => api.graph(id!), ...enabled(id), staleTime: 30_000 });
export const useStatistics = (id: number | null) =>
  useQuery({ queryKey: ["stats", id], queryFn: () => api.statistics(id!), ...enabled(id) });
export const useOverview = (id: number | null) =>
  useQuery({ queryKey: ["overview", id], queryFn: () => api.overview(id!), ...enabled(id) });
export const useCycles = (id: number | null) =>
  useQuery({ queryKey: ["cycles", id], queryFn: () => api.cycles(id!), ...enabled(id) });
export const useCriticality = (id: number | null, w?: Weights) =>
  useQuery({ queryKey: ["criticality", id, w], queryFn: () => api.criticality(id!, w), ...enabled(id), placeholderData: keepPreviousData });
export const useScenarios = (id: number | null) =>
  useQuery({ queryKey: ["scenarios", id], queryFn: () => api.scenarios(id!), ...enabled(id) });
export const useVulns = (id: number | null) =>
  useQuery({ queryKey: ["vulns", id], queryFn: () => api.vulnerabilities(id!), ...enabled(id) });
export const useRecovery = (id: number | null, failed?: string[]) =>
  useQuery({ queryKey: ["recovery", id, failed], queryFn: () => api.recovery(id!, failed), ...enabled(id) });
export const useReports = (id: number | null) =>
  useQuery({ queryKey: ["reports", id], queryFn: () => api.reports(id!), ...enabled(id) });
export const usePackage = (id: number | null, ref: string | null) =>
  useQuery({ queryKey: ["pkg", id, ref], queryFn: () => api.pkg(id!, ref!), enabled: id !== null && !!ref });
export const useBenchmarkCatalog = () => useQuery({ queryKey: ["bench-catalog"], queryFn: api.benchmarkCatalog, staleTime: Infinity });

export function useInvalidateProject() {
  const qc = useQueryClient();
  return (id: number) => {
    for (const k of ["overview", "vulns", "scenarios", "reports", "pkg", "graph", "recovery"]) qc.invalidateQueries({ queryKey: [k, id] });
  };
}

/** Make a freshly created project the current one. It is put into the cached list first so the
 * "stale selection" guard in useCurrentProject cannot snap back to an older project. */
function adopt(qc: ReturnType<typeof useQueryClient>, setProject: (id: number | null) => void, p: Project) {
  qc.setQueryData<Project[]>(["projects"], (old) => [p, ...(old ?? []).filter((x) => x.id !== p.id)]);
  setProject(p.id);
  qc.invalidateQueries({ queryKey: ["projects"] });
}

export function useLoadSample() {
  const qc = useQueryClient();
  const setProject = useApp((s) => s.setProject);
  return useMutation({ mutationFn: (key: string) => api.loadSample(key), onSuccess: (p) => adopt(qc, setProject, p) });
}

export function useUpload() {
  const qc = useQueryClient();
  const setProject = useApp((s) => s.setProject);
  return useMutation({
    mutationFn: ({ files, name }: { files: File[]; name: string }) => api.upload(files, name),
    onSuccess: (p) => adopt(qc, setProject, p),
  });
}

export function useDeleteProject() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api.deleteProject(id),
    onSuccess: (_, id) => {
      qc.invalidateQueries({ queryKey: ["projects"] });
      qc.removeQueries({ predicate: (q) => q.queryKey[1] === id });
    },
  });
}
