import clsx from "clsx";

export function Skeleton({ className }: { className?: string }) {
  return (
    <div
      className={clsx(
        "animate-shimmer rounded-2xl bg-[linear-gradient(110deg,rgba(255,255,255,0.03)_30%,rgba(255,255,255,0.08)_50%,rgba(255,255,255,0.03)_70%)] bg-[length:200%_100%]",
        className,
      )}
    />
  );
}
