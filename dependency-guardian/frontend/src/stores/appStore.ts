import { create } from "zustand";
import { persist } from "zustand/middleware";

export type LayoutName = "hierarchical" | "force" | "circular" | "depth";

export interface Settings {
  offline: boolean;
  layout: LayoutName;
  weights: { w_direct: number; w_transitive: number; w_modules: number; w_structural: number };
  threshold: number;
}

export const DEFAULT_SETTINGS: Settings = {
  offline: false,
  layout: "hierarchical",
  weights: { w_direct: 0.2, w_transitive: 0.4, w_modules: 0.25, w_structural: 0.15 },
  threshold: 50,
};

interface AppState {
  projectId: number | null;
  /** selection and failed-package set are remembered per project so navigation never loses them */
  selected: Record<number, string | null>;
  failed: Record<number, string[]>;
  settings: Settings;
  setProject: (id: number | null) => void;
  select: (pid: number, nodeId: string | null) => void;
  setFailed: (pid: number, ids: string[]) => void;
  toggleFailed: (pid: number, id: string) => void;
  updateSettings: (patch: Partial<Settings>) => void;
  resetSettings: () => void;
}

export const useApp = create<AppState>()(
  persist(
    (set) => ({
      projectId: null,
      selected: {},
      failed: {},
      settings: DEFAULT_SETTINGS,
      setProject: (id) => set({ projectId: id }),
      select: (pid, nodeId) => set((s) => ({ selected: { ...s.selected, [pid]: nodeId } })),
      setFailed: (pid, ids) => set((s) => ({ failed: { ...s.failed, [pid]: ids } })),
      toggleFailed: (pid, id) =>
        set((s) => {
          const cur = s.failed[pid] ?? [];
          return { failed: { ...s.failed, [pid]: cur.includes(id) ? cur.filter((x) => x !== id) : [...cur, id] } };
        }),
      updateSettings: (patch) => set((s) => ({ settings: { ...s.settings, ...patch } })),
      resetSettings: () => set({ settings: DEFAULT_SETTINGS }),
    }),
    {
      name: "dependensee",
      version: 1,
      partialize: (s) => ({ projectId: s.projectId, selected: s.selected, failed: s.failed, settings: s.settings }),
    },
  ),
);
