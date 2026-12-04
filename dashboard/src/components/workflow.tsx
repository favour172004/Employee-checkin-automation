import { useState } from "react";
import { Check, ChevronRight, CircleCheck, Lock } from "lucide-react";
import { STAGES, approvals, type Mood, type Stage } from "../data/mock";
import { Badge, Button, cx } from "./ui";

/** Section 7 of the flow: PM → Functional → Head of PMO → COO → committed. */
export function ApprovalTrack({ compact = false, active, onSelect }: { compact?: boolean; active?: Stage | "all"; onSelect?: (s: Stage) => void }) {
  const counts = STAGES.map((s) => {
    const items = approvals.filter((a) => a.stage === s.key);
    return { ...s, count: items.length, oldest: Math.max(0, ...items.map((a) => a.waitingDays)) };
  });
  const total = counts.reduce((n, s) => n + s.count, 0);

  return (
    <ol className="grid grid-cols-2 gap-2 md:grid-cols-5">
      {counts.map((s, i) => {
        const selected = active === s.key;
        const late = s.oldest >= 5;
        const Tag = onSelect ? "button" : "div";
        return (
          <li key={s.key} className="relative min-w-0">
            <Tag
              {...(onSelect ? { onClick: () => onSelect(s.key), "aria-pressed": selected } : {})}
              className={cx(
                "flex h-full w-full flex-col rounded-xl border p-3 text-left",
                onSelect && "press hover:border-line-strong",
                selected ? "border-ink/60 bg-surface ring-1 ring-ink/10" : "border-line bg-surface-2/60",
              )}
            >
              <span className="flex items-center gap-1.5 text-[12.5px] font-medium text-muted">
                <span className="tnum grid size-4 shrink-0 place-items-center rounded-full bg-surface-3 text-[11.5px] text-ink-2">{i + 1}</span>
                <span className="truncate">{s.label}</span>
              </span>
              <span className="tnum mt-2 text-[26px] font-semibold leading-none tracking-[-0.03em]">{s.count}</span>
              {!compact && <span className="mt-1 truncate text-[13px] text-muted">{s.owner}</span>}
              <span className={cx("mt-2 text-[13px]", late ? "font-medium text-critical-ink" : "text-muted")}>
                {s.count ? `Oldest ${s.oldest}d` : "Clear"}
              </span>
            </Tag>
            <ChevronRight size={14} aria-hidden className="absolute -right-[11px] top-1/2 z-10 hidden -translate-y-1/2 rounded-full bg-surface text-muted md:block" />
          </li>
        );
      })}
      <li className="min-w-0">
        <div className="flex h-full flex-col rounded-xl border border-good/25 bg-good/[0.06] p-3">
          <span className="flex items-center gap-1.5 text-[12.5px] font-medium text-good-ink">
            <CircleCheck size={14} aria-hidden /> Committed
          </span>
          <span className="tnum mt-2 text-[26px] font-semibold leading-none tracking-[-0.03em]">88</span>
          {!compact && <span className="mt-1 truncate text-[13px] text-muted">Locked, audit trail kept</span>}
          <span className="mt-2 text-[13px] text-muted">{total} still in review</span>
        </div>
      </li>
    </ol>
  );
}

const MOODS: { value: Mood; label: string; face: string }[] = [
  { value: "Great", label: "Great", face: "😄" },
  { value: "Good", label: "Good", face: "🙂" },
  { value: "Okay", label: "Okay", face: "😐" },
  { value: "Stretched", label: "Stretched", face: "😮‍💨" },
];

/** Section 2 of the flow: the five check-in questions. */
export function CheckInForm() {
  const [mood, setMood] = useState<Mood | null>(null);
  const [plan, setPlan] = useState("");
  const [aware, setAware] = useState("");
  const [blocker, setBlocker] = useState("");
  const [outside, setOutside] = useState("");
  const [submitted, setSubmitted] = useState(false);
  const [touched, setTouched] = useState(false);

  const missing = !mood || plan.trim().length < 3;

  if (submitted) {
    return (
      <div className="rise flex flex-col items-start gap-3 py-2">
        <span className="grid size-9 place-items-center rounded-full bg-good/12 text-good-ink">
          <Check size={18} strokeWidth={2.5} />
        </span>
        <div>
          <p className="text-[15.5px] font-semibold">Check-in sent</p>
          <p className="mt-0.5 text-[14px] text-muted">
            Your plan is pre-filled into this week’s timesheet. You can edit it until Saturday 11:59 PM.
          </p>
        </div>
        <Button size="sm" onClick={() => setSubmitted(false)}>Edit today’s check-in</Button>
      </div>
    );
  }

  const field = "w-full rounded-xl border border-line-strong bg-surface px-3 py-2 text-[14.5px] text-ink placeholder:text-muted/80 outline-none transition-[border-color,box-shadow] duration-150 focus:border-series-1 focus:ring-3 focus:ring-series-1/15";

  return (
    <form
      className="space-y-4"
      onSubmit={(e) => {
        e.preventDefault();
        setTouched(true);
        if (!missing) setSubmitted(true);
      }}
    >
      <fieldset>
        <legend className="text-[14px] font-medium text-ink">How are you today?</legend>
        <div className="mt-2 flex flex-wrap gap-1.5">
          {MOODS.map((m) => (
            <button
              type="button"
              key={m.value}
              aria-pressed={mood === m.value}
              onClick={() => setMood(m.value)}
              className={cx(
                "press flex h-8 items-center gap-1.5 rounded-full border px-3 text-[14px] font-medium",
                mood === m.value ? "border-ink bg-primary text-primary-ink" : "border-line-strong bg-surface text-ink-2 hover:text-ink",
              )}
            >
              <span aria-hidden>{m.face}</span>
              {m.label}
            </button>
          ))}
        </div>
        {touched && !mood && <p className="mt-1.5 text-[13.5px] text-critical-ink">Pick how you’re feeling.</p>}
      </fieldset>

      <label className="block">
        <span className="text-[14px] font-medium text-ink">What do you plan to achieve today?</span>
        <textarea rows={2} value={plan} onChange={(e) => setPlan(e.target.value)} placeholder="e.g. Finish claims API pagination and open a PR" className={cx(field, "mt-2 resize-none")} />
        {touched && plan.trim().length < 3 && <span className="mt-1.5 block text-[13.5px] text-critical-ink">Add at least one plan for today.</span>}
      </label>

      <div className="grid gap-4 sm:grid-cols-2">
        <label className="block">
          <span className="text-[14px] font-medium text-ink">Who is aware of these plans?</span>
          <input value={aware} onChange={(e) => setAware(e.target.value)} placeholder="Manager, teammates" className={cx(field, "mt-2 h-9")} />
        </label>
        <label className="block">
          <span className="text-[14px] font-medium text-ink">Any blockers?</span>
          <input value={blocker} onChange={(e) => setBlocker(e.target.value)} placeholder="Leave blank if none" className={cx(field, "mt-2 h-9")} />
        </label>
      </div>

      <label className="block">
        <span className="text-[14px] font-medium text-ink">
          What’s new or interesting outside of work? <span className="font-normal text-muted">Optional</span>
        </span>
        <input value={outside} onChange={(e) => setOutside(e.target.value)} placeholder="Share something, or skip" className={cx(field, "mt-2 h-9")} />
      </label>

      <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
        <span className="flex items-center gap-1.5 text-[13.5px] text-muted">
          <Lock size={12} aria-hidden /> Visible to you and your manager
        </span>
        <Button type="submit" variant="primary">Submit check-in</Button>
      </div>
    </form>
  );
}

export function MoodBadge({ mood }: { mood: Mood }) {
  const m = MOODS.find((x) => x.value === mood)!;
  return (
    <Badge tone={mood === "Stretched" ? "warning" : "neutral"}>
      <span aria-hidden>{m.face}</span>
      {m.label}
    </Badge>
  );
}
