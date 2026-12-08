"use client";

import { ArrowLeft, Server as ServerIcon } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";

import { ApprovalButtons } from "@/components/ApprovalButtons";
import { IncidentActionsTable } from "@/components/IncidentActionsTable";
import { IncidentMetricsChart } from "@/components/IncidentMetricsChart";
import { IncidentStatusBadge } from "@/components/IncidentStatusBadge";
import { IncidentTimeline } from "@/components/IncidentTimeline";
import { RiskBadge } from "@/components/RiskBadge";
import { SeverityBadge } from "@/components/SeverityBadge";
import { Skeleton } from "@/components/Skeleton";
import { formatDuration, formatTime, humanize, timeAgo } from "@/lib/format";
import { useIncident } from "@/lib/hooks";

function BackLink() {
  return (
    <Link
      href="/"
      className="inline-flex w-fit items-center gap-1 text-sm text-slate-400 transition hover:text-slate-200"
    >
      <ArrowLeft className="h-4 w-4" />
      Back to overview
    </Link>
  );
}

export default function IncidentDetailPage() {
  const params = useParams<{ id: string }>();
  const incidentId = params.id;
  const { data, error } = useIncident(incidentId);

  if (error) {
    const notFound =
      error instanceof Error && error.message.toLowerCase().includes("not found");
    return (
      <div className="flex flex-col gap-4">
        <BackLink />
        <div
          className={
            notFound
              ? "rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-300"
              : "rounded-xl border border-red-500/40 bg-red-500/10 p-6 text-sm text-red-200"
          }
        >
          {notFound
            ? "Incident not found"
            : error instanceof Error
              ? error.message
              : "Cannot load incident"}
        </div>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="flex flex-col gap-4">
        <BackLink />
        <Skeleton className="h-16" />
        <Skeleton className="h-28" />
        <Skeleton className="h-40" />
        <Skeleton className="h-[280px]" />
        <Skeleton className="h-56" />
      </div>
    );
  }

  const { incident, events, actions } = data;
  const pending = actions.filter((action) => action.status === "pending_approval");
  const durationSeconds = incident.resolved_at
    ? (new Date(incident.resolved_at).getTime() -
        new Date(incident.created_at).getTime()) /
      1000
    : null;
  const showDuration =
    (incident.status === "resolved" || incident.status === "escalated") &&
    durationSeconds !== null;

  return (
    <div className="flex flex-col gap-6">
      <BackLink />

      <header className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="text-xl font-semibold">{incident.title}</h1>
          <SeverityBadge severity={incident.severity} />
          <IncidentStatusBadge status={incident.status} />
        </div>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-400">
          <span className="inline-flex items-center gap-1">
            <ServerIcon className="h-3.5 w-3.5" />
            <Link
              href="/"
              className="font-mono text-slate-300 hover:text-cyan-300"
            >
              {incident.server_id}
            </Link>
          </span>
          <span>{humanize(incident.incident_type)}</span>
          <span>
            Created {formatTime(incident.created_at)} ({timeAgo(incident.created_at)})
          </span>
          {showDuration && durationSeconds !== null ? (
            <span>Duration {formatDuration(durationSeconds)}</span>
          ) : null}
        </div>
      </header>

      <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
        <h2 className="text-sm font-semibold text-slate-200">Summary</h2>
        <p className="mt-2 text-sm text-slate-300">{incident.description}</p>
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          <div>
            <div className="text-xs uppercase tracking-wide text-slate-500">
              Diagnosis
            </div>
            <p className="mt-1 text-sm text-slate-300">
              {incident.diagnosis ?? "Not diagnosed yet"}
            </p>
          </div>
          {incident.resolution_summary ? (
            <div>
              <div className="text-xs uppercase tracking-wide text-slate-500">
                Resolution
              </div>
              <p className="mt-1 text-sm text-slate-300">
                {incident.resolution_summary}
              </p>
            </div>
          ) : null}
        </div>
      </section>

      {pending.length > 0 ? (
        <section className="rounded-xl border border-amber-500/50 bg-amber-500/10 p-4">
          <h2 className="text-sm font-semibold text-amber-200">Approval required</h2>
          <div className="mt-3 flex flex-col gap-3">
            {pending.map((action) => (
              <div
                key={action.action_id}
                className="flex flex-col gap-2 rounded-lg border border-amber-500/20 bg-slate-950/40 p-3 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2 text-sm">
                    <span className="font-mono text-slate-100">
                      {action.action_name}
                    </span>
                    <RiskBadge risk={action.risk} />
                  </div>
                  <p className="mt-1 text-xs text-slate-300">{action.reason}</p>
                </div>
                <ApprovalButtons
                  incidentId={incident.incident_id}
                  actionId={action.action_id}
                  actionName={action.action_name}
                  risk={action.risk}
                />
              </div>
            ))}
          </div>
        </section>
      ) : null}

      <section className="flex flex-col gap-3">
        <h2 className="text-lg font-semibold">Actions</h2>
        <IncidentActionsTable actions={actions} />
      </section>

      <IncidentMetricsChart serverId={incident.server_id} events={events} />

      <section className="flex flex-col gap-3">
        <h2 className="text-lg font-semibold">Timeline</h2>
        <IncidentTimeline events={events} />
      </section>
    </div>
  );
}
