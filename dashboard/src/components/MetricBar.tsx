import clsx from "clsx";

import { formatPct } from "@/lib/format";

const WARN_THRESHOLD = 80;
const DANGER_THRESHOLD = 90;

type MetricBarProps = {
  label: string;
  value: number;
};

export function MetricBar({ label, value }: MetricBarProps) {
  const clamped = Math.min(100, Math.max(0, value));
  const tone =
    value >= DANGER_THRESHOLD
      ? "bg-red-500"
      : value >= WARN_THRESHOLD
        ? "bg-amber-500"
        : "bg-emerald-500";

  return (
    <div>
      <div className="flex items-center justify-between text-xs text-slate-400">
        <span>{label}</span>
        <span className="tabular-nums text-slate-300">{formatPct(clamped)}</span>
      </div>
      <div className="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
        <div className={clsx("h-full rounded-full", tone)} style={{ width: `${clamped}%` }} />
      </div>
    </div>
  );
}
