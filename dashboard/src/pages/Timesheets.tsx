import { useState } from "react";
import { CalendarClock, Check, Lock, MessageSquareText, Plus, RotateCcw, Trash2 } from "lucide-react";
import { DAYS, TIMESHEET_DEADLINE, WEEK_LABEL, myTimesheet, type TimesheetRow } from "../data/mock";
import { Badge, Button, Card, PageHeader, cx } from "../components/ui";

const PAST = [
  { week: "Nov 23 – 29", hours: 40, status: "In review", stage: "Functional manager" },
  { week: "Nov 16 – 22", hours: 42, status: "Approved", stage: "Committed" },
  { week: "Nov 9 – 15", hours: 38, status: "Approved", stage: "Committed" },
  { week: "Nov 2 – 8", hours: 41, status: "Approved", stage: "Committed" },
];

const sum = (xs: number[]) => xs.reduce((a, b) => a + b, 0);

export default function Timesheets() {
  const [rows, setRows] = useState<TimesheetRow[]>(myTimesheet);
  const [submitted, setSubmitted] = useState(false);
  const [requested, setRequested] = useState<string | null>(null);

  const dayTotals = DAYS.map((_, d) => sum(rows.map((r) => r.hours[d])));
  const total = sum(dayTotals);
  const overDay = dayTotals.some((h) => h > 12);
  const unnamed = rows.some((r) => !r.activity.trim());

  const setHours = (ri: number, d: number, value: string) => {
    const n = Math.max(0, Math.min(24, Number(value.replace(",", ".")) || 0));
    setRows((rs) => rs.map((r, i) => (i === ri ? { ...r, hours: r.hours.map((h, j) => (j === d ? n : h)) as TimesheetRow["hours"] } : r)));
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Timesheet"
        description={`Week of ${WEEK_LABEL} · pre-filled from your daily check-ins`}
        actions={
          submitted ? (
            <>
              <Badge tone="good" icon={<Check size={12} />}>Submitted</Badge>
              <Button size="sm" variant="ghost" onClick={() => setSubmitted(false)}>
                <RotateCcw size={13} aria-hidden /> Withdraw
              </Button>
            </>
          ) : (
            <Button variant="primary" disabled={overDay || unnamed || total === 0} onClick={() => setSubmitted(true)}>
              Submit for approval
            </Button>
          )
        }
      />

      <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-line bg-surface px-4 py-3">
        <CalendarClock size={16} className="text-ink-2" aria-hidden />
        <p className="min-w-[240px] flex-1 text-[14px] text-ink-2">
          Due <span className="font-semibold text-ink">{TIMESHEET_DEADLINE}</span>. Reminders go out Friday and Saturday; after the
          deadline the week locks and changes need an approved exception.
        </p>
        <span className="tnum text-[14px] font-medium text-ink">1 day 13 h left</span>
      </div>

      <Card bodyClassName="p-0">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[760px] text-[14.5px]">
            <thead>
              <tr className="border-b border-line text-[13px] text-muted">
                <th className="px-6 py-3.5 text-left font-medium">Activity</th>
                {DAYS.map((d, i) => (
                  <th key={d} className={cx("w-[76px] px-1 py-3 text-center font-medium", i === 4 && "text-ink")}>
                    {d}
                    <span className="block text-[12px] font-normal text-muted">{["Nov 30", "Dec 1", "Dec 2", "Dec 3", "Dec 4"][i]}</span>
                  </th>
                ))}
                <th className="w-[72px] px-3 py-3 text-right font-medium">Total</th>
                <th className="w-10" />
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {rows.map((r, ri) => (
                <tr key={ri} className="group">
                  <td className="px-6 py-3">
                    <input
                      aria-label="Activity"
                      value={r.activity}
                      disabled={submitted}
                      placeholder="Name this activity"
                      onChange={(e) => setRows((rs) => rs.map((x, i) => (i === ri ? { ...x, activity: e.target.value } : x)))}
                      className="w-full bg-transparent font-medium text-ink outline-none placeholder:text-critical-ink/70 disabled:text-ink"
                    />
                    <span className="mt-0.5 flex items-center gap-1.5 text-[13px] text-muted">
                      <span className="truncate">{r.project}</span>
                      {r.fromCheckIn && (
                        <span className="inline-flex shrink-0 items-center gap-1 text-info-ink">
                          <MessageSquareText size={11} aria-hidden /> From check-in
                        </span>
                      )}
                    </span>
                  </td>
                  {r.hours.map((h, d) => (
                    <td key={d} className="px-1 py-2.5 text-center">
                      <input
                        aria-label={`${r.activity || "Activity"}, ${DAYS[d]} hours`}
                        inputMode="decimal"
                        disabled={submitted}
                        value={h === 0 ? "" : String(h)}
                        placeholder="–"
                        onChange={(e) => setHours(ri, d, e.target.value)}
                        className="tnum h-8 w-[60px] rounded-lg border border-transparent bg-surface-2 text-center text-[14.5px] text-ink outline-none transition-[border-color,box-shadow] duration-150 placeholder:text-muted/60 hover:border-line-strong focus:border-series-1 focus:bg-surface focus:ring-3 focus:ring-series-1/15 disabled:bg-transparent disabled:hover:border-transparent"
                      />
                    </td>
                  ))}
                  <td className="tnum px-3 py-2.5 text-right font-semibold">{sum(r.hours)}</td>
                  <td className="pr-3">
                    {!submitted && (
                      <button
                        aria-label="Remove activity"
                        onClick={() => setRows((rs) => rs.filter((_, i) => i !== ri))}
                        className="press grid size-7 place-items-center rounded-full text-muted opacity-0 hover:bg-surface-2 hover:text-critical-ink focus:opacity-100 group-hover:opacity-100"
                      >
                        <Trash2 size={14} />
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr className="border-t border-line-strong bg-surface-2/50">
                <td className="px-6 py-3.5">
                  {!submitted && (
                    <Button
                      size="sm"
                      variant="ghost"
                      className="-ml-3"
                      onClick={() => setRows((rs) => [...rs, { activity: "", project: "Internal — Data Platform", fromCheckIn: false, hours: [0, 0, 0, 0, 0] }])}
                    >
                      <Plus size={13} aria-hidden /> Add activity
                    </Button>
                  )}
                </td>
                {dayTotals.map((h, d) => (
                  <td key={d} className={cx("tnum px-1 py-3 text-center font-semibold", h > 12 ? "text-critical-ink" : h < 8 ? "text-muted" : "text-ink")}>
                    {h}
                  </td>
                ))}
                <td className="tnum px-3 py-3 text-right text-[17px] font-semibold">{total}</td>
                <td />
              </tr>
            </tfoot>
          </table>
        </div>
        {(overDay || unnamed) && !submitted && (
          <p className="border-t border-line px-6 py-3 text-[13.5px] text-critical-ink" role="alert">
            {overDay ? "A day has more than 12 hours logged. Check the highlighted total." : "Every activity needs a name before you submit."}
          </p>
        )}
      </Card>

      <Card title="Previous weeks" description="Locked after the Saturday deadline" bodyClassName="px-0 pb-1 pt-3">
        <ul className="divide-y divide-line">
          {PAST.map((p) => (
            <li key={p.week} className="flex flex-wrap items-center gap-3 px-6 py-3.5">
              <Lock size={14} className="text-muted" aria-hidden />
              <span className="w-28 text-[14.5px] font-medium">{p.week}</span>
              <span className="tnum w-14 text-[14.5px] text-ink-2">{p.hours} h</span>
              <span className="flex-1 text-[14px] text-muted">{p.stage}</span>
              {p.status === "Approved" ? (
                <Badge tone="good" icon={<Check size={12} />}>Approved</Badge>
              ) : (
                <Badge tone="info">In review</Badge>
              )}
              {requested === p.week ? (
                <span className="text-[13.5px] text-muted">Exception requested</span>
              ) : (
                <Button size="sm" variant="ghost" onClick={() => setRequested(p.week)}>
                  Request to reopen
                </Button>
              )}
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
