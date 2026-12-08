"use client";

import { Line, LineChart, ResponsiveContainer } from "recharts";

import type { Metric } from "@/lib/types";

type SparklineProps = {
  data: Metric[];
  dataKey: string;
  color?: string;
};

export function Sparkline({ data, dataKey, color = "#22d3ee" }: SparklineProps) {
  if (data.length === 0) {
    return <div className="h-10 w-full rounded-lg bg-slate-800/50" />;
  }

  return (
    <div className="h-10 w-full">
      <ResponsiveContainer width="100%" height={40}>
        <LineChart data={data} margin={{ top: 2, right: 2, bottom: 2, left: 2 }}>
          <Line
            type="monotone"
            dataKey={dataKey}
            stroke={color}
            strokeWidth={1.5}
            dot={false}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
