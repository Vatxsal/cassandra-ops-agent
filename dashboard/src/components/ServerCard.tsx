"use client";

import clsx from "clsx";

import { formatPct, humanize } from "@/lib/format";
import { useMetrics } from "@/lib/hooks";
import type { Server } from "@/lib/types";

import { EnvBadge } from "./EnvBadge";
import { MetricBar } from "./MetricBar";
import { Sparkline } from "./Sparkline";
import { StatusDot } from "./StatusDot";

type StatusStyle = { text: string; border: string; edge: string; glow: string; spark: string };

const STATUS_STYLES: Record<string, StatusStyle> = {
  healthy: {
    text: "text-emerald-300",
    border: "",
    edge: "via-emerald-400/50",
    glow: "",
    spark: "#22d3ee",
  },
  degraded: {
    text: "text-amber-300",
    border: "border-amber-400/30",
    edge: "via-amber-400/70",
    glow: "shadow-[0_0_44px_-20px_rgba(251,191,36,0.6)]",
    spark: "#fbbf24",
  },
  down: {
    text: "text-red-300",
    border: "border-red-400/35",
    edge: "via-red-400/80",
    glow: "shadow-[0_0_44px_-18px_rgba(248,113,113,0.7)]",
    spark: "#f87171",
  },
};

export function ServerCard({ server }: { server: Server }) {
  const metrics = useMetrics(server.server_id, 15);
  const latest = server.latest;
  const style = STATUS_STYLES[server.status] ?? STATUS_STYLES.healthy;

  return (
    <div
      className={clsx(
        "surface surface-interactive flex animate-fade-up flex-col gap-4 overflow-hidden p-4",
        style.border,
        style.glow,
      )}
    >
      <span
        aria-hidden
        className={clsx("absolute inset-x-8 top-0 h-px bg-gradient-to-r from-transparent to-transparent", style.edge)}
      />

      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <span className="truncate font-mono text-sm font-semibold text-white">{server.server_id}</span>
            <EnvBadge env={server.env} />
          </div>
          <div className="mt-1 text-xs text-zinc-500">
            {humanize(server.server_role)} · {server.region}
          </div>
        </div>
        <div className="flex items-center gap-1.5 text-xs font-medium">
          <StatusDot status={server.status} />
          <span className={style.text}>{humanize(server.status)}</span>
        </div>
      </div>

      {latest ? (
        <>
          <div className="grid grid-cols-3 gap-4">
            <MetricBar label="CPU" value={latest.cpu_pct} />
            <MetricBar label="Memory" value={latest.mem_pct} />
            <MetricBar label="Disk" value={latest.disk_pct} />
          </div>
          <div>
            <div className="eyebrow mb-1">CPU, last 15 min</div>
            <Sparkline data={metrics.data ?? []} dataKey="cpu_pct" color={style.spark} />
          </div>
          <div className="flex items-center justify-between border-t border-white/[0.06] pt-3 text-xs text-zinc-400">
            <span className="tabular-nums">{Math.round(latest.net_in_kbps)} kbps in</span>
            <span className="tabular-nums">{formatPct(latest.error_rate * 100)} errors</span>
            {server.open_incidents > 0 ? (
              <span className="rounded-full bg-red-400/10 px-2 py-0.5 font-medium text-red-300 ring-1 ring-inset ring-red-400/25">
                {server.open_incidents} open
              </span>
            ) : null}
          </div>
        </>
      ) : (
        <div className="rounded-xl border border-dashed border-white/10 p-4 text-center text-xs text-zinc-500">
          No data yet
        </div>
      )}
    </div>
  );
}
