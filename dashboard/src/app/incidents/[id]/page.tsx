"use client";

import { ArrowLeft, Clock, Server as ServerIcon } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";

import { ApprovalButtons } from "@/components/ApprovalButtons";
import { IncidentActionsTable } from "@/components/IncidentActionsTable";
import { IncidentMetricsChart } from "@/components/IncidentMetricsChart";
import { IncidentStatusBadge } from "@/components/IncidentStatusBadge";
import { IncidentTimeline } from "@/components/IncidentTimeline";
import { LifecycleStepper } from "@/components/LifecycleStepper";
import { SectionHeader } from "@/components/PageHeader";
import { SeverityBadge } from "@/components/SeverityBadge";
import { Skeleton } from "@/components/Skeleton";
import { formatDuration, formatTime, humanize, timeAgo } from "@/lib/format";
import { useIncident } from "@/lib/hooks";

function BackLink() {
  return (
    <Link
      href="/"
      className="inline-flex w-fit items-center gap-1.5 text-sm text-zinc-400 transition hover:text-zinc-100"
    >
      <ArrowLeft className="h-4 w-4" />
      Back to overview
    </Link>
  );
}

function Fact({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <div className="eyebrow">{label}</div>
      <div className="mt-1.5 text-sm leading-relaxed text-zinc-200">{children}</div>
    </div>
  );
}

export default function IncidentDetailPage() {
  const params = useParams<{ id: string }>();
  const incidentId = params.id;
  const { data, error } = useIncident(incidentId);

  if (error) {
    const notFound = error instanceof Error && error.message.toLowerCase().includes("not found");
    return (
      <div className="flex flex-col gap-4">
        <BackLink />
        <div
          className={
            notFound
              ? "surface p-6 text-sm text-zinc-300"
              : "surface border-red-400/30 p-6 text-sm text-red-200"
          }
        >
          {notFound ? "Incident not found" : error instanceof Error ? error.message : "Cannot load incident"}
        </div>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="flex flex-col gap-4">
        <BackLink />
        <Skeleton className="h-20" />
        <Skeleton className="h-20" />
        <div className="grid gap-4 lg:grid-cols-3">
          <Skeleton className="h-72 lg:col-span-2" />
          <Skeleton className="h-72" />
        </div>
      </div>
    );
  }

  const { incident, events, actions } = data;
  const pending = actions.filter((action) => action.status === "pending_approval");
  const durationSeconds = incident.resolved_at
    ? (new Date(incident.resolved_at).getTime() - new Date(incident.created_at).getTime()) / 1000
    : null;
  const showDuration =
    (incident.status === "resolved" || incident.status === "escalated") && durationSeconds !== null;

  return (
    <div className="flex flex-col gap-6">
      <BackLink />

      <header className="flex animate-fade-up flex-col gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <SeverityBadge severity={incident.severity} />
          <IncidentStatusBadge status={incident.status} />
        </div>
        <h1 className="text-3xl font-semibold tracking-tight text-white">{incident.title}</h1>
        <div className="flex flex-wrap items-center gap-x-5 gap-y-1.5 text-xs text-zinc-400">
          <span className="inline-flex items-center gap-1.5">
            <ServerIcon className="h-3.5 w-3.5" />
            <span className="font-mono text-zinc-200">{incident.server_id}</span>
          </span>
          <span>{humanize(incident.incident_type)}</span>
          <span className="inline-flex items-center gap-1.5">
            <Clock className="h-3.5 w-3.5" />
            Opened {formatTime(incident.created_at)} ({timeAgo(incident.created_at)})
          </span>
          {showDuration && durationSeconds !== null ? <span>Took {formatDuration(durationSeconds)}</span> : null}
        </div>
      </header>

      <LifecycleStepper status={incident.status} events={events} />

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="flex min-w-0 flex-col gap-6 lg:col-span-2">
          {pending.length > 0 ? (
            <section className="surface animate-fade-up border-amber-400/30 p-5 shadow-[0_0_60px_-24px_rgba(251,191,36,0.55)]">
              <h2 className="text-sm font-semibold text-amber-100">Approval required</h2>
              <p className="mt-0.5 text-xs text-amber-200/60">The agent is paused until you decide.</p>
              <div className="mt-4 flex flex-col gap-3">
                {pending.map((action) => (
                  <div
                    key={action.action_id}
                    className="flex flex-col gap-3 rounded-xl border border-white/[0.07] bg-black/25 p-3.5 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2 text-sm">
                        <span className="rounded-md bg-white/[0.06] px-1.5 py-0.5 font-mono text-xs text-zinc-100">
                          {action.action_name}
                        </span>
                      </div>
                      <p className="mt-1.5 text-xs text-zinc-300">{action.reason}</p>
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

          <section className="surface p-5">
            <div className="grid gap-5 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <Fact label="What happened">{incident.description}</Fact>
              </div>
              <Fact label="Agent diagnosis">{incident.diagnosis ?? "Not diagnosed yet"}</Fact>
              {incident.resolution_summary ? <Fact label="Outcome">{incident.resolution_summary}</Fact> : null}
            </div>
          </section>

          <IncidentMetricsChart serverId={incident.server_id} events={events} />

          <section className="flex flex-col gap-3">
            <SectionHeader title="Actions" hint="Everything the agent proposed or ran" />
            <IncidentActionsTable actions={actions} />
          </section>
        </div>

        <aside className="lg:col-span-1">
          <section className="surface p-5 lg:sticky lg:top-6 lg:max-h-[calc(100vh-3rem)] lg:overflow-y-auto">
            <SectionHeader title="Timeline" hint={`${events.length} events, oldest first`} />
            <div className="mt-5">
              <IncidentTimeline events={events} />
            </div>
          </section>
        </aside>
      </div>
    </div>
  );
}
