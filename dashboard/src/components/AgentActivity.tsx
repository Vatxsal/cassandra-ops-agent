import clsx from "clsx";
import { Bot, CheckCircle2, Loader2, ShieldAlert, Siren, type LucideIcon } from "lucide-react";
import Link from "next/link";

import { timeAgo } from "@/lib/format";
import type { Incident } from "@/lib/types";

type StatusLook = { icon: LucideIcon; chip: string; spin?: boolean };

const LOOKS: Record<string, StatusLook> = {
  resolved: { icon: CheckCircle2, chip: "bg-emerald-400/10 text-emerald-300" },
  escalated: { icon: Siren, chip: "bg-red-400/10 text-red-300" },
  awaiting_approval: { icon: ShieldAlert, chip: "bg-amber-400/10 text-amber-300" },
};
const WORKING: StatusLook = { icon: Loader2, chip: "bg-sky-400/10 text-sky-300", spin: true };

const MAX_ITEMS = 4;

function outcome(incident: Incident): string {
  if (incident.status === "resolved") {
    return incident.resolution_summary ?? "Resolved by the agent.";
  }
  if (incident.status === "awaiting_approval") {
    return "Waiting for a human to approve the fix.";
  }
  if (incident.status === "escalated") {
    return incident.resolution_summary ?? "Handed over to a human.";
  }
  return incident.diagnosis ?? "Investigating the cause...";
}

export function AgentActivity({ incidents }: { incidents: Incident[] | undefined }) {
  const items = (incidents ?? []).slice(0, MAX_ITEMS);

  return (
    <section className="surface flex h-full flex-col p-5">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-violet-400/10 text-violet-300">
            <Bot className="h-4 w-4" />
          </span>
          <span className="eyebrow">Agent activity</span>
        </div>
        <span className="flex items-center gap-1.5 text-[11px] text-zinc-500">
          <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-400" />
          live
        </span>
      </div>

      {incidents === undefined ? (
        <div className="mt-4 text-xs text-zinc-500">Loading...</div>
      ) : items.length === 0 ? (
        <p className="mt-4 text-sm text-zinc-500">No activity yet. Throw an error to see the agent work.</p>
      ) : (
        <ul className="mt-4 flex flex-1 flex-col gap-3.5">
          {items.map((incident) => {
            const look = LOOKS[incident.status] ?? WORKING;
            const Icon = look.icon;
            return (
              <li key={incident.incident_id} className="flex gap-3">
                <span className={clsx("mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg", look.chip)}>
                  <Icon className={clsx("h-3.5 w-3.5", look.spin && "animate-spin")} />
                </span>
                <div className="min-w-0 flex-1">
                  <div className="flex items-baseline justify-between gap-2">
                    <Link
                      href={`/incidents/${incident.incident_id}`}
                      className="truncate text-sm font-medium text-zinc-100 hover:text-cyan-300"
                    >
                      {incident.title}
                    </Link>
                    <span className="shrink-0 text-[11px] text-zinc-500">{timeAgo(incident.updated_at)}</span>
                  </div>
                  <p className="mt-0.5 line-clamp-2 text-xs text-zinc-400">{outcome(incident)}</p>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
