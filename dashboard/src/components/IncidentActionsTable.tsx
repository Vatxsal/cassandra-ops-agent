import { timeAgo } from "@/lib/format";
import type { Action } from "@/lib/types";

import { ActionStatusBadge } from "./ActionStatusBadge";
import { EmptyState } from "./EmptyState";
import { RiskBadge } from "./RiskBadge";

export function IncidentActionsTable({ actions }: { actions: Action[] }) {
  if (actions.length === 0) {
    return <EmptyState message="No actions yet." />;
  }

  return (
    <div className="overflow-x-auto rounded-xl border border-slate-800">
      <table className="min-w-full divide-y divide-slate-800 text-sm">
        <thead className="bg-slate-900/60 text-xs uppercase tracking-wide text-slate-400">
          <tr>
            <th className="px-3 py-2 text-left font-medium">Action</th>
            <th className="px-3 py-2 text-left font-medium">Risk</th>
            <th className="px-3 py-2 text-left font-medium">Status</th>
            <th className="px-3 py-2 text-left font-medium">Approved by</th>
            <th className="px-3 py-2 text-left font-medium">Result</th>
            <th className="px-3 py-2 text-left font-medium">Time</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-800">
          {actions.map((action) => (
            <tr key={action.action_id} className="hover:bg-slate-900/40">
              <td className="whitespace-nowrap px-3 py-2 font-mono text-xs text-slate-200">
                {action.action_name}
              </td>
              <td className="px-3 py-2">
                <RiskBadge risk={action.risk} />
              </td>
              <td className="px-3 py-2">
                <ActionStatusBadge status={action.status} />
              </td>
              <td className="whitespace-nowrap px-3 py-2 text-xs text-slate-300">
                {action.approved_by ?? "-"}
              </td>
              <td className="max-w-[24rem] px-3 py-2 text-xs text-slate-400">
                {action.result ?? "-"}
              </td>
              <td className="whitespace-nowrap px-3 py-2 text-xs text-slate-400">
                {timeAgo(action.updated_at)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
