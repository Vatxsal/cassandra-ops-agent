import Link from "next/link";

import { humanize } from "@/lib/format";
import type { PendingApproval } from "@/lib/types";

import { ApprovalButtons } from "./ApprovalButtons";
import { RiskBadge } from "./RiskBadge";

export function PendingApprovalsBanner({
  approvals,
}: {
  approvals: PendingApproval[];
}) {
  if (approvals.length === 0) {
    return null;
  }

  return (
    <section className="rounded-xl border border-amber-500/40 bg-amber-500/5 p-4">
      <h2 className="text-sm font-semibold text-amber-200">
        Pending approvals ({approvals.length})
      </h2>
      <div className="mt-3 flex flex-col gap-3">
        {approvals.map((approval) => (
          <div
            key={approval.action_id}
            className="flex flex-col gap-2 rounded-lg border border-amber-500/20 bg-slate-950/40 p-3 sm:flex-row sm:items-center sm:justify-between"
          >
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2 text-sm">
                <Link
                  href={`/incidents/${approval.incident_id}`}
                  className="font-semibold text-slate-100 hover:text-cyan-300"
                >
                  {approval.server_id}
                </Link>
                <span className="text-slate-400">{humanize(approval.incident_type)}</span>
                <span className="font-mono text-xs text-slate-200">
                  {approval.action_name}
                </span>
                <RiskBadge risk={approval.risk} />
              </div>
              <p className="mt-1 line-clamp-2 text-xs text-slate-400">{approval.reason}</p>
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
