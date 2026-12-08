import type { ReactNode } from "react";

type EmptyStateProps = {
  message: string;
  hint?: ReactNode;
};

export function EmptyState({ message, hint }: EmptyStateProps) {
  return (
    <div className="rounded-xl border border-dashed border-slate-800 bg-slate-900/40 p-8 text-center">
      <p className="text-sm text-slate-300">{message}</p>
      {hint ? <p className="mt-1 text-xs text-slate-500">{hint}</p> : null}
    </div>
  );
}
