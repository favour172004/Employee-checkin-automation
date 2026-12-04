import { useId, useLayoutEffect, useRef, useState, type ReactNode } from "react";

// SVG charts. Polished but honest: one axis, hairline grid, hover layer on
// every mark, legend whenever two series share a plot.

function useWidth<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  const [width, setWidth] = useState(0);
  useLayoutEffect(() => {
    if (!ref.current) return;
    const ro = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, []);
  return [ref, width] as const;
}

/** Monotone cubic path through points, so curves never overshoot the data. */
function smoothPath(pts: [number, number][]) {
  if (pts.length < 2) return "";
  const n = pts.length;
  const dx = pts.slice(1).map((p, i) => p[0] - pts[i][0]);
  const slope = pts.slice(1).map((p, i) => (p[1] - pts[i][1]) / dx[i]);
  const m = pts.map((_, i) => {
    if (i === 0) return slope[0];
    if (i === n - 1) return slope[n - 2];
    const a = slope[i - 1], b = slope[i];
    return a * b <= 0 ? 0 : (3 * (dx[i - 1] + dx[i])) / ((2 * dx[i] + dx[i - 1]) / a + (dx[i] + 2 * dx[i - 1]) / b);
  });
  let d = `M${pts[0][0]},${pts[0][1]}`;
  for (let i = 0; i < n - 1; i++) {
    const h = dx[i] / 3;
    d += ` C${pts[i][0] + h},${pts[i][1] + m[i] * h} ${pts[i + 1][0] - h},${pts[i + 1][1] - m[i + 1] * h} ${pts[i + 1][0]},${pts[i + 1][1]}`;
  }
  return d;
}

const gradId = (id: string) => `g${id.replace(/[^a-zA-Z0-9]/g, "")}`;

function Tooltip({ x, y, children, align = "center" }: { x: number; y: number; children: ReactNode; align?: "center" | "left" | "right" }) {
  const shift = align === "center" ? "-50%" : align === "left" ? "0%" : "-100%";
  return (
    <div
      role="status"
      className="pointer-events-none absolute z-10 min-w-[150px] rounded-xl border border-line bg-surface px-3.5 py-2.5 text-[13.5px] shadow-pop"
      style={{ left: x, top: y, transform: `translate(${shift}, calc(-100% - 12px))` }}
    >
      {children}
    </div>
  );
}

function TipRow({ color, label, value }: { color?: string; label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-5">
      <span className="flex items-center gap-2 text-ink-2">
        {color && <span className="size-2.5 rounded-full" style={{ background: color }} />}
        {label}
      </span>
      <span className="tnum font-semibold text-ink">{value}</span>
    </div>
  );
}

/** Single series: smooth line, gradient wash, crosshair, labelled end-point. */
export function LineChart({
  data,
  height = 260,
  format = (v: number) => `${v}%`,
  domain = [50, 100],
  seriesLabel,
}: {
  data: { date: string; value: number }[];
  height?: number;
  format?: (v: number) => string;
  domain?: [number, number];
  seriesLabel: string;
}) {
  const gid = gradId(useId());
  const [ref, width] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const pad = { top: 20, right: 64, bottom: 30, left: 48 };
  const w = Math.max(0, width - pad.left - pad.right);
  const h = height - pad.top - pad.bottom;
  const [lo, hi] = domain;
  const last = data.length - 1;
  const x = (i: number) => pad.left + (last === 0 ? w / 2 : (i / last) * w);
  const y = (v: number) => pad.top + h - ((v - lo) / (hi - lo)) * h;
  const ticks = [lo, lo + (hi - lo) / 2, hi];
  const line = smoothPath(data.map((d, i) => [x(i), y(d.value)]));
  const area = `${line} L${x(last)},${pad.top + h} L${x(0)},${pad.top + h} Z`;
  const active = hover ?? last;
  const endLabel = format(data[last].value);

  function onMove(e: React.PointerEvent<SVGRectElement>) {
    const box = e.currentTarget.getBoundingClientRect();
    setHover(Math.max(0, Math.min(last, Math.round(((e.clientX - box.left) / box.width) * last))));
  }

  return (
    <div ref={ref} className="relative w-full" style={{ height }}>
      {width > 0 && (
        <svg width={width} height={height} role="img" aria-label={`${seriesLabel}, ${data[0].date} to ${data[last].date}`}>
          <defs>
            <linearGradient id={gid} x1="0" x2="0" y1="0" y2="1">
              <stop offset="0%" stopColor="var(--series-1)" stopOpacity={0.32} />
              <stop offset="100%" stopColor="var(--series-1)" stopOpacity={0} />
            </linearGradient>
          </defs>
          {ticks.map((t) => (
            <g key={t}>
              <line x1={pad.left} x2={width - 4} y1={y(t)} y2={y(t)} stroke="var(--grid)" />
              <text x={pad.left - 12} y={y(t)} dy="0.32em" textAnchor="end" className="tnum fill-muted text-[12.5px]">{format(t)}</text>
            </g>
          ))}
          {[0, Math.floor(last / 2), last].map((i) => (
            <text key={i} x={x(i)} y={height - 8} textAnchor={i === 0 ? "start" : i === last ? "end" : "middle"} className="fill-muted text-[12.5px]">
              {data[i].date}
            </text>
          ))}
          <path d={area} fill={`url(#${gid})`} />
          <path d={line} fill="none" stroke="var(--series-1)" strokeWidth={2.5} strokeLinejoin="round" strokeLinecap="round" />
          {hover !== null && <line x1={x(hover)} x2={x(hover)} y1={pad.top} y2={pad.top + h} stroke="var(--line-strong)" />}
          <circle cx={x(active)} cy={y(data[active].value)} r={11} fill="var(--series-1)" opacity={0.15} />
          <circle cx={x(active)} cy={y(data[active].value)} r={5.5} fill="var(--series-1)" stroke="var(--surface)" strokeWidth={2.5} />
          {hover === null && (
            <g transform={`translate(${x(last) + 14}, ${y(data[last].value)})`}>
              <rect x={0} y={-12} width={endLabel.length * 8 + 14} height={24} rx={12} fill="var(--series-1)" />
              <text x={(endLabel.length * 8 + 14) / 2} y={0} dy="0.34em" textAnchor="middle" className="tnum fill-white text-[12.5px] font-semibold">{endLabel}</text>
            </g>
          )}
          <rect x={pad.left} y={pad.top} width={w} height={h} fill="transparent" onPointerMove={onMove} onPointerLeave={() => setHover(null)} />
        </svg>
      )}
      {hover !== null && width > 0 && (
        <Tooltip x={x(hover)} y={y(data[hover].value)} align={hover < 2 ? "left" : hover > last - 2 ? "right" : "center"}>
          <p className="mb-1 font-semibold text-ink">{data[hover].date}</p>
          <TipRow color="var(--series-1)" label={seriesLabel} value={format(data[hover].value)} />
        </Tooltip>
      )}
    </div>
  );
}

/** Ranked horizontal bars on a rounded track, with a target marker. */
export function BarList({
  data,
  target,
  format = (v: number) => `${v}%`,
  max = 100,
}: {
  data: { label: string; value: number }[];
  target?: number;
  format?: (v: number) => string;
  max?: number;
}) {
  const [hover, setHover] = useState<number | null>(null);
  return (
    <div>
      <ul className="space-y-3.5">
        {data.map((d, i) => {
          const below = target !== undefined && d.value < target;
          return (
            <li key={d.label} onPointerEnter={() => setHover(i)} onPointerLeave={() => setHover(null)}>
              <div className="mb-1.5 flex items-baseline justify-between gap-3">
                <span className={`truncate text-[14px] ${hover === i ? "text-ink" : "text-ink-2"}`}>{d.label}</span>
                <span className="tnum text-[14px] font-semibold text-ink">{format(d.value)}</span>
              </div>
              <div className="relative h-2.5 rounded-full bg-surface-2 ring-1 ring-inset ring-line">
                <div
                  className="absolute inset-y-0 left-0 rounded-full bg-gradient-to-r from-series-1/55 to-series-1 transition-opacity duration-150"
                  style={{ width: `${(d.value / max) * 100}%`, opacity: hover === null || hover === i ? (below ? 0.55 : 1) : 0.3 }}
                />
                {target !== undefined && (
                  <span className="absolute -inset-y-1 w-0.5 rounded-full bg-ink/50" style={{ left: `${(target / max) * 100}%` }} />
                )}
              </div>
            </li>
          );
        })}
      </ul>
      {target !== undefined && (
        <p className="mt-4 flex items-center gap-2 text-[13px] text-muted">
          <span className="inline-block h-3.5 w-0.5 rounded-full bg-ink/50" /> Target {format(target)} · lighter bars are below target
        </p>
      )}
    </div>
  );
}

/** Planned (soft column) vs actual (solid column inside it), one per period. */
export function PlanVsActual({
  data,
  height = 260,
  format = (v: number) => v.toLocaleString(),
}: {
  data: { label: string; planned: number; actual: number }[];
  height?: number;
  format?: (v: number) => string;
}) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const pad = { top: 16, right: 4, bottom: 30, left: 48 };
  const w = Math.max(0, width - pad.left - pad.right);
  const h = height - pad.top - pad.bottom;
  const peak = Math.max(...data.flatMap((d) => [d.planned, d.actual]));
  const step = peak > 2000 ? 1000 : peak > 200 ? 100 : 10;
  const hi = Math.ceil((peak * 1.05) / step) * step;
  const ticks = [0, hi / 2, hi];
  const band = w / data.length;
  const outer = Math.min(56, band * 0.62);
  const inner = outer * 0.56;
  const y = (v: number) => pad.top + h - (v / hi) * h;
  const base = pad.top + h;
  const col = (left: number, bw: number, v: number) => {
    const top = y(v), r = Math.min(8, bw / 2, base - top);
    return `M${left},${base} V${top + r} Q${left},${top} ${left + r},${top} H${left + bw - r} Q${left + bw},${top} ${left + bw},${top + r} V${base} Z`;
  };

  return (
    <div>
      <div className="mb-4 flex items-center gap-5 text-[13.5px] text-ink-2">
        <span className="flex items-center gap-2"><span className="size-3 rounded-[4px] bg-series-1/20 ring-1 ring-inset ring-series-1/30" />Planned</span>
        <span className="flex items-center gap-2"><span className="size-3 rounded-[4px] bg-series-1" />Actual</span>
      </div>
      <div ref={ref} className="relative w-full" style={{ height }}>
        {width > 0 && (
          <svg width={width} height={height} role="img" aria-label="Planned versus actual hours by week">
            {ticks.map((t) => (
              <g key={t}>
                <line x1={pad.left} x2={width - pad.right} y1={y(t)} y2={y(t)} stroke={t === 0 ? "var(--line-strong)" : "var(--grid)"} />
                <text x={pad.left - 12} y={y(t)} dy="0.32em" textAnchor="end" className="tnum fill-muted text-[12.5px]">{t >= 1000 ? `${t / 1000}k` : t}</text>
              </g>
            ))}
            {data.map((d, i) => {
              const cx = pad.left + band * i + band / 2;
              const current = i === data.length - 1;
              return (
                <g
                  key={d.label}
                  onPointerEnter={() => setHover(i)}
                  onPointerLeave={() => setHover(null)}
                  style={{ opacity: hover !== null && hover !== i ? 0.4 : 1, transition: "opacity 150ms ease" }}
                >
                  <rect x={pad.left + band * i} y={pad.top} width={band} height={h} fill="transparent" />
                  <path d={col(cx - outer / 2, outer, d.planned)} fill="var(--series-1)" opacity={0.16} />
                  <path d={col(cx - inner / 2, inner, d.actual)} fill="var(--series-1)" />
                  <text x={cx} y={height - 8} textAnchor="middle" className={`text-[12.5px] ${current ? "fill-ink font-semibold" : "fill-muted"}`}>
                    {current ? "This week" : d.label}
                  </text>
                </g>
              );
            })}
          </svg>
        )}
        {hover !== null && width > 0 && (
          <Tooltip
            x={pad.left + band * hover + band / 2}
            y={y(Math.max(data[hover].planned, data[hover].actual))}
            align={hover === 0 ? "left" : hover === data.length - 1 ? "right" : "center"}
          >
            <p className="mb-1 font-semibold text-ink">Week of {data[hover].label}</p>
            <TipRow color="color-mix(in oklab, var(--series-1) 30%, transparent)" label="Planned" value={format(data[hover].planned)} />
            <TipRow color="var(--series-1)" label="Actual" value={format(data[hover].actual)} />
            <p className="mt-1 text-[12.5px] text-muted">{Math.round((data[hover].actual / data[hover].planned) * 100)}% of plan</p>
          </Tooltip>
        )}
      </div>
    </div>
  );
}

/** Tiny trend line for stat tiles; last point emphasised. */
export function Sparkline({ values, height = 36 }: { values: number[]; height?: number }) {
  const gid = gradId(useId());
  const [ref, width] = useWidth<HTMLDivElement>();
  const lo = Math.min(...values), hi = Math.max(...values);
  const x = (i: number) => 4 + (i / (values.length - 1)) * (width - 8);
  const y = (v: number) => 5 + (1 - (v - lo) / (hi - lo || 1)) * (height - 10);
  const line = smoothPath(values.map((v, i) => [x(i), y(v)]));
  return (
    <div ref={ref} className="mt-4 w-full" style={{ height }} aria-hidden>
      {width > 0 && (
        <svg width={width} height={height}>
          <defs>
            <linearGradient id={gid} x1="0" x2="0" y1="0" y2="1">
              <stop offset="0%" stopColor="var(--series-1)" stopOpacity={0.25} />
              <stop offset="100%" stopColor="var(--series-1)" stopOpacity={0} />
            </linearGradient>
          </defs>
          <path d={`${line} L${x(values.length - 1)},${height} L${x(0)},${height} Z`} fill={`url(#${gid})`} />
          <path d={line} fill="none" stroke="var(--series-1)" strokeWidth={2} strokeLinecap="round" />
          <circle cx={x(values.length - 1)} cy={y(values[values.length - 1])} r={3.5} fill="var(--series-1)" stroke="var(--surface)" strokeWidth={2} />
        </svg>
      )}
    </div>
  );
}
