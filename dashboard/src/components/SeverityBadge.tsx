import { humanize } from "@/lib/format";

import { Badge, type BadgeTone } from "./Badge";

const TONES: Record<string, BadgeTone> = {
  medium: "yellow",
  high: "orange",
  critical: "red",
};

export function SeverityBadge({ severity }: { severity: string }) {
  return (
    <Badge tone={TONES[severity] ?? "slate"} dot>
      {humanize(severity)}
    </Badge>
  );
}
