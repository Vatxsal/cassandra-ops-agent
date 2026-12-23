"use client";

import { useState } from "react";
import { mutate } from "swr";

import { ActiveFaultsTable } from "@/components/ActiveFaultsTable";
import { CustomFaultForm, type InjectPayload } from "@/components/CustomFaultForm";
import { PageHeader, SectionHeader } from "@/components/PageHeader";
import { ScenarioCard } from "@/components/ScenarioCard";
import { useToast } from "@/components/ToastProvider";
import { apiPost } from "@/lib/api";
import { useFaults } from "@/lib/hooks";
import type { Fault } from "@/lib/types";

type Scenario = {
  title: string;
  description: string;
  server_id: string;
  fault_type: string;
  cause?: string;
};

const SCENARIOS: Scenario[] = [
  {
    title: "Auto-fix demo",
    description: "Staging runaway process — fixed automatically.",
    server_id: "api-02",
    fault_type: "high_cpu",
    cause: "runaway_process",
  },
  {
    title: "Approval demo",
    description: "Prod traffic surge — needs human approval.",
    server_id: "web-01",
    fault_type: "high_cpu",
    cause: "traffic_surge",
  },
  {
    title: "Outage demo",
    description: "Prod service outage — restart needs approval.",
    server_id: "db-01",
    fault_type: "service_down",
  },
  {
    title: "Slow burn",
    description: "Staging memory leak — restart runs automatically.",
    server_id: "worker-01",
    fault_type: "memory_leak",
  },
  {
    title: "Disk filling",
    description: "Prod disk filling — log cleanup is low risk.",
    server_id: "web-02",
    fault_type: "disk_full",
  },
];

const REVALIDATE_KEYS = ["/simulator/faults", "/servers", "/stats"];
const CLEAR_PREFIX = "clear:";

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Request failed";
}

export default function SimulatorPage() {
  const toast = useToast();
  const faults = useFaults();
  const [busy, setBusy] = useState<string | null>(null);

  const revalidate = async () => {
    await Promise.all(REVALIDATE_KEYS.map((key) => mutate(key)));
  };

  const inject = async (key: string, payload: InjectPayload) => {
    if (busy) {
      return;
    }
    setBusy(key);
    try {
      await apiPost<Fault>("/simulator/inject", payload);
      toast.success(`Injected ${payload.fault_type} on ${payload.server_id}`);
      await revalidate();
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy(null);
    }
  };

  const clear = async (serverId: string) => {
    if (busy) {
      return;
    }
    setBusy(`${CLEAR_PREFIX}${serverId}`);
    try {
      await apiPost<{ cleared: boolean }>("/simulator/clear", {
        server_id: serverId,
      });
      toast.success(`Cleared fault on ${serverId}`);
      await revalidate();
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy(null);
    }
  };

  const disabled = busy !== null;
  let clearingServer: string | null = null;
  if (busy !== null && busy.startsWith(CLEAR_PREFIX)) {
    clearingServer = busy.slice(CLEAR_PREFIX.length);
  }

  return (
    <div className="flex flex-col gap-8">
      <PageHeader
        eyebrow="Simulator"
        title="Break things on purpose"
        description="Inject faults into the simulated fleet and watch the agent react. Every fix is simulated; no real server is touched."
      />

      <section className="flex flex-col gap-4">
        <SectionHeader title="Scenarios" hint="One click each. Some are fixed automatically, some wait for your approval." />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
          {SCENARIOS.map((scenario) => (
            <ScenarioCard
              key={scenario.title}
              title={scenario.title}
              description={scenario.description}
              serverId={scenario.server_id}
              faultType={scenario.fault_type}
              cause={scenario.cause}
              running={busy === scenario.title}
              disabled={disabled}
              onRun={() => {
                void inject(scenario.title, {
                  server_id: scenario.server_id,
                  fault_type: scenario.fault_type,
                  cause: scenario.cause,
                  severity: 0.9,
                });
              }}
            />
          ))}
        </div>
      </section>

      <CustomFaultForm
        busy={disabled}
        onSubmit={(payload) => {
          void inject("custom", payload);
        }}
      />

      <section className="flex flex-col gap-4">
        <SectionHeader title="Active faults" hint="Faults currently injected. Clear one to heal the server by hand." />
        <ActiveFaultsTable
          faults={faults.data ?? []}
          busyServer={clearingServer}
          disabled={disabled}
          onClear={(serverId) => {
            void clear(serverId);
          }}
        />
      </section>
    </div>
  );
}
