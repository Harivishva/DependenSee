import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { ChevronLeft, ChevronRight, Pause, Play, RotateCcw, Save, SkipForward, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { PackagePicker } from "../components/PackagePicker";
import { ProjectGate } from "../components/ProjectGate";
import { Button, ConfirmButton, ErrorState, Loading, Tag } from "../components/ui";
import { ColorBy, GraphCanvas, GraphCanvasHandle } from "../features/graph/GraphCanvas";
import { defaultFilter, GraphFilter } from "../features/graph/model";
import { GraphToolbar, Legend } from "../features/graph/Toolbar";
import { useGraph, useInvalidateProject, useScenarios } from "../hooks/queries";
import { api, Modifications } from "../services/api";
import { useApp } from "../stores/appStore";
import type { Category, Project, Scenario, SimResult } from "../types/api";
import { CATEGORY_COLOR, CATEGORY_LABEL } from "../utils/format";

const EMPTY: string[] = [];
const darkSelect = "h-7 w-full rounded-md border border-cv-line bg-cv-bg px-2 text-[12.5px] text-cv-ink";

function Metric({ label, value, tone, hint }: { label: string; value: React.ReactNode; tone?: "bad" | "warn"; hint?: string }) {
  return (
    <div className="flex items-baseline justify-between border-b border-cv-line py-1" title={hint}>
      <dt className="text-cv-muted">{label}</dt>
      <dd className={`num font-medium ${tone === "bad" ? "text-[#ff8a8e]" : tone === "warn" ? "text-[#f5b84a]" : ""}`}>{value}</dd>
    </div>
  );
}

function usePlayback(result: SimResult | undefined) {
  const maxDepth = result ? Math.max(0, ...Object.values(result.nodes).map((n) => n.depth)) : 0;
  const [step, setStep] = useState(0);
  const [playing, setPlaying] = useState(false);
  const key = result ? `${result.failed.join(",")}|${result.metrics.total_potentially_affected}|${result.scenario.modifications.remove_edges.length}` : "";
  useEffect(() => {
    if (!result) return;
    const reduce = typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    if (reduce || maxDepth === 0) { setStep(maxDepth); setPlaying(false); return; }
    setStep(0);
    setPlaying(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  useEffect(() => {
    if (!playing) return;
    if (step >= maxDepth) { setPlaying(false); return; }
    const t = setTimeout(() => setStep((s) => s + 1), 650);
    return () => clearTimeout(t);
  }, [playing, step, maxDepth]);
  return {
    step, maxDepth, playing,
    play: () => { if (step >= maxDepth) setStep(0); setPlaying(true); },
    pause: () => setPlaying(false),
    next: () => { setPlaying(false); setStep((s) => Math.min(maxDepth, s + 1)); },
    prev: () => { setPlaying(false); setStep((s) => Math.max(0, s - 1)); },
    all: () => { setPlaying(false); setStep(maxDepth); },
  };
}

function SimulatorBody({ project }: { project: Project }) {
  const pid = project.id;
  const qc = useQueryClient();
  const invalidate = useInvalidateProject();
  const graphQ = useGraph(pid);
  const scenariosQ = useScenarios(pid);
  const layout = useApp((s) => s.settings.layout);
  const updateSettings = useApp((s) => s.updateSettings);
  const failed = useApp((s) => s.failed[pid]) ?? EMPTY;
  const setFailed = useApp((s) => s.setFailed);
  const selected = useApp((s) => s.selected[pid] ?? null);
  const select = useApp((s) => s.select);
  const canvas = useRef<GraphCanvasHandle>(null);
  const [filter, setFilter] = useState<GraphFilter>(defaultFilter);
  const [colorBy, setColorBy] = useState<ColorBy>("none");
  const [activeId, setActiveId] = useState<number | null>(null);
  const [name, setName] = useState("");
  const [mods, setMods] = useState<Modifications>({ remove_edges: [], mitigated: [] });

  const labels = useMemo(() => new Map((graphQ.data?.nodes ?? []).map((n) => [n.id, n.version ? `${n.name}@${n.version}` : n.name])), [graphQ.data]);
  const lab = (id: string) => labels.get(id) ?? id;

  const simQ = useQuery({
    queryKey: ["sim", pid, [...failed].sort(), mods],
    queryFn: () => api.simulate(pid, { failed, modifications: mods.remove_edges.length || mods.mitigated.length ? mods : undefined, name: name || undefined }),
    enabled: failed.length > 0,
    placeholderData: (prev) => (failed.length > 0 ? prev : undefined),
    staleTime: 60_000,
  });
  const result = failed.length > 0 ? simQ.data : undefined;
  const play = usePlayback(result);

  const save = useMutation({
    mutationFn: () => api.simulate(pid, { failed, name: name.trim() || `Scenario ${new Date().toLocaleTimeString()}`, save: true, modifications: mods.remove_edges.length || mods.mitigated.length ? mods : undefined }),
    onSuccess: (r) => { setActiveId(r.scenario_id ?? null); invalidate(pid); qc.invalidateQueries({ queryKey: ["scenarios", pid] }); },
  });
  const dup = useMutation({
    mutationFn: (sid: number) => api.duplicateScenario(pid, sid),
    onSuccess: (s) => { qc.invalidateQueries({ queryKey: ["scenarios", pid] }); loadScenario(s); },
  });
  const del = useMutation({
    mutationFn: (sid: number) => api.deleteScenario(pid, sid),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["scenarios", pid] }); setActiveId(null); },
  });

  function loadScenario(s: Scenario) {
    setActiveId(s.id);
    setName(s.name);
    setFailed(pid, s.failed_keys);
    setMods({ remove_edges: s.modifications?.remove_edges ?? [], mitigated: s.modifications?.mitigated ?? [] });
  }
  const reset = () => { setFailed(pid, []); setActiveId(null); setName(""); setMods({ remove_edges: [], mitigated: [] }); };
  const addFailed = (id: string) => { if (!failed.includes(id)) setFailed(pid, [...failed, id]); setActiveId(null); };
  const restore = (id: string) => { setFailed(pid, failed.filter((x) => x !== id)); setActiveId(null); };

  if (graphQ.isLoading) return <div className="p-6"><Loading dark label="Building graph…" /></div>;
  if (graphQ.isError) return <div className="p-6"><ErrorState dark error={graphQ.error} retry={() => graphQ.refetch()} /></div>;
  const graph = graphQ.data!;
  const selNode = selected ? graph.nodes.find((n) => n.id === selected) : undefined;
  const selSim = selected && result ? result.nodes[selected] : undefined;
  const m = result?.metrics;
  const scenarios = scenariosQ.data ?? [];
  const active = scenarios.find((s) => s.id === activeId);
  const revealed = result ? result.sequence.filter((e) => e.depth <= play.step) : [];

  return (
    <div className="flex h-full min-h-[600px] min-w-[1080px]">
      {/* ---------------- controls */}
      <aside aria-label="Simulation controls" className="flex w-[260px] shrink-0 flex-col gap-4 overflow-y-auto border-r border-cv-line bg-cv-surface p-3 text-[12.5px]">
        <div>
          <h1 className="text-[14px] font-semibold">What-if simulator</h1>
          <p className="mt-0.5 text-cv-muted">Fail one or more packages and see which dependents are affected. Your project is never modified.</p>
        </div>

        <label className="flex flex-col gap-1">
          <span className="text-cv-muted">Scenario</span>
          <select aria-label="Scenario" className={darkSelect} value={activeId ?? ""} onChange={(e) => { const s = scenarios.find((x) => x.id === Number(e.target.value)); if (s) loadScenario(s); else reset(); }}>
            <option value="">Custom (unsaved)</option>
            {scenarios.some((s) => s.is_preset) && <optgroup label="Preset">{scenarios.filter((s) => s.is_preset).map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</optgroup>}
            {scenarios.some((s) => !s.is_preset) && <optgroup label="Saved">{scenarios.filter((s) => !s.is_preset).map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</optgroup>}
          </select>
        </label>
        {active && (
          <div className="-mt-2 flex gap-1.5">
            <Button variant="dark" busy={dup.isPending} onClick={() => dup.mutate(active.id)}>Duplicate</Button>
            <ConfirmButton variant="darkDanger" label="Delete" confirmLabel="Delete scenario" busy={del.isPending} onConfirm={() => del.mutate(active.id)} />
          </div>
        )}

        <div>
          <div className="mb-1 flex items-center justify-between text-cv-muted">
            <span>Failed packages <span className="num">({failed.length})</span></span>
            {failed.length > 0 && <button className="hover:text-cv-ink" onClick={reset}>Reset</button>}
          </div>
          <PackagePicker dark projectId={pid} onPick={addFailed} placeholder="Add a package to fail…" />
          {failed.length === 0 ? (
            <p className="mt-2 text-cv-muted">Search a package above, or select a node in the graph and choose “Fail package”.</p>
          ) : (
            <ul className="mt-2 flex flex-col gap-1" aria-label="Failed packages">
              {failed.map((id) => (
                <li key={id} className="flex items-center justify-between rounded-md border border-[#5a2a2e] bg-[#2a1b1e] px-2 py-1">
                  <button className="mono truncate text-left text-[#ffb4b6] hover:underline" onClick={() => select(pid, id)}>{lab(id)}</button>
                  <button aria-label={`Restore ${lab(id)}`} title="Restore" className="ml-2 text-[#ffb4b6]/70 hover:text-white" onClick={() => restore(id)}><X size={13} /></button>
                </li>
              ))}
            </ul>
          )}
        </div>

        {(mods.remove_edges.length > 0 || mods.mitigated.length > 0) && (
          <div className="rounded-md border border-cv-line p-2 text-cv-muted">
            <div className="mb-1 font-medium text-cv-ink">Hypothetical changes (not applied)</div>
            {mods.remove_edges.map(([a, b]) => <div key={a + b} className="mono truncate">remove {lab(a)} → {lab(b)}</div>)}
            {mods.mitigated.map((id) => <div key={id} className="mono truncate">mitigated {lab(id)}</div>)}
          </div>
        )}

        <div className="mt-auto flex flex-col gap-2 border-t border-cv-line pt-3">
          <input aria-label="Scenario name" value={name} onChange={(e) => setName(e.target.value)} placeholder="Scenario name" maxLength={200}
            className="h-7 rounded-md border border-cv-line bg-cv-bg px-2 text-[12.5px] text-cv-ink placeholder:text-cv-muted" />
          <Button variant="darkPrimary" disabled={failed.length === 0} busy={save.isPending} onClick={() => save.mutate()}><Save size={13} /> Save scenario</Button>
          {save.isError && <ErrorState dark error={save.error} />}
          {save.isSuccess && <p className="text-[#7ad3a0]">Saved. Available in Scenario Comparison.</p>}
        </div>
      </aside>

      {/* ---------------- canvas */}
      <div className="flex min-w-0 flex-1 flex-col">
        <GraphToolbar graph={graph} layout={layout} onLayout={(l) => updateSettings({ layout: l })} filter={filter} onFilter={setFilter} canvas={canvas}
          colorBy={colorBy} onColorBy={setColorBy}>
          <div className="flex items-center gap-1" role="group" aria-label="Propagation playback">
            <button aria-label="Previous step" className="grid h-7 w-7 place-items-center rounded-md border border-cv-line hover:bg-[#262d36] disabled:opacity-40" disabled={!result || play.step === 0} onClick={play.prev}><ChevronLeft size={14} /></button>
            {play.playing
              ? <button aria-label="Pause" className="grid h-7 w-7 place-items-center rounded-md border border-cv-line hover:bg-[#262d36]" onClick={play.pause}><Pause size={13} /></button>
              : <button aria-label={play.step >= play.maxDepth ? "Replay" : "Play"} className="grid h-7 w-7 place-items-center rounded-md border border-cv-line hover:bg-[#262d36] disabled:opacity-40" disabled={!result} onClick={play.play}>{play.step >= play.maxDepth && result ? <RotateCcw size={13} /> : <Play size={13} />}</button>}
            <button aria-label="Next step" className="grid h-7 w-7 place-items-center rounded-md border border-cv-line hover:bg-[#262d36] disabled:opacity-40" disabled={!result || play.step >= play.maxDepth} onClick={play.next}><ChevronRight size={14} /></button>
            <button aria-label="Show full result" className="grid h-7 w-7 place-items-center rounded-md border border-cv-line hover:bg-[#262d36] disabled:opacity-40" disabled={!result || play.step >= play.maxDepth} onClick={play.all}><SkipForward size={13} /></button>
            {result && <span className="num ml-1 text-cv-muted">step {play.step}/{play.maxDepth}</span>}
          </div>
        </GraphToolbar>
        <div className="relative min-h-0 flex-1">
          <GraphCanvas ref={canvas} graph={graph} layout={layout} filter={filter} selectedId={selected} onSelect={(id) => select(pid, id)} colorBy={colorBy}
            sim={result} playhead={result ? play.step : Infinity} label="Dependency graph with simulation result" />
          <Legend items={(["initially_failed", "directly_dependent", "indirectly_affected", "potentially_affected", "requires_runtime_verification"] as Category[]).map((c) => ({
            color: CATEGORY_COLOR[c], label: CATEGORY_LABEL[c], style: c === "potentially_affected" ? "dashed" as const : c === "requires_runtime_verification" ? "dotted" as const : c === "indirectly_affected" ? "double" as const : undefined }))} />
          {failed.length === 0 && (
            <div className="pointer-events-none absolute inset-x-0 top-6 mx-auto w-fit rounded-md border border-cv-line bg-[#1d2229e6] px-4 py-2 text-center text-cv-muted">
              No package failed yet. Select a node, then choose “Fail package” — or add one from the left panel.
            </div>
          )}
        </div>
      </div>

      {/* ---------------- results */}
      <aside aria-label="Simulation results" className="flex w-[310px] shrink-0 flex-col gap-4 overflow-y-auto border-l border-cv-line bg-cv-surface p-3 text-[12.5px]">
        {selNode && (
          <section aria-label="Selected package">
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <div className="mono truncate text-[13.5px] font-medium">{selNode.name}</div>
                <div className="mono text-cv-muted">{selNode.version ?? "version not resolved"} · {selNode.ecosystem}</div>
              </div>
              <button aria-label="Clear selection" className="text-cv-muted hover:text-cv-ink" onClick={() => select(pid, null)}><X size={14} /></button>
            </div>
            {selNode.kind === "package" && (
              <div className="mt-2 flex gap-1.5">
                {failed.includes(selNode.id)
                  ? <Button variant="dark" onClick={() => restore(selNode.id)}>Restore package</Button>
                  : <Button variant="darkDanger" onClick={() => addFailed(selNode.id)}>Fail package</Button>}
              </div>
            )}
            {selSim && (
              <div className="mt-2">
                <span className="rounded px-1.5 py-px text-[11px] font-medium" style={{ background: `${CATEGORY_COLOR[selSim.category]}26`, color: CATEGORY_COLOR[selSim.category] }}>{CATEGORY_LABEL[selSim.category]}</span>
                <span className="num ml-2 text-cv-muted">depth {selSim.depth}</span>
                {selSim.path.length > 1 && (
                  <ol className="mono mt-1.5 text-[11.5px]" aria-label="Causal path">
                    {selSim.path.map((p, i) => <li key={p} style={{ paddingLeft: i * 8 }} className="truncate">{i > 0 && "↳ "}{result?.labels[p] ?? lab(p)}</li>)}
                  </ol>
                )}
              </div>
            )}
            {result && !selSim && selNode.kind === "package" && <p className="mt-2 text-cv-muted">Unaffected by this scenario.</p>}
          </section>
        )}

        <section aria-label="Impact">
          <h2 className="mb-1 text-[11.5px] font-semibold uppercase tracking-wide text-cv-muted">Impact</h2>
          {simQ.isError && <ErrorState dark error={simQ.error} retry={() => simQ.refetch()} />}
          {failed.length === 0 && <p className="text-cv-muted">Results appear here as soon as a package fails.</p>}
          {failed.length > 0 && simQ.isLoading && <Loading dark label="Simulating…" />}
          {m && (
            <dl>
              <Metric label="Total packages" value={m.total_packages} />
              <Metric label="Initially failed" value={m.initially_failed} tone="bad" />
              <Metric label="Directly affected" value={m.directly_affected} tone="warn" hint={result?.metric_definitions.directly_affected} />
              <Metric label="Indirectly affected" value={m.indirectly_affected} hint={result?.metric_definitions.indirectly_affected} />
              <Metric label="Total potentially affected" value={m.total_potentially_affected} tone={m.total_potentially_affected ? "warn" : undefined} hint={result?.metric_definitions.total_potentially_affected} />
              <Metric label="Impact" value={`${m.impact_percent}%`} hint={result?.metric_definitions.impact_percent} />
              <Metric label="Max propagation depth" value={m.max_depth} />
              <Metric label="Affected dependency edges" value={m.affected_edges} hint={result?.metric_definitions.affected_edges} />
              <Metric label="Critical packages affected" value={m.critical_affected} tone={m.critical_affected ? "bad" : undefined} hint={result?.metric_definitions.critical_affected} />
              <Metric label="Entry modules affected" value={m.entry_modules_affected} hint={result?.metric_definitions.entry_modules_affected} />
              <Metric label="Application" value={m.application_affected ? CATEGORY_LABEL[m.application_category as Category] : "Not reached"} />
            </dl>
          )}
          {result && (
            <ul className="mt-2 flex flex-wrap gap-1.5">
              {(Object.keys(CATEGORY_LABEL) as Category[]).filter((c) => result.metrics.category_counts[c] > 0).map((c) => (
                <li key={c}><span className="rounded px-1.5 py-px text-[11px]" style={{ background: `${CATEGORY_COLOR[c]}26`, color: CATEGORY_COLOR[c] }}>{CATEGORY_LABEL[c]} <span className="num">{result.metrics.category_counts[c]}</span></span></li>
              ))}
            </ul>
          )}
          {result?.hypothetical && <p className="mt-2"><Tag tone="warn">hypothetical changes applied</Tag></p>}
        </section>

        {result && (
          <section aria-label="Event timeline">
            <h2 className="mb-1 text-[11.5px] font-semibold uppercase tracking-wide text-cv-muted">Propagation timeline</h2>
            <ol className="relative border-l border-cv-line pl-3">
              {result.timeline.map((t) => (
                <motion.li key={t.step} animate={{ opacity: t.step <= play.step ? 1 : 0.35 }} transition={{ duration: 0.2 }} className="mb-2">
                  <span className="absolute -left-[3px] mt-1.5 h-1.5 w-1.5 rounded-full bg-cv-muted" aria-hidden />
                  <div className="text-cv-muted">{t.step === 0 ? "Failure" : `Hop ${t.step}`} · <span className="num">{t.packages.length}</span> package{t.packages.length === 1 ? "" : "s"}</div>
                  <div className="mono text-[11.5px] leading-snug">
                    {t.labels.slice(0, 5).join(", ")}{t.labels.length > 5 && <span className="text-cv-muted"> +{t.labels.length - 5} more</span>}
                  </div>
                </motion.li>
              ))}
            </ol>
            <p className="num text-cv-muted">{revealed.length} of {result.sequence.length} events shown</p>
          </section>
        )}

        {result && (
          <p className="mt-auto border-t border-cv-line pt-2 text-[11.5px] leading-snug text-cv-muted">
            {result.note} Algorithm: reverse-edge BFS, {result.stats.nodes_processed} node visits / {result.stats.edges_examined} edge checks (O(V+E)).
          </p>
        )}
      </aside>
    </div>
  );
}

export default function Simulator() {
  return (
    <div className="dark-zone h-full bg-cv-bg text-cv-ink">
      <ProjectGate dark>{(p) => <SimulatorBody key={p.id} project={p} />}</ProjectGate>
    </div>
  );
}
