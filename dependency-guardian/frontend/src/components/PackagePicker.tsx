import { Search } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../services/api";

interface Props {
  projectId: number | null;
  onPick: (id: string) => void;
  placeholder?: string;
  dark?: boolean;
  clearOnPick?: boolean;
  className?: string;
  ariaLabel?: string;
}

/** Debounced package search backed by the API; keyboard accessible (arrows, Enter, Escape). */
export function PackagePicker({ projectId, onPick, placeholder = "Search packages", dark = false, clearOnPick = true, className = "", ariaLabel }: Props) {
  const [q, setQ] = useState("");
  const [debounced, setDebounced] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const listId = useId();
  const root = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const t = setTimeout(() => setDebounced(q.trim()), 160);
    return () => clearTimeout(t);
  }, [q]);
  useEffect(() => {
    const close = (e: MouseEvent) => { if (!root.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);

  const res = useQuery({
    queryKey: ["search", projectId, debounced],
    queryFn: () => api.search(projectId!, debounced),
    enabled: projectId !== null && debounced.length > 0,
  });
  const hits = res.data ?? [];

  const pick = (id: string) => {
    onPick(id);
    setOpen(false);
    if (clearOnPick) setQ("");
  };

  const colors = dark
    ? { input: "border-cv-line bg-cv-bg text-cv-ink placeholder:text-cv-muted", pop: "border-cv-line bg-cv-surface text-cv-ink", hover: "bg-[#2a323c]", muted: "text-cv-muted" }
    : { input: "border-line bg-surface text-ink placeholder:text-muted", pop: "border-line bg-surface text-ink shadow-sm", hover: "bg-hover", muted: "text-muted" };

  return (
    <div ref={root} className={`relative ${className}`}>
      <Search size={13} className={`pointer-events-none absolute left-2 top-2 ${colors.muted}`} aria-hidden />
      <input
        role="combobox"
        aria-expanded={open && debounced.length > 0}
        aria-controls={listId}
        aria-label={ariaLabel ?? placeholder}
        aria-autocomplete="list"
        value={q}
        placeholder={placeholder}
        disabled={projectId === null}
        onChange={(e) => { setQ(e.target.value); setOpen(true); setActive(0); }}
        onFocus={() => setOpen(true)}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(a + 1, hits.length - 1)); }
          else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
          else if (e.key === "Enter" && hits[active]) { e.preventDefault(); pick(hits[active].id); }
          else if (e.key === "Escape") setOpen(false);
        }}
        className={`h-7 w-full rounded-md border pl-7 pr-2 text-[12.5px] ${colors.input}`}
      />
      {open && debounced.length > 0 && (
        <ul id={listId} role="listbox" className={`absolute z-30 mt-1 max-h-64 w-full min-w-[220px] overflow-auto rounded-md border py-1 text-[12.5px] ${colors.pop}`}>
          {res.isLoading && <li className={`px-2.5 py-1.5 ${colors.muted}`}>Searching…</li>}
          {!res.isLoading && hits.length === 0 && <li className={`px-2.5 py-1.5 ${colors.muted}`}>No package matches “{debounced}”</li>}
          {hits.map((h, i) => (
            <li
              key={h.id}
              role="option"
              aria-selected={i === active}
              onMouseDown={(e) => { e.preventDefault(); pick(h.id); }}
              onMouseEnter={() => setActive(i)}
              className={`flex cursor-pointer items-center justify-between gap-2 px-2.5 py-1.5 ${i === active ? colors.hover : ""}`}
            >
              <span className="mono truncate">{h.name}</span>
              <span className={`mono shrink-0 ${colors.muted}`}>{h.version ?? "—"}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
