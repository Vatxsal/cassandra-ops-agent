type ScenarioCardProps = {
  title: string;
  description: string;
  serverId: string;
  faultType: string;
  running: boolean;
  disabled: boolean;
  onRun: () => void;
};

export function ScenarioCard({
  title,
  description,
  serverId,
  faultType,
  running,
  disabled,
  onRun,
}: ScenarioCardProps) {
  return (
    <div className="flex flex-col justify-between gap-3 rounded-xl border border-slate-800 bg-slate-900/60 p-4">
      <div>
        <div className="text-sm font-semibold text-slate-100">{title}</div>
        <p className="mt-1 text-xs text-slate-400">{description}</p>
        <div className="mt-2 font-mono text-[11px] text-slate-500">
          {serverId} · {faultType}
        </div>
      </div>
      <button
        type="button"
        onClick={onRun}
        disabled={disabled}
        className="rounded-lg bg-cyan-500 px-3 py-1.5 text-xs font-semibold text-cyan-950 transition hover:bg-cyan-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-300 focus-visible:ring-offset-2 focus-visible:ring-offset-slate-900 disabled:cursor-not-allowed disabled:opacity-50"
      >
        {running ? "Running..." : "Run"}
      </button>
    </div>
  );
}
