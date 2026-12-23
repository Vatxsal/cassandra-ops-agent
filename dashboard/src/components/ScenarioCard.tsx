import { FAULT_ICONS } from "./faultMeta";

type ScenarioCardProps = {
  title: string;
  description: string;
  serverId: string;
  faultType: string;
  cause?: string;
  running: boolean;
  disabled: boolean;
  onRun: () => void;
};

export function ScenarioCard({
  title,
  description,
  serverId,
  faultType,
  cause,
  running,
  disabled,
  onRun,
}: ScenarioCardProps) {
  const Icon = FAULT_ICONS[cause === "traffic_surge" ? "traffic_surge" : faultType] ?? FAULT_ICONS.high_cpu;

  return (
    <div className="surface surface-interactive group flex flex-col justify-between gap-4 p-5">
      <div>
        <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-400/20 to-violet-400/20 text-cyan-200 ring-1 ring-inset ring-white/10">
          <Icon className="h-5 w-5" />
        </span>
        <div className="mt-4 text-sm font-semibold text-zinc-100">{title}</div>
        <p className="mt-1 text-xs leading-relaxed text-zinc-400">{description}</p>
        <div className="mt-3 inline-flex rounded-md bg-white/[0.05] px-2 py-0.5 font-mono text-[11px] text-zinc-400">
          {serverId} · {faultType}
        </div>
      </div>
      <button type="button" onClick={onRun} disabled={disabled} className="btn btn-primary w-full">
        {running ? "Running..." : "Run scenario"}
      </button>
    </div>
  );
}
