"use client";

import clsx from "clsx";
import { ChevronDown, SlidersHorizontal } from "lucide-react";
import { useEffect, useState } from "react";
import type { ReactNode } from "react";

const STORAGE_KEY = "ops.controls.open";

/** Collapsible home for the demo controls; the choice is remembered in this browser. */
export function ControlsPanel({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(true);

  useEffect(() => {
    if (window.localStorage.getItem(STORAGE_KEY) === "closed") {
      setOpen(false);
    }
  }, []);

  const toggle = () => {
    const next = !open;
    setOpen(next);
    window.localStorage.setItem(STORAGE_KEY, next ? "open" : "closed");
  };

  return (
    <section className="flex flex-col gap-4">
      <button
        type="button"
        onClick={toggle}
        aria-expanded={open}
        className="surface surface-interactive flex items-center gap-3 px-4 py-3 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-300/60"
      >
        <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-cyan-400/10 text-cyan-300">
          <SlidersHorizontal className="h-4 w-4" />
        </span>
        <span className="flex-1">
          <span className="block text-sm font-semibold text-zinc-100">Demo controls</span>
          <span className="block text-xs text-zinc-500">Throw an error and email alerts</span>
        </span>
        <ChevronDown className={clsx("h-4 w-4 text-zinc-500 transition-transform duration-200", open && "rotate-180")} />
      </button>
      {open ? <div className="grid animate-fade-up gap-4 lg:grid-cols-2">{children}</div> : null}
    </section>
  );
}
