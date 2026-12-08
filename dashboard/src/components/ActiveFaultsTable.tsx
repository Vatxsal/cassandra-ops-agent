import { humanize, timeAgo } from "@/lib/format";
import type { Fault } from "@/lib/types";

import { EmptyState } from "./EmptyState";

type ActiveFaultsTableProps = {
  faults: Fault[];
  busyServer: string | null;
  disabled: boolean;
  onClear: (serverId: string) => void;
};

export function ActiveFaultsTable({
  faults,
  busyServer,
  disabled,
  onClear,
}: ActiveFaultsTableProps) {
  if (faults.length === 0) {
    return <EmptyState message="No active faults." />;
  }

  return (
    <div className="overflow-x-auto rounded-xl border border-slate-800">
      <table className="min-w-full divide-y divide-slate-800 text-sm">
        <thead className="bg-slate-900/60 text-xs uppercase tracking-wide text-slate-400">
          <tr>
            <th className="px-3 py-2 text-left font-medium">Server</th>
            <th className="px-3 py-2 text-left font-medium">Fault type</th>
            <th className="px-3 py-2 text-left font-medium">Cause</th>
            <th className="px-3 py-2 text-left font-medium">Severity</th>
            <th className="px-3 py-2 text-left font-medium">Started</th>
            <th className="px-3 py-2 text-right font-medium">Action</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-800">
          {faults.map((fault) => (
            <tr key={fault.server_id} className="hover:bg-slate-900/40">
              <td className="whitespace-nowrap px-3 py-2 font-mono text-xs text-slate-200">
                {fault.server_id}
              </td>
              <td className="whitespace-nowrap px-3 py-2 text-slate-300">
                {humanize(fault.fault_type)}
              </td>
              <td className="whitespace-nowrap px-3 py-2 text-slate-400">
                {humanize(fault.cause)}
              </td>
              <td className="whitespace-nowrap px-3 py-2 tabular-nums text-slate-300">
                {fault.severity.toFixed(2)}
              </td>
              <td className="whitespace-nowrap px-3 py-2 text-xs text-slate-400">
                {timeAgo(fault.started_at)}
              </td>
              <td className="whitespace-nowrap px-3 py-2 text-right">
                <button
                  type="button"
                  onClick={() => onClear(fault.server_id)}
                  disabled={disabled}
                  className="rounded-lg border border-slate-700 px-3 py-1 text-xs font-medium text-slate-300 transition hover:bg-slate-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {busyServer === fault.server_id ? "Clearing..." : "Clear"}
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
