import clsx from "clsx";
import { Check, X } from "lucide-react";

import type { IncidentEvent } from "@/lib/types";

type Step = { key: string; label: string; trigger: string[] };

const STEPS: Step[] = [
  { key: "open", label: "Detected", trigger: ["detected"] },
  { key: "investigating", label: "Investigating", trigger: ["investigation_started"] },
  { key: "awaiting_approval", label: "Approval", trigger: ["approval_requested"] },
  { key: "remediating", label: "Fixing", trigger: ["action_executed", "action_failed"] },
  { key: "verifying", label: "Verifying", trigger: ["verification_passed", "verification_failed"] },
  { key: "resolved", label: "Resolved", trigger: ["resolved"] },
];

type LifecycleStepperProps = {
  status: string;
  events: IncidentEvent[];
};

/** Shows how far the incident got; the approval step is hidden when no approval was needed. */
export function LifecycleStepper({ status, events }: LifecycleStepperProps) {
  const seen = new Set(events.map((event) => event.event_type));
  const needsApproval = seen.has("approval_requested") || status === "awaiting_approval";
  const steps = STEPS.filter((step) => step.key !== "awaiting_approval" || needsApproval);

  const reached = steps.map((step) => step.trigger.some((type) => seen.has(type)) || step.key === status);
  const currentIndex = status === "resolved" || status === "escalated" ? -1 : steps.findIndex((s) => s.key === status);
  const escalated = status === "escalated";

  return (
    <ol className="surface flex items-center gap-1 overflow-x-auto p-4" aria-label="Incident progress">
      {steps.map((step, index) => {
        const done = reached[index] && index !== currentIndex;
        const current = index === currentIndex;
        return (
          <li key={step.key} className="flex flex-1 items-center gap-1 last:flex-none">
            <div className="flex shrink-0 items-center gap-2">
              <span
                className={clsx(
                  "flex h-7 w-7 items-center justify-center rounded-full text-[11px] font-semibold ring-1",
                  done && "bg-emerald-400/15 text-emerald-300 ring-emerald-400/40",
                  current && "bg-cyan-400/15 text-cyan-200 ring-cyan-300/60 shadow-[0_0_16px_rgba(34,211,238,0.5)]",
                  !done && !current && "bg-white/[0.04] text-zinc-500 ring-white/10",
                )}
              >
                {done ? <Check className="h-3.5 w-3.5" /> : index + 1}
              </span>
              <span
                className={clsx(
                  "whitespace-nowrap text-xs font-medium",
                  current ? "text-cyan-200" : done ? "text-zinc-200" : "text-zinc-500",
                )}
              >
                {step.label}
              </span>
            </div>
            {index < steps.length - 1 ? (
              <span
                className={clsx(
                  "mx-1 h-px min-w-4 flex-1",
                  reached[index + 1] ? "bg-emerald-400/40" : "bg-white/10",
                )}
              />
            ) : null}
          </li>
        );
      })}
      {escalated ? (
        <li className="flex shrink-0 items-center gap-2 pl-2">
          <span className="mx-1 h-px w-4 bg-red-400/40" />
          <span className="flex h-7 w-7 items-center justify-center rounded-full bg-red-400/15 text-red-300 ring-1 ring-red-400/40">
            <X className="h-3.5 w-3.5" />
          </span>
          <span className="whitespace-nowrap text-xs font-medium text-red-300">Escalated</span>
        </li>
      ) : null}
    </ol>
  );
}
