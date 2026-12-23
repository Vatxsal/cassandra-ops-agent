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
    iconClass: "text-zinc-300",
    ringClass: "bg-zinc-400/10 ring-zinc-400/30",
  },
  agent: {
    icon: Bot,
    iconClass: "text-sky-300",
    ringClass: "bg-sky-400/10 ring-sky-400/30",
  },
  human: {
    icon: User,
    iconClass: "text-amber-300",
    ringClass: "bg-amber-400/10 ring-amber-400/30",
  },
  remediator: {
    icon: Wrench,
    iconClass: "text-violet-300",
    ringClass: "bg-violet-400/10 ring-violet-400/30",
  },
  system: {
    icon: Settings,
    iconClass: "text-zinc-400",
    ringClass: "bg-zinc-400/10 ring-zinc-400/20",
  },
};

const DEFAULT_STYLE: ActorStyle = {
  icon: Circle,
  iconClass: "text-zinc-400",
  ringClass: "bg-zinc-400/10 ring-zinc-400/20",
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
              {!isLast ? <span className="my-1 w-px flex-1 bg-white/10" /> : null}
            </div>
            <div className="flex-1 pb-5">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-sm font-medium text-zinc-100">
                  {EVENT_LABELS[event.event_type] ?? humanize(event.event_type)}
                </span>
                <span className="text-xs text-zinc-500">{formatTime(event.ts)}</span>
                <span className="rounded-full bg-white/[0.06] px-1.5 py-0.5 text-[10px] uppercase tracking-wide text-zinc-400">
                  {event.actor}
                </span>
              </div>
              {subtitle ? (
                <p className="mt-1 text-xs text-zinc-400 [overflow-wrap:anywhere]">{subtitle}</p>
              ) : null}
              <details className="mt-1">
                <summary className="cursor-pointer text-xs text-zinc-500 hover:text-zinc-300">
                  details
                </summary>
                <pre className="mt-1 overflow-x-auto rounded-lg bg-black/40 p-2 font-mono text-[11px] text-zinc-400">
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
