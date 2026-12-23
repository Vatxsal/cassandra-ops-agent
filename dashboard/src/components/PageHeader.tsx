import type { ReactNode } from "react";

type PageHeaderProps = {
  eyebrow: string;
  title: string;
  description?: string;
  right?: ReactNode;
};

export function PageHeader({ eyebrow, title, description, right }: PageHeaderProps) {
  return (
    <div className="flex animate-fade-up flex-wrap items-end justify-between gap-4">
      <div>
        <span className="eyebrow">{eyebrow}</span>
        <h1 className="mt-1 bg-gradient-to-b from-white to-zinc-400 bg-clip-text text-3xl font-semibold tracking-tight text-transparent">
          {title}
        </h1>
        {description ? <p className="mt-1.5 max-w-xl text-sm text-zinc-400">{description}</p> : null}
      </div>
      {right}
    </div>
  );
}

type SectionHeaderProps = {
  title: string;
  hint?: string;
  right?: ReactNode;
};

export function SectionHeader({ title, hint, right }: SectionHeaderProps) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h2 className="text-base font-semibold tracking-tight text-zinc-100">{title}</h2>
        {hint ? <p className="mt-0.5 text-xs text-zinc-500">{hint}</p> : null}
      </div>
      {right}
    </div>
  );
}
