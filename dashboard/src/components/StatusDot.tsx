import clsx from "clsx";

const DOT_CLASSES: Record<string, string> = {
  healthy: "bg-emerald-400 shadow-[0_0_10px_rgba(52,211,153,0.7)]",
  degraded: "bg-amber-400 shadow-[0_0_10px_rgba(251,191,36,0.7)]",
  down: "bg-red-500 shadow-[0_0_10px_rgba(239,68,68,0.8)]",
};

type StatusDotProps = {
  status: string;
  className?: string;
};

export function StatusDot({ status, className }: StatusDotProps) {
  return (
    <span
      title={status}
      aria-label={status}
      className={clsx(
        "inline-block h-2.5 w-2.5 rounded-full",
        DOT_CLASSES[status] ?? "bg-zinc-400",
        className,
      )}
    />
  );
}
