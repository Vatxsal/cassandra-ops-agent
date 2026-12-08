import Link from "next/link";

import { humanize, timeAgo } from "@/lib/format";
import type { Incident } from "@/lib/types";

import { EmptyState } from "./EmptyState";
import { IncidentStatusBadge } from "./IncidentStatusBadge";
import { SeverityBadge } from "./SeverityBadge";

export function RecentIncidentsTable({ incidents }: { incidents: Incident[] }) {
  if (incidents.length === 0) {
    return <EmptyState message="No incidents yet. Everything is calm." />;
  }

  return (
    <div className="overflow-x-auto rounded-xl border border-slate-800">
      <table className="min-w-full divide-y divide-slate-800 text-sm">
        <thead className="bg-slate-900/60 text-xs uppercase tracking-wide text-slate-400">
          <tr>
            <th className="px-3 py-2 text-left font-medium">Severity</th>
            <th className="px-3 py-2 text-left font-medium">Status</th>
            <th className="px-3 py-2 text-left font-medium">Server</th>
            <th className="px-3 py-2 text-left font-medium">Type</th>
            <th className="px-3 py-2 text-left font-medium">Title</th>
            <th className="px-3 py-2 text-left font-medium">Created</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-800">
          {incidents.map((incident) => (
            <tr key={incident.incident_id} className="hover:bg-slate-900/40">
              <td className="px-3 py-2">
                <SeverityBadge severity={incident.severity} />
              </td>
              <td className="px-3 py-2">
                <IncidentStatusBadge status={incident.status} />
              </td>
              <td className="whitespace-nowrap px-3 py-2 font-mono text-xs text-slate-300">
                {incident.server_id}
              </td>
              <td className="whitespace-nowrap px-3 py-2 text-slate-400">
                {humanize(incident.incident_type)}
              </td>
              <td className="px-3 py-2">
                <Link
                  href={`/incidents/${incident.incident_id}`}
                  className="text-slate-200 hover:text-cyan-300"
                >
                  {incident.title}
                </Link>
              </td>
              <td className="whitespace-nowrap px-3 py-2 text-xs text-slate-400">
                {timeAgo(incident.created_at)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
