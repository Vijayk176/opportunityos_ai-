"use client";

import type { ReactNode } from "react";
import {
  Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";

import type { PlatformAnalytics } from "@/lib/types";

const AXIS_TICK = { fill: "var(--muted-foreground)", fontSize: 12 };
const weekLabel = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short" });
const fmtWeek = (iso: string) => weekLabel.format(new Date(`${iso}T00:00:00`));

type TipRow = { name?: string | number; value?: number | string; color?: string };

function ChartTooltip({ active, payload, label, unit }: {
  active?: boolean; payload?: TipRow[]; label?: string | number; unit?: string;
}) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-md border bg-card px-3 py-2 text-sm shadow-sm">
      <p className="mb-1 font-medium">{label}</p>
      {payload.map((p) => (
        <p key={String(p.name)} className="flex items-center gap-2 text-muted-foreground">
          <span aria-hidden className="inline-block size-2.5 rounded-sm" style={{ background: p.color }} />
          {p.name}: <span className="font-medium text-foreground tabular-nums">{p.value}</span>
          {unit ? ` ${unit}` : ""}
        </p>
      ))}
    </div>
  );
}

/** Every chart has the same numbers as a table one click away (identity is never colour alone). */
function TableView({ caption, head, rows }: { caption: string; head: string[]; rows: (string | number)[][] }) {
  return (
    <details className="text-sm">
      <summary className="cursor-pointer text-muted-foreground hover:text-foreground">Show as table</summary>
      <div className="mt-2 overflow-x-auto">
        <table className="w-full text-left">
          <caption className="sr-only">{caption}</caption>
          <thead>
            <tr className="border-b">
              {head.map((h) => <th key={h} scope="col" className="py-1 pr-4 font-medium">{h}</th>)}
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i} className="border-b last:border-0">
                {r.map((c, j) => <td key={j} className={`py-1 pr-4 ${j > 0 ? "tabular-nums" : ""}`}>{c}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

/** HTML legend in series order (Recharts' own legend re-sorts items alphabetically). */
function SeriesLegend({ series, shape }: { series: readonly { name: string; color: string }[]; shape: "line" | "square" }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
      {series.map((s) => (
        <li key={s.name} className="flex items-center gap-1.5">
          <span aria-hidden className={shape === "line" ? "h-0.5 w-4 rounded" : "size-2.5 rounded-sm"}
                style={{ background: s.color }} />
          {s.name}
        </li>
      ))}
    </ul>
  );
}

function Frame({ children, height = "h-64" }: { children: ReactNode; height?: string }) {
  return <div className={`${height} w-full`} aria-hidden>{children}</div>;
}

const ACTIVITY = [
  { key: "new_students", name: "New students", color: "var(--series-1)" },
  { key: "applications_started", name: "Applications started", color: "var(--series-2)" },
  { key: "applications_submitted", name: "Applications submitted", color: "var(--series-3)" },
] as const;

export function WeeklyActivityChart({ weekly }: { weekly: PlatformAnalytics["weekly"] }) {
  const data = weekly.map((w) => ({ ...w, label: fmtWeek(w.week_start) }));
  return (
    <figure className="flex flex-col gap-2">
      <SeriesLegend series={ACTIVITY} shape="line" />
      <Frame>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 8, right: 16, bottom: 0, left: -16 }}>
            <CartesianGrid vertical={false} stroke="var(--border)" />
            <XAxis dataKey="label" tick={AXIS_TICK} axisLine={false} tickLine={false} interval="preserveStartEnd" />
            <YAxis allowDecimals={false} tick={AXIS_TICK} axisLine={false} tickLine={false} />
            <Tooltip content={<ChartTooltip />} cursor={{ stroke: "var(--muted-foreground)", strokeDasharray: "3 3" }} />
            {ACTIVITY.map((s) => (
              <Line key={s.key} type="linear" dataKey={s.key} name={s.name} stroke={s.color} strokeWidth={2}
                    dot={false} activeDot={{ r: 4, stroke: "var(--card)", strokeWidth: 2 }} isAnimationActive={false} />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </Frame>
      <TableView caption="Weekly activity" head={["Week of", ...ACTIVITY.map((a) => a.name), "Students in total"]}
                 rows={data.map((w) => [w.label, w.new_students, w.applications_started, w.applications_submitted,
                                        w.total_students])} />
    </figure>
  );
}

const CATEGORY = [
  { key: "open", name: "Open", color: "var(--series-1)" },
  { key: "expired", name: "Deadline passed", color: "var(--series-2)" },
  { key: "in_preparation", name: "Draft or in review", color: "var(--series-3)" },
] as const;

export function CategoryChart({ rows }: { rows: PlatformAnalytics["listings_by_category"] }) {
  const height = Math.max(160, rows.length * 34 + 56);
  return (
    <figure className="flex flex-col gap-2">
      <SeriesLegend series={CATEGORY} shape="square" />
      <div style={{ height }} className="w-full" aria-hidden>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 16, bottom: 4, left: 8 }} barCategoryGap={8}>
            <CartesianGrid horizontal={false} stroke="var(--border)" />
            <XAxis type="number" allowDecimals={false} tick={AXIS_TICK} axisLine={false} tickLine={false} />
            <YAxis type="category" dataKey="category" width={150} tick={AXIS_TICK} axisLine={false} tickLine={false} />
            <Tooltip content={<ChartTooltip unit="listings" />} cursor={{ fill: "var(--secondary)" }} />
            {CATEGORY.map((s, i) => (
              <Bar key={s.key} dataKey={s.key} name={s.name} stackId="listings" fill={s.color} maxBarSize={18}
                   stroke="var(--card)" strokeWidth={2} isAnimationActive={false}
                   radius={i === CATEGORY.length - 1 ? [0, 4, 4, 0] : 0} />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>
      <TableView caption="Listings by category" head={["Category", ...CATEGORY.map((c) => c.name)]}
                 rows={rows.map((r) => [r.category, r.open, r.expired, r.in_preparation])} />
    </figure>
  );
}

export function DeadlinesChart({ weeks }: { weeks: PlatformAnalytics["deadlines_by_week"] }) {
  const data = weeks.map((w) => ({ label: fmtWeek(w.week_start), Closing: w.closing }));
  return (
    <figure className="flex flex-col gap-2">
      <Frame height="h-56">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -16 }} barCategoryGap={10}>
            <CartesianGrid vertical={false} stroke="var(--border)" />
            <XAxis dataKey="label" tick={AXIS_TICK} axisLine={false} tickLine={false} />
            <YAxis allowDecimals={false} tick={AXIS_TICK} axisLine={false} tickLine={false} />
            <Tooltip content={<ChartTooltip unit="deadlines" />} cursor={{ fill: "var(--secondary)" }} />
            <Bar dataKey="Closing" fill="var(--chart-1)" radius={[4, 4, 0, 0]} maxBarSize={28} isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </Frame>
      <TableView caption="Published deadlines per week" head={["Week of", "Deadlines"]}
                 rows={data.map((d) => [d.label, d.Closing])} />
    </figure>
  );
}
