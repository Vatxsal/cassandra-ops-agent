"use client";

import { Activity, ShieldAlert } from "lucide-react";
import Link from "next/link";

import { useHealth, usePendingApprovals } from "@/lib/hooks";

export function TopBar() {
  const health = useHealth();
  const pending = usePendingApprovals();
  const pendingCount = pending.data?.length ?? 0;
  const live = !health.error && health.data?.status === "ok";

  return (
    <header className="sticky top-0 z-30 border-b border-slate-800 bg-slate-950/80 backdrop-blur">
      <div className="mx-auto flex w-full max-w-7xl flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3">
        <Link href="/" className="flex items-center gap-2 text-lg font-semibold">
          <Activity className="h-5 w-5 text-cyan-400" />
          Ops Agent
        </Link>

        <nav className="flex items-center gap-3 text-sm text-slate-400">
          <Link href="/" className="transition hover:text-slate-100">
            Overview
          </Link>
          <Link href="/simulator" className="transition hover:text-slate-100">
            Simulator
          </Link>
        </nav>

        {pendingCount > 0 ? (
          <Link
            href="/"
            className="inline-flex items-center gap-1 rounded-full bg-amber-500/15 px-2.5 py-1 text-xs font-medium text-amber-300 ring-1 ring-inset ring-amber-500/30"
          >
            <ShieldAlert className="h-3.5 w-3.5" />
            Pending approvals ({pendingCount})
          </Link>
        ) : null}

        <div className="ml-auto flex items-center gap-2 text-sm">
          {live ? (
            <>
              <span className="relative flex h-2.5 w-2.5">
                <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-75" />
                <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-emerald-400" />
              </span>
              <span className="text-emerald-300">Live</span>
            </>
          ) : (
            <>
              <span className="h-2.5 w-2.5 rounded-full bg-red-500" />
              <span className="text-red-300">API unreachable</span>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
