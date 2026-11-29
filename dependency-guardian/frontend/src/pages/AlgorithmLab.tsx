import { useMutation } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Button, ErrorState, Field, inputCls, Loading, Notice, PageHeader, Section } from "../components/ui";
import { useBenchmarkCatalog } from "../hooks/queries";
import { api } from "../services/api";
import type { BenchmarkResult } from "../types/api";
import { download } from "../utils/format";

const COLORS = ["#315eab", "#b7791f", "#2f8f5b", "#777d87", "#d03238", "#6f8fbf", "#8a5fb0"];
const GRAPH_SIZES = [100, 250, 500, 1000, 2000, 4000];
const ARRAY_SIZES = [250, 500, 1000, 2000, 4000, 8000];

export default function AlgorithmLab() {
  const cat = useBenchmarkCatalog();
  const [suite, setSuite] = useState("traversal");
  const [algos, setAlgos] = useState<string[]>([]);
  const [sizes, setSizes] = useState<number[]>([250, 500, 1000]);
  const [repeats, setRepeats] = useState(5);
  const [density, setDensity] = useState(3);
  const [seed, setSeed] = useState(42);
  const [pattern, setPattern] = useState("random");
  const [backEdges, setBackEdges] = useState(0.05);
  const run = useMutation({
    mutationFn: () => api.runBenchmark({ suite, algorithms: algos.length ? algos : undefined, sizes, repeats, density, seed, pattern, back_edge_fraction: backEdges, measure_memory: true }),
  });
  const s = cat.data?.suites.find((x) => x.id === suite);
  const graphSuite = ["traversal", "cycles", "propagation"].includes(suite);
  useEffect(() => { setAlgos([]); setSizes([250, 500, 1000]); run.reset(); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [suite]);

  const result: BenchmarkResult | undefined = run.data;
  const series = useMemo(() => {
    if (!result) return { data: [] as Record<string, number>[], names: [] as { id: string; label: string }[] };
    const names = [...new Map(result.rows.filter((r) => r.median_ms !== undefined).map((r) => [r.algorithm, r.label])).entries()].map(([id, label]) => ({ id, label }));
    const data = result.sizes.map((n) => {
      const row: Record<string, number> = { size: n };
      for (const r of result.rows) if (r.size === n && r.median_ms !== undefined) row[r.algorithm] = r.median_ms;
      return row;
    });
    return { data, names };
  }, [result]);

  if (cat.isLoading) return <div className="p-6"><Loading /></div>;
  if (cat.isError) return <div className="p-6"><ErrorState error={cat.error} retry={() => cat.refetch()} /></div>;
  const presets = graphSuite ? GRAPH_SIZES : ARRAY_SIZES;
  const opCols = result ? [...new Set(result.rows.flatMap((r) => Object.keys(r.operations ?? {})))] : [];

  return (
    <div className="p-6">
      <PageHeader title="Algorithm laboratory" description="Run the project's own data structures and algorithms on deterministic inputs. Measured time is empirical; theoretical complexity describes growth." />
      <div className="grid gap-10 xl:grid-cols-[320px_minmax(0,1fr)]">
        <form aria-label="Benchmark configuration" onSubmit={(e) => { e.preventDefault(); run.mutate(); }} className="flex flex-col gap-4">
          <Field label="Suite">
            <select className={inputCls} value={suite} onChange={(e) => setSuite(e.target.value)} aria-label="Suite">
              {cat.data!.suites.map((x) => <option key={x.id} value={x.id}>{x.title}</option>)}
            </select>
          </Field>
          <p className="-mt-2 text-[11.5px] text-muted">Input: {s?.input}</p>
          <fieldset>
            <legend className="mb-1 text-[12px] text-muted">Algorithms <span className="text-[11.5px]">(none ticked = all)</span></legend>
            {s?.algorithms.map((a) => (
              <label key={a.id} className="flex cursor-pointer items-baseline gap-2 py-0.5">
                <input type="checkbox" className="accent-[#315eab]" checked={algos.includes(a.id)} onChange={() => setAlgos((c) => (c.includes(a.id) ? c.filter((x) => x !== a.id) : [...c, a.id]))} />
                <span>{a.label} <span className="mono text-muted">{a.time}</span></span>
              </label>
            ))}
          </fieldset>
          <fieldset>
            <legend className="mb-1 text-[12px] text-muted">{graphSuite ? "Graph nodes" : "Input size"}</legend>
            <div className="flex flex-wrap gap-x-3 gap-y-1">
              {presets.map((n) => (
                <label key={n} className="flex cursor-pointer items-center gap-1"><input type="checkbox" className="accent-[#315eab]" checked={sizes.includes(n)}
                  onChange={() => setSizes((c) => (c.includes(n) ? c.filter((x) => x !== n) : [...c, n].sort((a, b) => a - b)))} /><span className="num">{n}</span></label>
              ))}
            </div>
          </fieldset>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Repeats"><input type="number" min={1} max={30} className={inputCls} value={repeats} onChange={(e) => setRepeats(Number(e.target.value))} /></Field>
            <Field label="Seed"><input type="number" className={inputCls} value={seed} onChange={(e) => setSeed(Number(e.target.value))} /></Field>
            {graphSuite && <Field label="Density (avg out-degree)"><input type="number" min={0.5} max={20} step={0.5} className={inputCls} value={density} onChange={(e) => setDensity(Number(e.target.value))} /></Field>}
            {suite === "cycles" && <Field label="Back-edge fraction"><input type="number" min={0} max={0.5} step={0.01} className={inputCls} value={backEdges} onChange={(e) => setBackEdges(Number(e.target.value))} /></Field>}
            {suite === "sorting" && (
              <Field label="Input pattern"><select className={inputCls} value={pattern} onChange={(e) => setPattern(e.target.value)}>{cat.data!.patterns.map((p) => <option key={p}>{p}</option>)}</select></Field>
            )}
          </div>
          <Button type="submit" variant="primary" busy={run.isPending} disabled={sizes.length === 0}>Run benchmark</Button>
          {run.isError && <ErrorState error={run.error} />}
          <p className="text-[11.5px] text-muted">{cat.data!.note} Limits: up to {cat.data!.limits.max_graph_nodes} graph nodes / {cat.data!.limits.max_sort_size} items, {cat.data!.limits.max_runtime_seconds}s budget.</p>
        </form>

        <div>
          {run.isPending && <Loading label="Running repeated timed trials…" />}
          {!result && !run.isPending && <p className="py-10 text-muted">Configure a suite and press “Run benchmark”. Inputs are generated deterministically from the seed, so results are reproducible.</p>}
          {result && (
            <>
              {result.truncated && <Notice tone="warn" className="mb-3">The time budget ran out; later rows were skipped.</Notice>}
              <Section title="Median time by input size" aside={<span className="num">{result.repeats} runs each · {result.elapsed_seconds}s total</span>}>
                <div style={{ height: 260 }} role="img" aria-label="Line chart of median milliseconds per input size for each algorithm">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={series.data} margin={{ left: 0, right: 16, top: 8, bottom: 0 }}>
                      <CartesianGrid stroke="#e7e9ed" vertical={false} />
                      <XAxis dataKey="size" tick={{ fontSize: 11, fill: "#777d87" }} axisLine={false} tickLine={false} />
                      <YAxis tick={{ fontSize: 11, fill: "#777d87" }} axisLine={false} tickLine={false} unit=" ms" width={62} />
                      <Tooltip contentStyle={{ fontSize: 12, borderRadius: 6, border: "1px solid #e7e9ed", boxShadow: "none" }} formatter={(v) => `${Number(v).toFixed(3)} ms`} labelFormatter={(l) => `n = ${l}`} />
                      <Legend wrapperStyle={{ fontSize: 11.5 }} />
                      {series.names.map((n, i) => <Line key={n.id} name={n.label} dataKey={n.id} stroke={COLORS[i % COLORS.length]} strokeWidth={1.75} dot={{ r: 2.5 }} isAnimationActive={false} connectNulls />)}
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </Section>
              <Section title="Measurements" aside={<Button onClick={() => download(`benchmark-${result.suite}.json`, JSON.stringify(result, null, 2))}>Export JSON</Button>}>
                <div className="overflow-x-auto">
                  <table className="dg" aria-label="Benchmark results">
                    <thead><tr><th>Algorithm</th><th className="text-right">n</th>{graphSuite && <th className="text-right">edges</th>}<th className="text-right">median ms</th><th className="text-right">min</th><th className="text-right">mean</th><th className="text-right">σ</th><th className="text-right">peak KB</th>{opCols.map((c) => <th key={c} className="text-right">{c.replace("_", " ")}</th>)}<th>Time</th><th>Space</th><th>Growth ×(measured / predicted)</th></tr></thead>
                    <tbody>
                      {result.rows.map((r, i) => r.skipped ? (
                        <tr key={i}><td>{r.label}</td><td className="num text-right">{r.size}</td><td colSpan={9 + opCols.length} className="text-muted">{r.skipped}</td></tr>
                      ) : (
                        <tr key={i}>
                          <td>{r.label}</td><td className="num text-right">{r.size}</td>{graphSuite && <td className="num text-right">{r.edges}</td>}
                          <td className="num text-right font-medium">{r.median_ms?.toFixed(3)}</td><td className="num text-right">{r.min_ms?.toFixed(3)}</td><td className="num text-right">{r.mean_ms?.toFixed(3)}</td>
                          <td className="num text-right">{r.stdev_ms?.toFixed(3)}</td><td className="num text-right">{r.peak_memory_kb ?? "—"}</td>
                          {opCols.map((c) => <td key={c} className="num text-right">{r.operations?.[c] ?? "—"}</td>)}
                          <td className="mono whitespace-nowrap">{r.time_complexity}</td><td className="mono whitespace-nowrap">{r.space_complexity}</td>
                          <td className="num whitespace-nowrap">{r.growth ? `×${r.growth.measured_ratio} / ×${r.growth.predicted_ratio} (from ${r.growth.from_size})` : "—"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Section>
              <ul className="list-disc space-y-1 pl-5 text-[11.5px] text-muted">{result.notes.map((n) => <li key={n}>{n}</li>)}</ul>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
