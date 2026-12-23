import clsx from "clsx";
import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

export type StatTone = "default" | "emerald" | "amber" | "red" | "sky" | "violet";

const TONES: Record<StatTone, { value: string; chip: string; glow: string }> = {
  default: { value: "text-zinc-100", chip: "bg-white/[0.06] text-zinc-300", glow: "bg-zinc-400/10" },
  emerald: { value: "text-emerald-300", chip: "bg-emerald-400/10 text-emerald-300", glow: "bg-emerald-400/15" },
  amber: { value: "text-amber-300", chip: "bg-amber-400/10 text-amber-300", glow: "bg-amber-400/15" },
  red: { value: "text-red-300", chip: "bg-red-400/10 text-red-300", glow: "bg-red-400/15" },
  sky: { value: "text-sky-300", chip: "bg-sky-400/10 text-sky-300", glow: "bg-sky-400/15" },
  violet: { value: "text-violet-300", chip: "bg-violet-400/10 text-violet-300", glow: "bg-violet-400/15" },
};

type StatCardProps = {
  label: string;
  value: ReactNode;
  hint?: string;
  tone?: StatTone;
  icon?: LucideIcon;
};

export function StatCard({ label, value, hint, tone = "default", icon: Icon }: StatCardProps) {
  const style = TONES[tone];
  return (
    <div className="surface surface-interactive overflow-hidden p-4">
      <span
        aria-hidden
        className={clsx("pointer-events-none absolute -right-6 -top-6 h-24 w-24 rounded-full blur-2xl", style.glow)}
      />
      <div className="relative flex items-center gap-2">
        {Icon ? (
          <span className={clsx("flex h-7 w-7 items-center justify-center rounded-lg", style.chip)}>
            <Icon className="h-4 w-4" />
          </span>
        ) : null}
        <span className="eyebrow">{label}</span>
      </div>
      <div className={clsx("relative mt-3 text-3xl font-semibold tabular-nums tracking-tight", style.value)}>
        {value}
      </div>
      {hint ? <div className="relative mt-1 text-xs text-zinc-500">{hint}</div> : null}
    </div>
  );
}
