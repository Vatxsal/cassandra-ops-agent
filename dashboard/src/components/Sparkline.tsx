"use client";

import { useId } from "react";
import { Area, AreaChart, ResponsiveContainer } from "recharts";

import type { Metric } from "@/lib/types";

type SparklineProps = {
  data: Metric[];
  dataKey: string;
  color?: string;
};

export function Sparkline({ data, dataKey, color = "#22d3ee" }: SparklineProps) {
  const gradientId = `spark-${useId().replace(/:/g, "")}`;

  if (data.length === 0) {
    return <div className="h-11 w-full rounded-lg bg-white/[0.03]" />;
  }

  return (
    <div className="h-11 w-full">
      <ResponsiveContainer width="100%" height={44}>
        <AreaChart data={data} margin={{ top: 4, right: 0, bottom: 0, left: 0 }}>
          <defs>
            <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={color} stopOpacity={0.35} />
              <stop offset="100%" stopColor={color} stopOpacity={0} />
            </linearGradient>
          </defs>
          <Area
            type="monotone"
            dataKey={dataKey}
            stroke={color}
            strokeWidth={1.5}
            fill={`url(#${gradientId})`}
            dot={false}
            isAnimationActive={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
