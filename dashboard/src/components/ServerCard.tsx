"use client";

import clsx from "clsx";

import { formatPct, humanize } from "@/lib/format";
import { useMetrics } from "@/lib/hooks";
import type { Server } from "@/lib/types";

import { EnvBadge } from "./EnvBadge";
import { MetricBar } from "./MetricBar";
import { Sparkline } from "./Sparkline";
import { StatusDot } from "./StatusDot";

const STATUS_TEXT_CLASSES: Record<string, string> = {
  healthy: "text-emerald-300",
  degraded: "text-amber-300",
  down: "text-red-300",
};

export function ServerCard({ server }: { server: Server }) {
  const metrics = useMetrics(server.server_id, 15);
  const latest = server.latest;
  const borderClass =
    server.status === "down"
      ? "border-red-500/60"
      : server.status === "degraded"
        ? "border-amber-500/60"
        : "border-slate-800";

  return (
    <div
      className={clsx(
        "flex flex-col gap-3 rounded-xl border bg-slate-900/60 p-4",
        borderClass,
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <div>
          <div className="flex items-center gap-2">
            <span className="font-semibold text-slate-100">{server.server_id}</span>
            <EnvBadge env={server.env} />
          </div>
          <div className="mt-0.5 text-xs text-slate-400">
            {humanize(server.server_role)} · {server.region}
          </div>
        </div>
        <div className="flex items-center gap-1.5 text-xs">
          <StatusDot status={server.status} />
          <span className={STATUS_TEXT_CLASSES[server.status] ?? "text-slate-300"}>
            {humanize(server.status)}
          </span>
        </div>
      </div>

      {server.open_incidents > 0 ? (
        <div className="inline-flex w-fit items-center rounded-full bg-red-500/15 px-2 py-0.5 text-xs font-medium text-red-300 ring-1 ring-inset ring-red-500/30">
          {server.open_incidents} open incident{server.open_incidents === 1 ? "" : "s"}
        </div>
      ) : null}

      {latest ? (
        <>
          <div className="flex flex-col gap-2">
            <MetricBar label="CPU" value={latest.cpu_pct} />
            <MetricBar label="Memory" value={latest.mem_pct} />
            <MetricBar label="Disk" value={latest.disk_pct} />
          </div>
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Net {Math.round(latest.net_in_kbps)} kbps</span>
            <span>Err {formatPct(latest.error_rate * 100)}</span>
          </div>
          <Sparkline data={metrics.data ?? []} dataKey="cpu_pct" color="#22d3ee" />
        </>
      ) : (
        <div className="rounded-lg border border-dashed border-slate-800 p-4 text-center text-xs text-slate-500">
          No data yet
        </div>
      )}
    </div>
  );
}
