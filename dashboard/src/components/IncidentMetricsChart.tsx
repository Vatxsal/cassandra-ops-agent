"use client";

import { Line, LineChart, ReferenceLine, ResponsiveContainer, XAxis, YAxis } from "recharts";

import { formatTime } from "@/lib/format";
import { useMetrics } from "@/lib/hooks";
import type { IncidentEvent } from "@/lib/types";

import { Skeleton } from "./Skeleton";

type IncidentMetricsChartProps = {
  serverId: string;
  events: IncidentEvent[];
};

export function IncidentMetricsChart({ serverId, events }: IncidentMetricsChartProps) {
  const metrics = useMetrics(serverId, 30);

  if (!metrics.data) {
    return <Skeleton className="h-[280px]" />;
  }

  const data = metrics.data
    .map((sample) => ({
      t: new Date(sample.ts).getTime(),
      cpu_pct: sample.cpu_pct,
      mem_pct: sample.mem_pct,
      disk_pct: sample.disk_pct,
    }))
    .sort((a, b) => a.t - b.t);

  if (data.length === 0) {
    return (
      <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
        <h2 className="text-sm font-semibold text-slate-200">Metrics</h2>
        <p className="mt-3 text-sm text-slate-400">No metrics in the last 30 minutes.</p>
        <p className="mt-2 text-xs text-slate-500">
          CPU/memory/disk of {serverId}, last 30 minutes
        </p>
      </section>
    );
  }

  const detected = events
    .filter((event) => event.event_type === "detected")
    .map((event) => new Date(event.ts).getTime());
  const executed = events
    .filter((event) => event.event_type === "action_executed")
    .map((event) => new Date(event.ts).getTime());

  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-slate-200">Metrics</h2>
        <div className="flex items-center gap-3 text-[11px] text-slate-400">
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-sky-400" />
            CPU
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-violet-400" />
            Memory
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-amber-400" />
            Disk
          </span>
        </div>
      </div>

      <div className="h-[280px] w-full">
        <ResponsiveContainer width="100%" height={280}>
          <LineChart data={data} margin={{ top: 8, right: 16, bottom: 8, left: 0 }}>
            <XAxis
              dataKey="t"
              type="number"
              domain={["dataMin", "dataMax"]}
              stroke="#475569"
              tick={{ fill: "#94a3b8", fontSize: 10 }}
              tickFormatter={(value: number) => formatTime(new Date(value).toISOString())}
            />
            <YAxis
              domain={[0, 100]}
              stroke="#475569"
              tick={{ fill: "#94a3b8", fontSize: 10 }}
              width={32}
            />
            <ReferenceLine
              y={90}
              stroke="#f59e0b"
              strokeDasharray="4 4"
              label={{
                value: "alert threshold",
                position: "insideTopRight",
                fill: "#f59e0b",
                fontSize: 10,
              }}
            />
            {detected.map((value, index) => (
              <ReferenceLine
                key={`detected-${value}-${index}`}
                x={value}
                stroke="#94a3b8"
                strokeDasharray="3 3"
                label={{
                  value: "Detected",
                  position: "insideTopLeft",
                  fill: "#cbd5e1",
                  fontSize: 10,
                }}
              />
            ))}
            {executed.map((value, index) => (
              <ReferenceLine
                key={`executed-${value}-${index}`}
                x={value}
                stroke="#a78bfa"
                strokeDasharray="3 3"
                label={{
                  value: "Action executed",
                  position: "insideTopRight",
                  fill: "#c4b5fd",
                  fontSize: 10,
                }}
              />
            ))}
            <Line
              type="monotone"
              dataKey="cpu_pct"
              stroke="#38bdf8"
              strokeWidth={1.5}
              dot={false}
              isAnimationActive={false}
            />
            <Line
              type="monotone"
              dataKey="mem_pct"
              stroke="#a78bfa"
              strokeWidth={1.5}
              dot={false}
              isAnimationActive={false}
            />
            <Line
              type="monotone"
              dataKey="disk_pct"
              stroke="#f59e0b"
              strokeWidth={1.5}
              dot={false}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>

      <p className="mt-2 text-xs text-slate-500">
        CPU/memory/disk of {serverId}, last 30 minutes
      </p>
    </section>
  );
}
