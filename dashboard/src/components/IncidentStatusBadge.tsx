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

const IN_PROGRESS = new Set(["investigating", "awaiting_approval", "remediating", "verifying"]);

export function IncidentStatusBadge({ status }: { status: string }) {
  return (
    <Badge tone={TONES[status] ?? "slate"} dot pulse={IN_PROGRESS.has(status)}>
      {humanize(status)}
    </Badge>
  );
}
