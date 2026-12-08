import clsx from "clsx";
import {
  AlertTriangle,
  Bot,
  Circle,
  Settings,
  User,
  Wrench,
  type LucideIcon,
} from "lucide-react";

import { formatTime, humanize } from "@/lib/format";
import type { IncidentEvent } from "@/lib/types";

type ActorStyle = {
  icon: LucideIcon;
  iconClass: string;
  ringClass: string;
};

const ACTOR_STYLES: Record<string, ActorStyle> = {
  detector: {
    icon: AlertTriangle,
    iconClass: "text-slate-300",
    ringClass: "bg-slate-500/20 ring-slate-500/40",
  },
  agent: {
    icon: Bot,
    iconClass: "text-sky-300",
    ringClass: "bg-sky-500/20 ring-sky-500/40",
  },
  human: {
    icon: User,
    iconClass: "text-amber-300",
    ringClass: "bg-amber-500/20 ring-amber-500/40",
  },
  remediator: {
    icon: Wrench,
    iconClass: "text-violet-300",
    ringClass: "bg-violet-500/20 ring-violet-500/40",
  },
  system: {
    icon: Settings,
    iconClass: "text-zinc-300",
    ringClass: "bg-zinc-500/20 ring-zinc-500/40",
  },
};

const DEFAULT_STYLE: ActorStyle = {
  icon: Circle,
  iconClass: "text-slate-400",
  ringClass: "bg-slate-500/20 ring-slate-500/40",
};

const EVENT_LABELS: Record<string, string> = {
  detected: "Problem detected",
  investigation_started: "Investigation started",
  skill_loaded: "Runbook loaded",
  metrics_read: "Metrics analysed",
  diagnosed: "Diagnosis recorded",
  action_proposed: "Action proposed",
  approval_requested: "Approval requested",
  approved: "Approved",
  rejected: "Rejected",
  action_executed: "Action executed",
  action_failed: "Action failed",
  verification_passed: "Recovery verified",
  verification_failed: "Recovery check failed",
  resolved: "Incident resolved",
  escalated: "Escalated to humans",
  note: "Note",
};

const SUBTITLE_KEYS = ["diagnosis", "reason", "effect", "summary", "name", "action"];

function eventSubtitle(payload: Record<string, unknown> | null): string | null {
  if (!payload) {
    return null;
  }
  for (const key of SUBTITLE_KEYS) {
    const value = payload[key];
    if (typeof value === "string" && value.trim().length > 0) {
      return value;
    }
  }
  const preview = JSON.stringify(payload);
  return preview.length > 120 ? `${preview.slice(0, 117)}...` : preview;
}

export function IncidentTimeline({ events }: { events: IncidentEvent[] }) {
  return (
    <ol className="flex flex-col">
      {events.map((event, index) => {
        const style = ACTOR_STYLES[event.actor] ?? DEFAULT_STYLE;
        const Icon = style.icon;
        const subtitle = eventSubtitle(event.payload);
        const isLast = index === events.length - 1;

        return (
          <li key={`${event.ts}-${index}`} className="flex gap-3">
            <div className="flex flex-col items-center">
              <span
                className={clsx(
                  "flex h-7 w-7 items-center justify-center rounded-full ring-1",
                  style.ringClass,
                  style.iconClass,
                )}
              >
                <Icon className="h-3.5 w-3.5" />
              </span>
              {!isLast ? <span className="my-1 w-px flex-1 bg-slate-800" /> : null}
            </div>
            <div className="flex-1 pb-4">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-sm font-medium text-slate-200">
                  {EVENT_LABELS[event.event_type] ?? humanize(event.event_type)}
                </span>
                <span className="text-xs text-slate-500">{formatTime(event.ts)}</span>
                <span className="rounded-full bg-slate-800 px-1.5 py-0.5 text-[10px] uppercase tracking-wide text-slate-400">
                  {event.actor}
                </span>
              </div>
              {subtitle ? (
                <p className="mt-1 text-xs text-slate-400">{subtitle}</p>
              ) : null}
              <details className="mt-1">
                <summary className="cursor-pointer text-xs text-slate-500 hover:text-slate-300">
                  details
                </summary>
                <pre className="mt-1 overflow-x-auto rounded bg-slate-950 p-2 text-[11px] text-slate-400">
                  {JSON.stringify(event.payload, null, 2)}
                </pre>
              </details>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
