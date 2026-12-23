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
  slate: "bg-zinc-400/10 text-zinc-300 ring-zinc-400/20",
  sky: "bg-sky-400/10 text-sky-300 ring-sky-400/25",
  amber: "bg-amber-400/10 text-amber-300 ring-amber-400/25",
  emerald: "bg-emerald-400/10 text-emerald-300 ring-emerald-400/25",
  rose: "bg-rose-400/10 text-rose-300 ring-rose-400/25",
  red: "bg-red-400/10 text-red-300 ring-red-400/25",
  orange: "bg-orange-400/10 text-orange-300 ring-orange-400/25",
  violet: "bg-violet-400/10 text-violet-300 ring-violet-400/25",
  indigo: "bg-indigo-400/10 text-indigo-300 ring-indigo-400/25",
  yellow: "bg-yellow-400/10 text-yellow-300 ring-yellow-400/25",
};

type BadgeProps = {
  children: ReactNode;
  tone?: BadgeTone;
  /** Show a small status dot before the text. */
  dot?: boolean;
  /** Pulse the dot to show something is in progress. */
  pulse?: boolean;
  className?: string;
};

export function Badge({ children, tone = "slate", dot = false, pulse = false, className }: BadgeProps) {
  return (
    <span
      className={clsx(
        "inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[11px] font-medium ring-1 ring-inset",
        TONE_CLASSES[tone],
        className,
      )}
    >
      {dot ? (
        <span className="relative flex h-1.5 w-1.5">
          {pulse ? (
            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-current opacity-60" />
          ) : null}
          <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-current" />
        </span>
      ) : null}
      {children}
    </span>
  );
}
