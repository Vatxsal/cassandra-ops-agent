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
  const hot = value >= DANGER_THRESHOLD;
  const warm = value >= WARN_THRESHOLD;

  return (
    <div className="min-w-0">
      <div className="eyebrow">{label}</div>
      <div
        className={clsx(
          "mt-1 text-lg font-semibold tabular-nums leading-none",
          hot ? "text-red-300" : warm ? "text-amber-300" : "text-zinc-100",
        )}
      >
        {formatPct(clamped)}
      </div>
      <div className="mt-2 h-1 w-full overflow-hidden rounded-full bg-white/[0.07]">
        <div
          className={clsx(
            "h-full rounded-full transition-all duration-700",
            hot
              ? "bg-gradient-to-r from-red-500 to-rose-400"
              : warm
                ? "bg-gradient-to-r from-amber-500 to-yellow-300"
                : "bg-gradient-to-r from-emerald-500 to-cyan-300",
          )}
          style={{ width: `${clamped}%` }}
        />
      </div>
    </div>
  );
}
