"use client";

import { EmailAlerts } from "@/components/EmailAlerts";
import { EmptyState } from "@/components/EmptyState";
import { PendingApprovalsBanner } from "@/components/PendingApprovalsBanner";
import { QuickInject } from "@/components/QuickInject";
import { RecentIncidentsTable } from "@/components/RecentIncidentsTable";
import { ServerCard } from "@/components/ServerCard";
import { Skeleton } from "@/components/Skeleton";
import { StatCard, type StatTone } from "@/components/StatCard";
import { formatDuration } from "@/lib/format";
import { useIncidents, usePendingApprovals, useServers, useStats } from "@/lib/hooks";

type StatItem = {
  label: string;
  value: string | number;
  tone: StatTone;
};

export default function OverviewPage() {
  const stats = useStats();
  const servers = useServers();
  const incidents = useIncidents(15);
  const pending = usePendingApprovals();

  const unreachable = Boolean(stats.error || servers.error || incidents.error);
  if (unreachable) {
    return (
      <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-4 text-sm text-red-200">
        Cannot reach the API
      </div>
    );
  }

  const statsData = stats.data;
  const serversData = servers.data;
  const incidentsData = incidents.data;

  const statItems: StatItem[] = statsData
    ? [
        { label: "Healthy servers", value: statsData.servers.healthy, tone: "emerald" },
        { label: "Degraded", value: statsData.servers.degraded, tone: "amber" },
        { label: "Down", value: statsData.servers.down, tone: "red" },
        { label: "Open incidents", value: statsData.incidents.open, tone: "sky" },
        {
          label: "Awaiting approval",
          value: statsData.incidents.awaiting_approval,
          tone: "amber",
        },
        { label: "Resolved", value: statsData.incidents.resolved, tone: "emerald" },
        { label: "Escalated", value: statsData.incidents.escalated, tone: "red" },
        {
          label: "Avg resolution time",
          value: formatDuration(statsData.avg_resolution_seconds),
          tone: "violet",
        },
      ]
    : [];

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-xl font-semibold">Overview</h1>
        <p className="text-sm text-slate-400">
          Live fleet health, incidents and approvals.
        </p>
      </div>

      {statsData ? (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {statItems.map((item) => (
            <StatCard key={item.label} label={item.label} value={item.value} tone={item.tone} />
          ))}
        </div>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 8 }).map((_, index) => (
            <Skeleton key={index} className="h-[88px]" />
          ))}
        </div>
      )}

      {pending.data && pending.data.length > 0 ? (
        <PendingApprovalsBanner approvals={pending.data} />
      ) : null}

      {serversData && serversData.length > 0 ? <QuickInject servers={serversData} /> : null}

      <EmailAlerts />

      <section className="flex flex-col gap-3">
        <h2 className="text-lg font-semibold">Servers</h2>
        {serversData ? (
          serversData.length > 0 ? (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
              {serversData.map((server) => (
                <ServerCard key={server.server_id} server={server} />
              ))}
            </div>
          ) : (
            <EmptyState
              message="No servers yet."
              hint="Start the simulator to seed the fleet."
            />
          )
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {Array.from({ length: 4 }).map((_, index) => (
              <Skeleton key={index} className="h-56" />
            ))}
          </div>
        )}
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="text-lg font-semibold">Recent incidents</h2>
        {incidentsData ? (
          <RecentIncidentsTable incidents={incidentsData} />
        ) : (
          <Skeleton className="h-40" />
        )}
      </section>
    </div>
  );
}
