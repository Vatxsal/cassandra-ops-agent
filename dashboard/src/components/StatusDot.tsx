import clsx from "clsx";

const DOT_CLASSES: Record<string, string> = {
  healthy: "bg-emerald-400",
  degraded: "bg-amber-400",
  down: "bg-red-500",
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
        DOT_CLASSES[status] ?? "bg-slate-400",
        className,
      )}
    />
  );
}
