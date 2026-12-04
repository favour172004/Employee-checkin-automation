import type { ButtonHTMLAttributes, ReactNode } from "react";
import { ArrowDownRight, ArrowUpRight, Minus } from "lucide-react";

export function cx(...parts: (string | false | null | undefined)[]) {
  return parts.filter(Boolean).join(" ");
}

export function Card({
  title,
  description,
  action,
  children,
  className,
  bodyClassName,
}: {
  title?: ReactNode;
  description?: ReactNode;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
  bodyClassName?: string;
}) {
  return (
    <section className={cx("rise rounded-2xl border border-line bg-surface", className)}>
      {(title || action) && (
        <header className="flex items-start justify-between gap-4 px-6 pt-5">
          <div className="min-w-0">
            {title && <h2 className="text-[14.5px] font-semibold tracking-[-0.01em] text-ink">{title}</h2>}
            {description && <p className="mt-0.5 text-[13.5px] text-muted">{description}</p>}
          </div>
          {action && <div className="shrink-0">{action}</div>}
        </header>
      )}
      <div className={bodyClassName ?? "px-6 pb-6 pt-5"}>{children}</div>
    </section>
  );
}

type Tone = "neutral" | "good" | "warning" | "critical" | "info";

const toneClass: Record<Tone, string> = {
  neutral: "bg-surface-2 text-ink-2 ring-line",
  good: "bg-good/10 text-good-ink ring-good/20",
  warning: "bg-warning/15 text-warning-ink ring-warning/30",
  critical: "bg-critical/10 text-critical-ink ring-critical/20",
  info: "bg-series-1/10 text-info-ink ring-series-1/20",
};

export function Badge({ tone = "neutral", icon, children }: { tone?: Tone; icon?: ReactNode; children: ReactNode }) {
  return (
    <span
      className={cx(
        "inline-flex h-[26px] items-center gap-1 whitespace-nowrap rounded-full px-2.5 text-[13px] font-medium ring-1 ring-inset",
        toneClass[tone],
      )}
    >
      {icon}
      {children}
    </span>
  );
}

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost";
  size?: "sm" | "md";
};

export function Button({ variant = "secondary", size = "md", className, ...rest }: ButtonProps) {
  return (
    <button
      {...rest}
      className={cx(
        "press inline-flex items-center justify-center gap-1.5 whitespace-nowrap rounded-full font-medium disabled:pointer-events-none disabled:opacity-40",
        size === "sm" ? "h-8 px-3.5 text-[13.5px]" : "h-10 px-4.5 text-[14.5px]",
        variant === "primary" && "bg-primary text-primary-ink hover:opacity-90",
        variant === "secondary" && "border border-line-strong bg-surface text-ink hover:bg-surface-2",
        variant === "ghost" && "text-ink-2 hover:bg-surface-2 hover:text-ink",
        className,
      )}
    />
  );
}

export function initials(name: string) {
  const [a = "", b = ""] = name.split(" ");
  return (a[0] ?? "") + (b[0] ?? "");
}

export function Avatar({ name, size = 34 }: { name: string; size?: number }) {
  return (
    <span
      aria-hidden
      style={{ width: size, height: size, fontSize: size * 0.38 }}
      className="inline-grid shrink-0 place-items-center rounded-full bg-surface-3 font-semibold text-ink-2"
    >
      {initials(name)}
    </span>
  );
}

export function Segmented<T extends string>({
  options,
  value,
  onChange,
  label,
}: {
  options: { value: T; label: string }[];
  value: T;
  onChange: (value: T) => void;
  label: string;
}) {
  return (
    <div role="tablist" aria-label={label} className="inline-flex rounded-full bg-surface-2 p-0.5 ring-1 ring-inset ring-line">
      {options.map((o) => {
        const active = o.value === value;
        return (
          <button
            key={o.value}
            role="tab"
            aria-selected={active}
            onClick={() => onChange(o.value)}
            className={cx(
              "press h-8 whitespace-nowrap rounded-full px-3.5 text-[14px] font-medium",
              active ? "bg-surface text-ink shadow-[0_1px_2px_rgb(0_0_0/0.08)] ring-1 ring-line" : "text-muted hover:text-ink",
            )}
          >
            {o.label}
          </button>
        );
      })}
    </div>
  );
}

/** label · value · optional signed delta vs a named period. */
export function StatTile({
  label,
  value,
  unit,
  delta,
  deltaLabel,
  upIsGood = true,
  footnote,
  children,
}: {
  label: string;
  value: ReactNode;
  unit?: string;
  delta?: number;
  deltaLabel?: string;
  upIsGood?: boolean;
  footnote?: ReactNode;
  children?: ReactNode;
}) {
  const direction = delta === undefined || delta === 0 ? 0 : delta > 0 ? 1 : -1;
  const good = direction === 0 ? null : (direction > 0) === upIsGood;
  const Icon = direction > 0 ? ArrowUpRight : direction < 0 ? ArrowDownRight : Minus;
  return (
    <div className="rise flex min-w-0 flex-col rounded-2xl border border-line bg-surface p-5">
      <p className="text-[13.5px] font-medium text-muted">{label}</p>
      <p className="mt-2 flex items-baseline gap-1 text-[30px] font-semibold leading-none tracking-[-0.03em] text-ink">
        {value}
        {unit && <span className="text-[15.5px] font-medium tracking-normal text-muted">{unit}</span>}
      </p>
      {delta !== undefined && (
        <p className="mt-2.5 flex items-center gap-1 text-[13.5px] text-muted">
          <span
            className={cx(
              "inline-flex items-center font-medium",
              good === true && "text-good-ink",
              good === false && "text-critical-ink",
              good === null && "text-ink-2",
            )}
          >
            <Icon size={13} strokeWidth={2.25} aria-hidden />
            {delta > 0 ? "+" : ""}
            {delta}
          </span>
          {deltaLabel}
        </p>
      )}
      {footnote && <p className="mt-2.5 text-[13.5px] text-muted">{footnote}</p>}
      {children}
    </div>
  );
}

/** Horizontal meter; track is a lighter step of the fill. */
export function Meter({ value, max = 100, tone = "series" }: { value: number; max?: number; tone?: "series" | "warning" | "critical" }) {
  const pct = Math.max(0, Math.min(100, (value / max) * 100));
  const fill = tone === "series" ? "bg-series-1" : tone === "warning" ? "bg-warning" : "bg-critical";
  const track = tone === "series" ? "bg-series-1/12" : tone === "warning" ? "bg-warning/20" : "bg-critical/12";
  return (
    <div className={cx("h-1.5 w-full overflow-hidden rounded-full", track)}>
      <div className={cx("h-full rounded-full", fill)} style={{ width: `${pct}%` }} />
    </div>
  );
}

export function EmptyState({ icon, title, body, action }: { icon: ReactNode; title: string; body: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center px-6 py-12 text-center">
      <div className="grid size-10 place-items-center rounded-full bg-surface-2 text-muted ring-1 ring-line">{icon}</div>
      <p className="mt-3 text-[14.5px] font-semibold text-ink">{title}</p>
      <p className="mt-1 max-w-[320px] text-[14px] text-muted">{body}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function PageHeader({ title, description, actions }: { title: string; description?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        <h1 className="text-[28px] font-semibold tracking-[-0.025em] text-ink">{title}</h1>
        {description && <p className="mt-1 text-[14.5px] text-muted">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}
