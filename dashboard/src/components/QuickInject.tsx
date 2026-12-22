"use client";

import { useState } from "react";
import { mutate } from "swr";

import { useToast } from "@/components/ToastProvider";
import { apiPost } from "@/lib/api";
import type { Fault, Server } from "@/lib/types";

type QuickFault = {
  label: string;
  fault_type: string;
  cause?: string;
};

const QUICK_FAULTS: QuickFault[] = [
  { label: "High CPU", fault_type: "high_cpu", cause: "runaway_process" },
  { label: "System load", fault_type: "high_cpu", cause: "traffic_surge" },
  { label: "Disk full", fault_type: "disk_full" },
  { label: "Memory leak", fault_type: "memory_leak" },
  { label: "Service down", fault_type: "service_down" },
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
    <section className="flex flex-col gap-3 rounded-xl border border-slate-800 bg-slate-900/60 p-4">
      <div>
        <h2 className="text-lg font-semibold">Throw an error</h2>
        <p className="text-sm text-slate-400">
          Pick a server and inject a fault. The detector opens an incident and the agent reacts.
        </p>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <select
          value={serverId}
          onChange={(event) => setSelected(event.target.value)}
          disabled={busy !== null}
          aria-label="Server"
          className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-300"
        >
          {servers.map((server) => (
            <option key={server.server_id} value={server.server_id}>
              {server.server_id} ({server.env})
            </option>
          ))}
        </select>
        {QUICK_FAULTS.map((fault) => (
          <button
            key={fault.label}
            type="button"
            onClick={() => {
              void inject(fault);
            }}
            disabled={busy !== null || !serverId}
            className="rounded-lg bg-cyan-500 px-3 py-1.5 text-xs font-semibold text-cyan-950 transition hover:bg-cyan-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-300 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {busy === fault.label ? "Injecting..." : fault.label}
          </button>
        ))}
      </div>
    </section>
  );
}
