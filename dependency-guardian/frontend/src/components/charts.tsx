import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

const AXIS = { fontSize: 11, fill: "#777d87" };
const GRID = "#e7e9ed";

export interface Datum { name: string; value: number; color?: string }

export function BarsH({ data, height, color = "#315eab", unit = "" }: { data: Datum[]; height?: number; color?: string; unit?: string }) {
  const h = height ?? Math.max(90, data.length * 24 + 24);
  return (
    <div style={{ height: h }} role="img" aria-label={`Bar chart: ${data.map((d) => `${d.name} ${d.value}${unit}`).join(", ")}`}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} layout="vertical" margin={{ left: 4, right: 16, top: 2, bottom: 2 }}>
          <CartesianGrid horizontal={false} stroke={GRID} />
          <XAxis type="number" tick={AXIS} axisLine={false} tickLine={false} allowDecimals={false} />
          <YAxis type="category" dataKey="name" tick={AXIS} width={118} axisLine={false} tickLine={false} />
          <Tooltip cursor={{ fill: "#f1f3f5" }} formatter={(v) => [`${v}${unit}`, ""]} separator="" contentStyle={{ fontSize: 12, borderRadius: 6, border: "1px solid #e7e9ed", boxShadow: "none" }} />
          <Bar dataKey="value" radius={[0, 2, 2, 0]} barSize={12} isAnimationActive={false}>
            {data.map((d, i) => <Cell key={i} fill={d.color ?? color} />)}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function BarsV({ data, height = 150, color = "#315eab", unit = "" }: { data: Datum[]; height?: number; color?: string; unit?: string }) {
  return (
    <div style={{ height }} role="img" aria-label={`Bar chart: ${data.map((d) => `${d.name} ${d.value}${unit}`).join(", ")}`}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ left: -14, right: 8, top: 4, bottom: 0 }}>
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis dataKey="name" tick={AXIS} axisLine={false} tickLine={false} interval={0} />
          <YAxis tick={AXIS} axisLine={false} tickLine={false} allowDecimals={false} />
          <Tooltip cursor={{ fill: "#f1f3f5" }} formatter={(v) => [`${v}${unit}`, ""]} separator="" contentStyle={{ fontSize: 12, borderRadius: 6, border: "1px solid #e7e9ed", boxShadow: "none" }} />
          <Bar dataKey="value" radius={[2, 2, 0, 0]} maxBarSize={28} isAnimationActive={false}>
            {data.map((d, i) => <Cell key={i} fill={d.color ?? color} />)}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
