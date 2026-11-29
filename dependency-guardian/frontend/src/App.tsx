import { lazy, Suspense } from "react";
import { Route, Routes } from "react-router-dom";
import { AppShell } from "./components/AppShell";
import { Loading } from "./components/ui";

const Overview = lazy(() => import("./pages/Overview"));
const Projects = lazy(() => import("./pages/Projects"));
const ProjectImport = lazy(() => import("./pages/ProjectImport"));
const Explorer = lazy(() => import("./pages/Explorer"));
const Simulator = lazy(() => import("./pages/Simulator"));
const Cycles = lazy(() => import("./pages/Cycles"));
const Criticality = lazy(() => import("./pages/Criticality"));
const Recovery = lazy(() => import("./pages/Recovery"));
const Vulnerabilities = lazy(() => import("./pages/Vulnerabilities"));
const Comparison = lazy(() => import("./pages/Comparison"));
const AlgorithmLab = lazy(() => import("./pages/AlgorithmLab"));
const Reports = lazy(() => import("./pages/Reports"));
const SettingsPage = lazy(() => import("./pages/Settings"));

export function App() {
  return (
    <Suspense fallback={<div className="p-6"><Loading /></div>}>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<Overview />} />
          <Route path="projects" element={<Projects />} />
          <Route path="projects/import" element={<ProjectImport />} />
          <Route path="explorer" element={<Explorer />} />
          <Route path="simulator" element={<Simulator />} />
          <Route path="cycles" element={<Cycles />} />
          <Route path="criticality" element={<Criticality />} />
          <Route path="recovery" element={<Recovery />} />
          <Route path="vulnerabilities" element={<Vulnerabilities />} />
          <Route path="compare" element={<Comparison />} />
          <Route path="lab" element={<AlgorithmLab />} />
          <Route path="reports" element={<Reports />} />
          <Route path="settings" element={<SettingsPage />} />
          <Route path="*" element={<div className="p-6 text-muted">Page not found.</div>} />
        </Route>
      </Routes>
    </Suspense>
  );
}
