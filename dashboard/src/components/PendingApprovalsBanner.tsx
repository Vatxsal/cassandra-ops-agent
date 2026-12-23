import { ShieldAlert } from "lucide-react";
import Link from "next/link";

import { humanize } from "@/lib/format";
import type { PendingApproval } from "@/lib/types";

import { ApprovalButtons } from "./ApprovalButtons";

export function PendingApprovalsBanner({ approvals }: { approvals: PendingApproval[] }) {
  if (approvals.length === 0) {
    return null;
  }

  return (
    <section className="surface animate-fade-up border-amber-400/30 p-5 shadow-[0_0_60px_-24px_rgba(251,191,36,0.55)]">
      <div className="flex items-center gap-2.5">
        <span className="relative flex h-8 w-8 items-center justify-center rounded-lg bg-amber-400/15 text-amber-300">
          <ShieldAlert className="h-4 w-4" />
          <span className="absolute -right-0.5 -top-0.5 h-2.5 w-2.5 animate-pulse rounded-full bg-amber-400" />
        </span>
        <div>
          <h2 className="text-sm font-semibold text-amber-100">
            {approvals.length} {approvals.length === 1 ? "action needs" : "actions need"} your approval
          </h2>
          <p className="text-xs text-amber-200/60">The agent is paused until you decide.</p>
        </div>
      </div>
      <div className="mt-4 flex flex-col gap-3">
        {approvals.map((approval) => (
          <div
            key={approval.action_id}
            className="flex flex-col gap-3 rounded-xl border border-white/[0.07] bg-black/25 p-3.5 sm:flex-row sm:items-center sm:justify-between"
          >
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2 text-sm">
                <Link
                  href={`/incidents/${approval.incident_id}`}
                  className="font-mono font-semibold text-white hover:text-cyan-300"
                >
                  {approval.server_id}
                </Link>
                <span className="text-zinc-400">{humanize(approval.incident_type)}</span>
                <span className="rounded-md bg-white/[0.06] px-1.5 py-0.5 font-mono text-xs text-zinc-200">
                  {approval.action_name}
                </span>
              </div>
              <p className="mt-1.5 line-clamp-2 text-xs text-zinc-400">{approval.reason}</p>
            </div>
            <ApprovalButtons
              incidentId={approval.incident_id}
              actionId={approval.action_id}
              actionName={approval.action_name}
              risk={approval.risk}
            />
          </div>
        ))}
      </div>
    </section>
  );
}
