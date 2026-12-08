import clsx from "clsx";
import type { ReactNode } from "react";

export type StatTone = "default" | "emerald" | "amber" | "red" | "sky" | "violet";

const VALUE_CLASSES: Record<StatTone, string> = {
  default: "text-slate-100",
  emerald: "text-emerald-300",
  amber: "text-amber-300",
  red: "text-red-300",
  sky: "text-sky-300",
  violet: "text-violet-300",
};

type StatCardProps = {
  label: string;
  value: ReactNode;
  hint?: string;
  tone?: StatTone;
};

export function StatCard({ label, value, hint, tone = "default" }: StatCardProps) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
      <div className="text-xs uppercase tracking-wide text-slate-400">{label}</div>
      <div className={clsx("mt-1 text-2xl font-semibold tabular-nums", VALUE_CLASSES[tone])}>
        {value}
      </div>
      {hint ? <div className="mt-1 text-xs text-slate-500">{hint}</div> : null}
    </div>
  );
}
