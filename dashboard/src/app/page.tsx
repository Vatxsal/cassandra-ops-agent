"use client";

import clsx from "clsx";
import { CheckCircle2, Clock, ShieldAlert, Siren, TriangleAlert } from "lucide-react";
import { useState } from "react";

import { AgentActivity } from "@/components/AgentActivity";
import { ControlsPanel } from "@/components/ControlsPanel";
import { EmailAlerts } from "@/components/EmailAlerts";
import { EmptyState } from "@/components/EmptyState";
import { HealthRing } from "@/components/HealthRing";
import { PageHeader, SectionHeader } from "@/components/PageHeader";
import { PendingApprovalsBanner } from "@/components/PendingApprovalsBanner";
import { QuickInject } from "@/components/QuickInject";
import { RecentIncidentsTable } from "@/components/RecentIncidentsTable";
import { ServerCard } from "@/components/ServerCard";
import { Skeleton } from "@/components/Skeleton";
import { StatCard } from "@/components/StatCard";
import { formatDuration } from "@/lib/format";
import { useIncidents, usePendingApprovals, useServers, useStats } from "@/lib/hooks";
import type { Server, Stats } from "@/lib/types";

type Filter = "all" | "prod" | "staging" | "attention";

const FILTERS: { key: Filter; label: string }[] = [
  { key: "all", label: "All" },
  { key: "prod", label: "Prod" },
  { key: "staging", label: "Staging" },
  { key: "attention", label: "Needs attention" },
];

function matches(server: Server, filter: Filter): boolean {
  if (filter === "all") {
    return true;
  }
  if (filter === "attention") {
    return server.status !== "healthy";
  }
  return server.env === filter;
}

function headline(stats: Stats): { text: string; tone: string } {
  const { down, degraded } = stats.servers;
  if (down > 0) {
    return { text: `${down} ${down === 1 ? "server is" : "servers are"} down`, tone: "text-red-300" };
  }
  if (degraded > 0) {
    return { text: `${degraded} ${degraded === 1 ? "server is" : "servers are"} degraded`, tone: "text-amber-300" };
  }
  return { text: "All systems healthy", tone: "text-emerald-300" };
}

function FleetHealth({ stats }: { stats: Stats }) {
  const { healthy, degraded, down } = stats.servers;
  const status = headline(stats);
  const legend = [
    { label: "Healthy", value: healthy, dot: "bg-emerald-400" },
    { label: "Degraded", value: degraded, dot: "bg-amber-400" },
    { label: "Down", value: down, dot: "bg-red-400" },
  ];

  return (
    <section className="surface flex h-full flex-col items-center gap-4 p-5 text-center">
      <span className="eyebrow self-start">Fleet health</span>
      <HealthRing healthy={healthy} degraded={degraded} down={down} />
      <div>
        <div className={clsx("text-base font-semibold", status.tone)}>{status.text}</div>
        <div className="mt-0.5 text-xs text-zinc-500">
          Average fix time {formatDuration(stats.avg_resolution_seconds)}
        </div>
      </div>
      <div className="grid w-full grid-cols-3 gap-2">
        {legend.map((item) => (
          <div key={item.label} className="rounded-xl bg-white/[0.04] px-2 py-2">
            <div className="flex items-center justify-center gap-1.5 text-[11px] text-zinc-400">
              <span className={clsx("h-1.5 w-1.5 rounded-full", item.dot)} />
              {item.label}
            </div>
            <div className="mt-0.5 text-lg font-semibold tabular-nums text-zinc-100">{item.value}</div>
          </div>
        ))}
      </div>
    </section>
  );
}

export default function OverviewPage() {
  const stats = useStats();
  const servers = useServers();
  const incidents = useIncidents(15);
  const pending = usePendingApprovals();
  const [filter, setFilter] = useState<Filter>("all");

  const unreachable = Boolean(stats.error || servers.error || incidents.error);
  if (unreachable) {
    return (
      <div className="surface border-red-400/30 p-6 text-sm text-red-200">
        Cannot reach the API. Check that the backend is running.
      </div>
    );
  }

  const statsData = stats.data;
  const serversData = servers.data;
  const incidentsData = incidents.data;
  const visibleServers = serversData?.filter((server) => matches(server, filter)) ?? [];

  return (
    <div className="flex flex-col gap-8">
      <PageHeader
        eyebrow="Overview"
        title="Fleet command center"
        description="Live health, incidents and approvals. The agent works the incidents; you stay in control of the risky fixes."
      />

      <div className="grid gap-4 lg:grid-cols-12">
        <div className="lg:col-span-4">
          {statsData ? <FleetHealth stats={statsData} /> : <Skeleton className="h-full min-h-[22rem]" />}
        </div>

        <div className="grid grid-cols-2 gap-4 lg:col-span-4">
          {statsData ? (
            <>
              <StatCard label="Open" value={statsData.incidents.open} tone="sky" icon={TriangleAlert} hint="incidents in progress" />
              <StatCard
                label="Approval"
                value={statsData.incidents.awaiting_approval}
                tone="amber"
                icon={ShieldAlert}
                hint="waiting on you"
              />
              <StatCard label="Resolved" value={statsData.incidents.resolved} tone="emerald" icon={CheckCircle2} hint="last 3 days" />
              <StatCard label="Escalated" value={statsData.incidents.escalated} tone="red" icon={Siren} hint="handed to humans" />
              <div className="col-span-2">
                <StatCard
                  label="Average resolution time"
                  value={formatDuration(statsData.avg_resolution_seconds)}
                  tone="violet"
                  icon={Clock}
                  hint="from detection to verified fix"
                />
              </div>
            </>
          ) : (
            Array.from({ length: 4 }).map((_, index) => <Skeleton key={index} className="h-[7.5rem]" />)
          )}
        </div>

        <div className="lg:col-span-4">
          <AgentActivity incidents={incidentsData} />
        </div>
      </div>

      {pending.data && pending.data.length > 0 ? <PendingApprovalsBanner approvals={pending.data} /> : null}

      <ControlsPanel>
        {serversData && serversData.length > 0 ? <QuickInject servers={serversData} /> : null}
        <EmailAlerts />
      </ControlsPanel>

      <section className="flex flex-col gap-4">
        <SectionHeader
          title="Servers"
          hint={serversData ? `${visibleServers.length} of ${serversData.length} shown` : undefined}
          right={
            <div className="flex flex-wrap gap-1.5" role="tablist" aria-label="Filter servers">
              {FILTERS.map((item) => (
                <button
                  key={item.key}
                  type="button"
                  role="tab"
                  aria-selected={filter === item.key}
                  onClick={() => setFilter(item.key)}
                  className={clsx(
                    "rounded-full px-3 py-1 text-xs font-medium ring-1 ring-inset transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-300/60",
                    filter === item.key
                      ? "bg-white/[0.1] text-white ring-white/25"
                      : "text-zinc-400 ring-white/10 hover:bg-white/[0.05] hover:text-zinc-200",
                  )}
                >
                  {item.label}
                </button>
              ))}
            </div>
          }
        />
        {serversData ? (
          visibleServers.length > 0 ? (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              {visibleServers.map((server) => (
                <ServerCard key={server.server_id} server={server} />
              ))}
            </div>
          ) : (
            <EmptyState
              message={serversData.length === 0 ? "No servers yet" : "No servers match this filter"}
              hint={serversData.length === 0 ? "Start the simulator to seed the fleet." : "Try another filter."}
            />
          )
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {Array.from({ length: 3 }).map((_, index) => (
              <Skeleton key={index} className="h-60" />
            ))}
          </div>
        )}
      </section>

      <section className="flex flex-col gap-4">
        <SectionHeader title="Recent incidents" hint="Newest first. Open one to see the agent's full timeline." />
        {incidentsData ? <RecentIncidentsTable incidents={incidentsData} /> : <Skeleton className="h-48" />}
      </section>
    </div>
  );
}
