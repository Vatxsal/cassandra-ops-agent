import { humanize } from "@/lib/format";

import { Badge, type BadgeTone } from "./Badge";

const TONES: Record<string, BadgeTone> = {
  low: "emerald",
  medium: "amber",
};

export function RiskBadge({ risk }: { risk: string }) {
  return <Badge tone={TONES[risk] ?? "slate"}>{humanize(risk)} risk</Badge>;
}
