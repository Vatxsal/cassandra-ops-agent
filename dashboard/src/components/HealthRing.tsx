type HealthRingProps = {
  healthy: number;
  degraded: number;
  down: number;
};

const RADIUS = 54;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;
const GAP = 5;

export function HealthRing({ healthy, degraded, down }: HealthRingProps) {
  const total = healthy + degraded + down;
  const segments = [
    { count: healthy, color: "#34d399" },
    { count: degraded, color: "#fbbf24" },
    { count: down, color: "#f87171" },
  ].filter((segment) => segment.count > 0);

  let offset = 0;
  return (
    <div className="relative h-44 w-44 shrink-0">
      <svg
        viewBox="0 0 140 140"
        className="h-full w-full -rotate-90"
        role="img"
        aria-label={`${healthy} of ${total} servers healthy`}
      >
        <circle cx="70" cy="70" r={RADIUS} fill="none" stroke="rgba(255,255,255,0.06)" strokeWidth="11" />
        {segments.map((segment) => {
          const length = (segment.count / total) * CIRCUMFERENCE;
          const gap = segments.length > 1 ? GAP : 0;
          const circle = (
            <circle
              key={segment.color}
              cx="70"
              cy="70"
              r={RADIUS}
              fill="none"
              stroke={segment.color}
              strokeWidth="11"
              strokeLinecap="round"
              strokeDasharray={`${Math.max(length - gap, 0.01)} ${CIRCUMFERENCE}`}
              strokeDashoffset={-offset}
              className="transition-all duration-700"
              style={{ filter: `drop-shadow(0 0 6px ${segment.color}66)` }}
            />
          );
          offset += length;
          return circle;
        })}
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <div className="text-4xl font-semibold tabular-nums tracking-tight text-white">
          {healthy}
          <span className="text-xl text-zinc-500">/{total}</span>
        </div>
        <div className="eyebrow mt-0.5">healthy</div>
      </div>
    </div>
  );
}
