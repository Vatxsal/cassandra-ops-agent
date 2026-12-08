import { humanize } from "@/lib/format";

import { Badge, type BadgeTone } from "./Badge";

const TONES: Record<string, BadgeTone> = {
  pending_approval: "amber",
  approved: "sky",
  executed: "emerald",
  rejected: "red",
  failed: "red",
};

export function ActionStatusBadge({ status }: { status: string }) {
  return <Badge tone={TONES[status] ?? "slate"}>{humanize(status)}</Badge>;
}
