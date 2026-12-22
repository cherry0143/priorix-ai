import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { formatDate, type DatePreferences } from "@/lib/date-utils";
import { plural } from "@/lib/formatters";
import { ChartTip } from "./priority-split";

export function ActivityChart({ data, prefs, height = 176 }: { data: { day: string; count: number }[]; prefs: DatePreferences; height?: number }) {
  const label = (day: string) => formatDate(`${day}T12:00:00Z`, { ...prefs, timeZone: "UTC" });
  const peak = data.reduce((best, d) => (d.count > best.count ? d : best), data[0]!);
  return (
    <figure aria-label={`Emails received per day from ${label(data[0]!.day)} to ${label(data.at(-1)!.day)}. Busiest day: ${label(peak.day)} with ${plural(peak.count, "email")}.`}>
      <ResponsiveContainer width="100%" height={height}>
        <AreaChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: -20 }} accessibilityLayer={false}>
          <CartesianGrid vertical={false} stroke="var(--border)" />
          <XAxis dataKey="day" tickFormatter={label} tick={{ fill: "var(--muted)", fontSize: 12 }} tickLine={false} axisLine={{ stroke: "var(--border)" }} minTickGap={48} tickMargin={8} />
          <YAxis allowDecimals={false} tick={{ fill: "var(--muted)", fontSize: 12 }} tickLine={false} axisLine={false} tickCount={4} />
          <Tooltip cursor={{ stroke: "var(--border-strong)" }} content={({ payload }) => { const d = payload?.[0]?.payload as { day: string; count: number } | undefined; return d ? <ChartTip title={label(d.day)} lines={[plural(d.count, "email")]} /> : null; }} />
          <Area type="linear" dataKey="count" stroke="var(--primary)" strokeWidth={2} fill="var(--primary)" fillOpacity={0.1} animationDuration={400} activeDot={{ r: 4, stroke: "var(--surface)", strokeWidth: 2 }} />
        </AreaChart>
      </ResponsiveContainer>
    </figure>
  );
}
