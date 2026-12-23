"use client";

import clsx from "clsx";
import { Activity, FlaskConical, LayoutDashboard, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { useHealth, usePendingApprovals } from "@/lib/hooks";

type NavItem = {
  href: string;
  label: string;
  icon: LucideIcon;
  match: (pathname: string) => boolean;
};

const NAV: NavItem[] = [
  {
    href: "/",
    label: "Overview",
    icon: LayoutDashboard,
    match: (pathname) => pathname === "/" || pathname.startsWith("/incidents"),
  },
  {
    href: "/simulator",
    label: "Simulator",
    icon: FlaskConical,
    match: (pathname) => pathname.startsWith("/simulator"),
  },
];

function Logo() {
  return (
    <Link href="/" className="flex items-center gap-3">
      <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-400 to-violet-500 shadow-[0_0_24px_-4px_rgba(34,211,238,0.6)]">
        <Activity className="h-5 w-5 text-white" />
      </span>
      <span className="leading-tight">
        <span className="block text-sm font-semibold tracking-tight text-white">Ops Agent</span>
        <span className="block text-[11px] text-zinc-500">Server operations</span>
      </span>
    </Link>
  );
}

function StatusRow({ label, ok, okText, badText }: { label: string; ok: boolean; okText: string; badText: string }) {
  return (
    <div className="flex items-center justify-between text-xs">
      <span className="text-zinc-400">{label}</span>
      <span className={clsx("inline-flex items-center gap-1.5 font-medium", ok ? "text-emerald-300" : "text-rose-300")}>
        <span className="relative flex h-2 w-2">
          {ok ? (
            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-60" />
          ) : null}
          <span className={clsx("relative inline-flex h-2 w-2 rounded-full", ok ? "bg-emerald-400" : "bg-rose-500")} />
        </span>
        {ok ? okText : badText}
      </span>
    </div>
  );
}

export function Sidebar() {
  const pathname = usePathname();
  const health = useHealth();
  const pending = usePendingApprovals();
  const pendingCount = pending.data?.length ?? 0;
  const apiUp = !health.error && health.data?.status === "ok";
  const dbUp = apiUp && health.data?.cassandra === true;

  return (
    <>
      {/* Desktop: fixed sidebar */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col border-r border-white/[0.06] bg-black/25 px-4 py-6 backdrop-blur-xl lg:flex">
        <div className="px-2">
          <Logo />
        </div>

        <nav className="mt-8 flex flex-col gap-1" aria-label="Main">
          <span className="eyebrow px-3 pb-1">Workspace</span>
          {NAV.map((item) => {
            const active = item.match(pathname);
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={clsx(
                  "group relative flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition",
                  active ? "bg-white/[0.07] text-white" : "text-zinc-400 hover:bg-white/[0.04] hover:text-zinc-100",
                )}
              >
                {active ? (
                  <span className="absolute left-0 top-1/2 h-5 w-[3px] -translate-y-1/2 rounded-r-full bg-cyan-400 shadow-[0_0_12px_rgba(34,211,238,0.8)]" />
                ) : null}
                <Icon className={clsx("h-4 w-4", active ? "text-cyan-300" : "text-zinc-500 group-hover:text-zinc-300")} />
                {item.label}
                {item.href === "/" && pendingCount > 0 ? (
                  <span className="ml-auto rounded-full bg-amber-400/15 px-2 py-0.5 text-[11px] font-semibold text-amber-300 ring-1 ring-inset ring-amber-400/30">
                    {pendingCount}
                  </span>
                ) : null}
              </Link>
            );
          })}
        </nav>

        <div className="surface mt-auto flex flex-col gap-2.5 p-4">
          <span className="eyebrow">System</span>
          <StatusRow label="API" ok={apiUp} okText="Live" badText="Unreachable" />
          <StatusRow label="Database" ok={dbUp} okText="Connected" badText="Offline" />
        </div>
      </aside>

      {/* Mobile and tablet: slim top bar */}
      <header className="sticky top-0 z-30 flex items-center gap-4 border-b border-white/[0.06] bg-black/40 px-4 py-3 backdrop-blur-xl lg:hidden">
        <Logo />
        <nav className="ml-auto flex items-center gap-1" aria-label="Main">
          {NAV.map((item) => {
            const active = item.match(pathname);
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={clsx(
                  "inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium",
                  active ? "bg-white/[0.08] text-white" : "text-zinc-400",
                )}
              >
                <Icon className="h-3.5 w-3.5" />
                {item.label}
              </Link>
            );
          })}
          <span
            title={apiUp ? "API live" : "API unreachable"}
            className={clsx("ml-1 h-2.5 w-2.5 rounded-full", apiUp ? "bg-emerald-400" : "bg-rose-500")}
          />
        </nav>
      </header>
    </>
  );
}
