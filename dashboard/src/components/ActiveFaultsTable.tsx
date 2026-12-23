import { CircleCheck } from "lucide-react";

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
    return <EmptyState icon={CircleCheck} message="No active faults" hint="The fleet is running clean." />;
  }

  return (
    <div className="surface overflow-hidden">
      <div className="overflow-x-auto">
      <table className="min-w-full text-sm">
        <thead className="border-b border-white/[0.06]">
          <tr>
            <th className="eyebrow px-4 py-3 text-left font-semibold">Server</th>
            <th className="eyebrow px-4 py-3 text-left font-semibold">Fault type</th>
            <th className="eyebrow px-4 py-3 text-left font-semibold">Cause</th>
            <th className="eyebrow px-4 py-3 text-left font-semibold">Severity</th>
            <th className="eyebrow px-4 py-3 text-left font-semibold">Started</th>
            <th className="eyebrow px-4 py-3 text-right font-semibold">Action</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-white/[0.05]">
          {faults.map((fault) => (
            <tr key={fault.server_id} className="transition hover:bg-white/[0.035]">
              <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-zinc-100">
                {fault.server_id}
              </td>
              <td className="whitespace-nowrap px-4 py-3 text-zinc-300">
                {humanize(fault.fault_type)}
              </td>
              <td className="whitespace-nowrap px-4 py-3 text-zinc-400">
                {humanize(fault.cause)}
              </td>
              <td className="whitespace-nowrap px-4 py-3 tabular-nums text-zinc-300">
                {fault.severity.toFixed(2)}
              </td>
              <td className="whitespace-nowrap px-4 py-3 text-xs text-zinc-400">
                {timeAgo(fault.started_at)}
              </td>
              <td className="whitespace-nowrap px-4 py-3 text-right">
                <button
                  type="button"
                  onClick={() => onClear(fault.server_id)}
                  disabled={disabled}
                  className="btn btn-ghost"
                >
                  {busyServer === fault.server_id ? "Clearing..." : "Clear"}
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      </div>
    </div>
  );
}
