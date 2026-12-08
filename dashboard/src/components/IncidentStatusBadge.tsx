import { humanize } from "@/lib/format";

import { Badge, type BadgeTone } from "./Badge";

const TONES: Record<string, BadgeTone> = {
  open: "slate",
  investigating: "sky",
  awaiting_approval: "amber",
  remediating: "violet",
  verifying: "indigo",
  resolved: "emerald",
  escalated: "red",
};

export function IncidentStatusBadge({ status }: { status: string }) {
  return (
    <Badge tone={TONES[status] ?? "slate"}>
      {status === "awaiting_approval" ? (
        <span className="relative flex h-1.5 w-1.5">
          <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-amber-400 opacity-75" />
          <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-amber-400" />
        </span>
      ) : null}
      {humanize(status)}
    </Badge>
  );
}
