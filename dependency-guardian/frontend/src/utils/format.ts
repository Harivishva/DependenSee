import type { Category, DepType } from "../types/api";

export const label = (n: { name: string; version: string | null }) => (n.version ? `${n.name}@${n.version}` : n.name);

export const pct = (v: number) => `${v.toFixed(v % 1 === 0 ? 0 : 1)}%`;

export function when(iso: string | null | undefined): string {
  if (!iso) return "never";
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? "unknown" : d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

export function bytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}

export const CATEGORY_LABEL: Record<Category, string> = {
  initially_failed: "Initially failed",
  directly_dependent: "Directly dependent",
  indirectly_affected: "Indirectly affected",
  potentially_affected: "Potentially affected",
  requires_runtime_verification: "Requires runtime verification",
};

export const CATEGORY_COLOR: Record<Category, string> = {
  initially_failed: "#e5484d",
  directly_dependent: "#f5a524",
  indirectly_affected: "#c98a2e",
  potentially_affected: "#8f98a6",
  requires_runtime_verification: "#6f8fbf",
};

export const DEP_TYPE_LABEL: Record<DepType, string> = {
  runtime: "Runtime",
  build: "Build",
  peer: "Peer",
  optional: "Optional",
  dev: "Development",
};

export const SEVERITY_COLOR: Record<string, string> = {
  CRITICAL: "#b42318",
  HIGH: "#d03238",
  MEDIUM: "#b7791f",
  LOW: "#5f7ea8",
  UNKNOWN: "#9aa1ab",
};

export const LABEL_TEXT: Record<string, string> = {
  verified_compatible: "Verified compatible",
  potential_alternative: "Potential alternative",
  compatibility_unknown: "Compatibility unknown",
  incompatible: "Incompatible",
};

export function download(filename: string, content: string, mime = "application/json") {
  const url = URL.createObjectURL(new Blob([content], { type: mime }));
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
