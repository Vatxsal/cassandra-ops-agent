import clsx from "clsx";
import type { ReactNode } from "react";

export type BadgeTone =
  | "slate"
  | "sky"
  | "amber"
  | "emerald"
  | "rose"
  | "red"
  | "orange"
  | "violet"
  | "indigo"
  | "yellow";

const TONE_CLASSES: Record<BadgeTone, string> = {
  slate: "bg-slate-500/15 text-slate-300 ring-slate-500/30",
  sky: "bg-sky-500/15 text-sky-300 ring-sky-500/30",
  amber: "bg-amber-500/15 text-amber-300 ring-amber-500/30",
  emerald: "bg-emerald-500/15 text-emerald-300 ring-emerald-500/30",
  rose: "bg-rose-500/15 text-rose-300 ring-rose-500/30",
  red: "bg-red-500/15 text-red-300 ring-red-500/30",
  orange: "bg-orange-500/15 text-orange-300 ring-orange-500/30",
  violet: "bg-violet-500/15 text-violet-300 ring-violet-500/30",
  indigo: "bg-indigo-500/15 text-indigo-300 ring-indigo-500/30",
  yellow: "bg-yellow-500/15 text-yellow-300 ring-yellow-500/30",
};

type BadgeProps = {
  children: ReactNode;
  tone?: BadgeTone;
  className?: string;
};

export function Badge({ children, tone = "slate", className }: BadgeProps) {
  return (
    <span
      className={clsx(
        "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset",
        TONE_CLASSES[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}
