"use client";

import { Zap } from "lucide-react";
import { useState } from "react";
import { mutate } from "swr";

import { useToast } from "@/components/ToastProvider";
import { apiPost } from "@/lib/api";
import type { Fault, Server } from "@/lib/types";

import { FAULT_ICONS } from "./faultMeta";

type QuickFault = {
  label: string;
  fault_type: string;
  cause?: string;
  icon: string;
};

const QUICK_FAULTS: QuickFault[] = [
  { label: "High CPU", fault_type: "high_cpu", cause: "runaway_process", icon: "high_cpu" },
  { label: "System load", fault_type: "high_cpu", cause: "traffic_surge", icon: "traffic_surge" },
  { label: "Disk full", fault_type: "disk_full", icon: "disk_full" },
  { label: "Memory leak", fault_type: "memory_leak", icon: "memory_leak" },
  { label: "Service down", fault_type: "service_down", icon: "service_down" },
];

const REVALIDATE_KEYS = ["/simulator/faults", "/servers", "/stats"];

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Request failed";
}

export function QuickInject({ servers }: { servers: Server[] }) {
  const toast = useToast();
  const [selected, setSelected] = useState("");
  const [busy, setBusy] = useState<string | null>(null);

  const serverId = servers.some((server) => server.server_id === selected)
    ? selected
    : (servers[0]?.server_id ?? "");

  const inject = async (fault: QuickFault) => {
    if (busy || !serverId) {
      return;
    }
    setBusy(fault.label);
    try {
      await apiPost<Fault>("/simulator/inject", {
        server_id: serverId,
        fault_type: fault.fault_type,
        cause: fault.cause,
        severity: 0.9,
      });
      toast.success(`Injected ${fault.label} on ${serverId}`);
      await Promise.all(REVALIDATE_KEYS.map((key) => mutate(key)));
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy(null);
    }
  };

  return (
    <section className="surface flex flex-col gap-4 p-5">
      <div className="flex items-start gap-3">
        <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-rose-400/10 text-rose-300">
          <Zap className="h-4 w-4" />
        </span>
        <div>
          <h2 className="text-sm font-semibold text-zinc-100">Throw an error</h2>
          <p className="mt-0.5 text-xs text-zinc-500">
            Inject a fault. The detector opens an incident and the agent reacts.
          </p>
        </div>
      </div>
      <select
        value={serverId}
        onChange={(event) => setSelected(event.target.value)}
        disabled={busy !== null}
        aria-label="Server"
        className="field w-full"
      >
        {servers.map((server) => (
          <option key={server.server_id} value={server.server_id}>
            {server.server_id} ({server.env})
          </option>
        ))}
      </select>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
        {QUICK_FAULTS.map((fault) => {
          const Icon = FAULT_ICONS[fault.icon] ?? Zap;
          return (
            <button
              key={fault.label}
              type="button"
              onClick={() => {
                void inject(fault);
              }}
              disabled={busy !== null || !serverId}
              className="btn btn-ghost justify-start py-2"
            >
              <Icon className="h-3.5 w-3.5 text-rose-300" />
              {busy === fault.label ? "Injecting..." : fault.label}
            </button>
          );
        })}
      </div>
    </section>
  );
}
