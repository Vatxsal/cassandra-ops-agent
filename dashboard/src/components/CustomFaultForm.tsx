"use client";

import { useState } from "react";
import type { FormEvent } from "react";

import { humanize } from "@/lib/format";
import { useServers } from "@/lib/hooks";

const FAULT_TYPES = ["high_cpu", "disk_full", "service_down", "memory_leak"] as const;
const CAUSES = ["runaway_process", "traffic_surge"] as const;

const FIELD_CLASS = "field";

export type InjectPayload = {
  server_id: string;
  fault_type: string;
  cause?: string;
  severity: number;
};

type CustomFaultFormProps = {
  onSubmit: (payload: InjectPayload) => void;
  busy: boolean;
};

export function CustomFaultForm({ onSubmit, busy }: CustomFaultFormProps) {
  const servers = useServers();
  const options = servers.data ?? [];
  const [serverId, setServerId] = useState("");
  const [faultType, setFaultType] = useState<string>("high_cpu");
  const [cause, setCause] = useState<string>("runaway_process");
  const [severity, setSeverity] = useState<number>(0.9);

  const effectiveServerId = serverId || options[0]?.server_id || "";
  const disabled = busy || effectiveServerId.length === 0;

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (disabled) {
      return;
    }
    onSubmit({
      server_id: effectiveServerId,
      fault_type: faultType,
      cause: faultType === "high_cpu" ? cause : undefined,
      severity,
    });
  };

  return (
    <form onSubmit={submit} className="surface p-5">
      <h2 className="text-sm font-semibold text-zinc-100">Custom fault</h2>
      <p className="mt-0.5 text-xs text-zinc-500">Pick the exact server, fault and how severe it is.</p>
      <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <label className="flex flex-col gap-1 text-xs text-zinc-400">
          Server
          <select
            value={effectiveServerId}
            onChange={(event) => setServerId(event.target.value)}
            disabled={options.length === 0}
            className={FIELD_CLASS}
          >
            {options.length === 0 ? <option value="">No servers</option> : null}
            {options.map((server) => (
              <option key={server.server_id} value={server.server_id}>
                {server.server_id} ({server.env})
              </option>
            ))}
          </select>
        </label>

        <label className="flex flex-col gap-1 text-xs text-zinc-400">
          Fault type
          <select
            value={faultType}
            onChange={(event) => setFaultType(event.target.value)}
            className={FIELD_CLASS}
          >
            {FAULT_TYPES.map((type) => (
              <option key={type} value={type}>
                {humanize(type)}
              </option>
            ))}
          </select>
        </label>

        {faultType === "high_cpu" ? (
          <label className="flex flex-col gap-1 text-xs text-zinc-400">
            Cause
            <select
              value={cause}
              onChange={(event) => setCause(event.target.value)}
              className={FIELD_CLASS}
            >
              {CAUSES.map((option) => (
                <option key={option} value={option}>
                  {humanize(option)}
                </option>
              ))}
            </select>
          </label>
        ) : null}

        <label className="flex flex-col gap-1 text-xs text-zinc-400">
          Severity
          <div className="flex items-center gap-2">
            <input
              type="range"
              min={0.3}
              max={1}
              step={0.05}
              value={severity}
              onChange={(event) => setSeverity(Number(event.target.value))}
              className="w-full accent-cyan-400"
            />
            <span className="w-10 text-right tabular-nums text-zinc-300">
              {severity.toFixed(2)}
            </span>
          </div>
        </label>
      </div>

      <div className="mt-3">
        <button
          type="submit"
          disabled={disabled}
          className="btn btn-primary px-4"
        >
          {busy ? "Injecting..." : "Inject fault"}
        </button>
      </div>
    </form>
  );
}
