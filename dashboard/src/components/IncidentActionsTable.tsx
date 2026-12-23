import { Wrench } from "lucide-react";

import { timeAgo } from "@/lib/format";
import type { Action } from "@/lib/types";

import { ActionStatusBadge } from "./ActionStatusBadge";
import { EmptyState } from "./EmptyState";
import { RiskBadge } from "./RiskBadge";

export function IncidentActionsTable({ actions }: { actions: Action[] }) {
  if (actions.length === 0) {
    return <EmptyState icon={Wrench} message="No actions yet" hint="The agent has not proposed a fix." />;
  }

  return (
    <div className="surface overflow-hidden">
      <div className="overflow-x-auto">
      <table className="min-w-full text-sm">
        <thead className="border-b border-white/[0.06]">
          <tr>
            <th className="eyebrow px-4 py-3 text-left font-semibold">Action</th>
            <th className="eyebrow px-4 py-3 text-left font-semibold">Risk</th>
            <th className="eyebrow px-4 py-3 text-left font-semibold">Status</th>
            <th className="eyebrow px-4 py-3 text-left font-semibold">Approved by</th>
            <th className="eyebrow px-4 py-3 text-left font-semibold">Result</th>
            <th className="eyebrow px-4 py-3 text-left font-semibold">Time</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-white/[0.05]">
          {actions.map((action) => (
            <tr key={action.action_id} className="transition hover:bg-white/[0.035]">
              <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-zinc-100">
                {action.action_name}
              </td>
              <td className="px-4 py-3">
                <RiskBadge risk={action.risk} />
              </td>
              <td className="px-4 py-3">
                <ActionStatusBadge status={action.status} />
              </td>
              <td className="whitespace-nowrap px-4 py-3 text-xs text-zinc-300">
                {action.approved_by ?? "-"}
              </td>
              <td className="max-w-[24rem] px-4 py-3 text-xs text-zinc-400">
                {action.result ?? "-"}
              </td>
              <td className="whitespace-nowrap px-4 py-3 text-xs text-zinc-400">
                {timeAgo(action.updated_at)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      </div>
    </div>
  );
}
