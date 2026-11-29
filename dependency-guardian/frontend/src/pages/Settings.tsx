import { useQuery } from "@tanstack/react-query";
import { Button, Field, Notice, PageHeader, Section } from "../components/ui";
import { LAYOUTS } from "../features/graph/Toolbar";
import { api } from "../services/api";
import { DEFAULT_SETTINGS, useApp } from "../stores/appStore";

export default function SettingsPage() {
  const settings = useApp((s) => s.settings);
  const update = useApp((s) => s.updateSettings);
  const reset = useApp((s) => s.resetSettings);
  const health = useQuery({ queryKey: ["health"], queryFn: api.health, retry: false });
  return (
    <div className="p-6">
      <PageHeader title="Settings" description="Preferences are stored in this browser only." />
      <Section title="Connectivity">
        <label className="flex cursor-pointer items-start gap-2.5">
          <input type="checkbox" className="mt-0.5 accent-[#315eab]" checked={settings.offline} onChange={(e) => update({ offline: e.target.checked })} />
          <span><b>Offline mode</b><span className="block text-muted">Vulnerability scans never contact OSV.dev; only the last stored results are shown, clearly marked as possibly outdated. Everything else works offline.</span></span>
        </label>
        <p className="mt-3 text-[12px] text-muted">
          API status:{" "}
          {health.isLoading ? "checking…" : health.isError ? <span className="text-bad">unreachable</span> : <span className="text-ok">online · v{health.data?.version}</span>}
        </p>
      </Section>
      <Section title="Graph">
        <Field label="Default layout">
          <select className="h-7 w-56 rounded-md border border-line bg-surface px-2 text-[12.5px] text-ink" value={settings.layout} onChange={(e) => update({ layout: e.target.value as typeof settings.layout })}>
            {LAYOUTS.map((l) => <option key={l.id} value={l.id}>{l.label}</option>)}
          </select>
        </Field>
      </Section>
      <Section title="Criticality model">
        <Notice className="max-w-xl">Weights and the critical threshold are adjusted on the Criticality page and shared with every analysis that uses them. Current weights: direct {settings.weights.w_direct}, transitive {settings.weights.w_transitive}, modules {settings.weights.w_modules}, structural {settings.weights.w_structural}; threshold {settings.threshold}.</Notice>
      </Section>
      <Button onClick={reset}>Reset all preferences</Button>
      <p className="mt-2 text-[11.5px] text-muted">Defaults: layout {DEFAULT_SETTINGS.layout}, online scans, threshold {DEFAULT_SETTINGS.threshold}.</p>
    </div>
  );
}
