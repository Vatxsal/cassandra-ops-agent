import { CheckCircle2 } from "lucide-react";
import Link from "next/link";

import { humanize, timeAgo } from "@/lib/format";
import type { Incident } from "@/lib/types";

import { EmptyState } from "./EmptyState";
import { IncidentStatusBadge } from "./IncidentStatusBadge";
import { SeverityBadge } from "./SeverityBadge";

export function RecentIncidentsTable({ incidents }: { incidents: Incident[] }) {
  if (incidents.length === 0) {
    return <EmptyState icon={CheckCircle2} message="No incidents yet" hint="Everything is calm." />;
  }

  return (
    <div className="surface overflow-hidden">
      <div className="overflow-x-auto">
        <table className="min-w-full text-sm">
          <thead>
            <tr className="border-b border-white/[0.06] text-left">
              {["Severity", "Status", "Server", "Incident", "Opened"].map((heading) => (
                <th key={heading} className="eyebrow px-4 py-3 font-semibold">
                  {heading}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-white/[0.05]">
            {incidents.map((incident) => (
              <tr key={incident.incident_id} className="group transition hover:bg-white/[0.035]">
                <td className="px-4 py-3">
                  <SeverityBadge severity={incident.severity} />
                </td>
                <td className="px-4 py-3">
                  <IncidentStatusBadge status={incident.status} />
                </td>
                <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-zinc-300">
                  {incident.server_id}
                </td>
                <td className="px-4 py-3">
                  <Link
                    href={`/incidents/${incident.incident_id}`}
                    className="font-medium text-zinc-100 transition group-hover:text-cyan-300"
                  >
                    {incident.title}
                  </Link>
                  <div className="text-xs text-zinc-500">{humanize(incident.incident_type)}</div>
                </td>
                <td className="whitespace-nowrap px-4 py-3 text-xs text-zinc-400">
                  {timeAgo(incident.created_at)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
