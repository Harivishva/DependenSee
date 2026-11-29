import { FileUp, X } from "lucide-react";
import { useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Button, ErrorState, Field, inputCls, Notice, PageHeader, Section } from "../components/ui";
import { useUpload } from "../hooks/queries";
import { bytes } from "../utils/format";

const ACCEPT = ".json,.txt,.toml,.lock,.xml,.gradle,.kts,.zip";

export function ImportPanel({ onDone }: { onDone?: () => void }) {
  const [files, setFiles] = useState<File[]>([]);
  const [name, setName] = useState("");
  const [drag, setDrag] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const upload = useUpload();

  const add = (list: FileList | null) => {
    if (!list) return;
    setFiles((cur) => {
      const merged = [...cur];
      for (const f of Array.from(list)) if (!merged.some((m) => m.name === f.name && m.size === f.size)) merged.push(f);
      return merged;
    });
    upload.reset();
  };

  const submit = () => upload.mutate({ files, name }, { onSuccess: () => { setFiles([]); setName(""); onDone?.(); } });

  return (
    <div>
      <div
        onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
        onDragLeave={() => setDrag(false)}
        onDrop={(e) => { e.preventDefault(); setDrag(false); add(e.dataTransfer.files); }}
        className={`flex flex-col items-center gap-2 rounded-md border border-dashed px-4 py-8 text-center ${drag ? "border-accent bg-accent-soft" : "border-line bg-surface"}`}
      >
        <FileUp size={20} strokeWidth={1.5} className="text-muted" aria-hidden />
        <div className="text-[13px]">Drop manifests or a ZIP project here</div>
        <Button onClick={() => input.current?.click()}>Choose files</Button>
        <input ref={input} type="file" multiple accept={ACCEPT} aria-label="Choose manifest files" className="sr-only"
          onChange={(e) => { add(e.target.files); e.target.value = ""; }} />
        <div className="text-[11.5px] text-muted">
          package.json · package-lock.json · requirements.txt · pyproject.toml · poetry.lock · pom.xml · build.gradle · .zip
        </div>
      </div>

      {files.length > 0 && (
        <ul className="mt-3 divide-y divide-line rounded-md border border-line bg-surface" aria-label="Selected files">
          {files.map((f) => (
            <li key={f.name + f.size} className="flex items-center justify-between px-3 py-1.5">
              <span><span className="mono">{f.name}</span> <span className="text-muted num">· {bytes(f.size)}</span></span>
              <button aria-label={`Remove ${f.name}`} className="text-muted hover:text-ink" onClick={() => setFiles(files.filter((x) => x !== f))}><X size={14} /></button>
            </li>
          ))}
        </ul>
      )}

      <div className="mt-3 flex items-end gap-3">
        <Field label="Project name (optional)">
          <input className={`${inputCls} w-64`} value={name} maxLength={100} onChange={(e) => setName(e.target.value)} placeholder="Defaults to the first file name" />
        </Field>
        <Button variant="primary" disabled={files.length === 0} busy={upload.isPending} onClick={submit}>Import and analyse</Button>
      </div>

      {upload.isError && <div className="mt-3"><ErrorState error={upload.error} /></div>}
      {upload.isSuccess && (
        <Notice tone="ok" className="mt-3">
          Imported <b>{upload.data.name}</b>: {upload.data.package_count} packages, {upload.data.edge_count} dependency edges.
          {upload.data.warnings.length > 0 && (
            <ul className="mt-1.5 list-disc pl-5 text-ink/80">{upload.data.warnings.slice(0, 5).map((w) => <li key={w}>{w}</li>)}</ul>
          )}
        </Notice>
      )}
      <p className="mt-3 text-[12px] text-muted">
        Uploaded files are parsed as text only. Nothing is executed, no packages are installed, and archives are checked for unsafe paths, links and oversized content.
      </p>
    </div>
  );
}

export default function ProjectImport() {
  const navigate = useNavigate();
  return (
    <div className="p-6">
      <PageHeader title="Import project" description="Extract dependencies from existing manifests. A lockfile gives a resolved transitive tree; a manifest alone gives only declared dependencies." />
      <Section>
        <ImportPanel onDone={() => navigate("/")} />
      </Section>
      <Section title="What each file provides">
        <table className="dg">
          <thead><tr><th>Ecosystem</th><th>Files</th><th>Result</th></tr></thead>
          <tbody>
            <tr><td>JavaScript / TypeScript</td><td className="mono">package.json</td><td>Declared direct dependencies (runtime, dev, optional, peer)</td></tr>
            <tr><td /><td className="mono">package-lock.json</td><td>Resolved transitive tree (lockfile v1–v3)</td></tr>
            <tr><td>Python</td><td className="mono">requirements*.txt, pyproject.toml</td><td>Declared direct dependencies (PEP 621 and Poetry)</td></tr>
            <tr><td /><td className="mono">poetry.lock</td><td>Resolved transitive tree</td></tr>
            <tr><td>Java</td><td className="mono">pom.xml, build.gradle(.kts)</td><td>Declared dependencies only; transitives are not resolved</td></tr>
            <tr><td>Any</td><td className="mono">*.dg-graph.json</td><td>Pre-normalised graph (used by the synthetic samples)</td></tr>
          </tbody>
        </table>
      </Section>
    </div>
  );
}
