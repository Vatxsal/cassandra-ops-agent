import { Badge, type BadgeTone } from "./Badge";

const TONES: Record<string, BadgeTone> = {
  prod: "rose",
  staging: "sky",
};

export function EnvBadge({ env }: { env: string }) {
  return <Badge tone={TONES[env] ?? "slate"}>{env}</Badge>;
}
