import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, Search, SearchX, X } from "lucide-react";
import { DEPARTMENTS, byId, checkIns, employees, expectedToday, onLeaveToday, respondedToday, type CheckIn } from "../data/mock";
import { MoodBadge } from "../components/workflow";
import { Avatar, Badge, Button, Card, EmptyState, PageHeader, Segmented, StatTile, cx } from "../components/ui";

type Filter = "all" | "blockers" | "stretched";

export default function Checkins() {
  const [query, setQuery] = useState("");
  const [dept, setDept] = useState("All departments");
  const [filter, setFilter] = useState<Filter>("all");
  const [open, setOpen] = useState<CheckIn | null>(null);

  const rows = useMemo(() => {
    const q = query.trim().toLowerCase();
    return checkIns.filter((c) => {
      const e = byId.get(c.staffId)!;
      if (dept !== "All departments" && e.department !== dept) return false;
      if (filter === "blockers" && !c.blocker) return false;
      if (filter === "stretched" && c.mood !== "Stretched") return false;
      return !q || e.staffName.toLowerCase().includes(q) || c.plan.toLowerCase().includes(q);
    });
  }, [query, dept, filter]);

  const responded = new Set(checkIns.map((c) => c.staffId));
  const pending = employees.filter((e) => !e.onLeave && !responded.has(e.staffId));

  return (
    <div className="space-y-6">
      <PageHeader title="Check-ins" description="Friday, December 4 · sent 8:45 AM to everyone not on leave" />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatTile label="Responded" value={respondedToday} footnote={`of ${expectedToday} sent`} />
        <StatTile label="Awaiting reply" value={pending.length} footnote="Reminder goes out at 3:35 PM" />
        <StatTile label="On leave · not sent" value={onLeaveToday} footnote="From the HR leave system" />
        <StatTile label="Reported a blocker" value={checkIns.filter((c) => c.blocker).length} footnote="Grouped into themes on Overview" />
      </div>

      <div className="grid gap-6 xl:grid-cols-[1fr_300px]">
        <Card bodyClassName="p-0">
          <div className="flex flex-wrap items-center gap-2 border-b border-line px-4 py-3">
            <label className="relative min-w-[200px] flex-1">
              <span className="sr-only">Search check-ins</span>
              <Search size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" aria-hidden />
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search people or plans"
                className="h-8 w-full rounded-full border border-line-strong bg-surface pl-8 pr-3 text-[14.5px] outline-none placeholder:text-muted/80 focus:border-series-1 focus:ring-3 focus:ring-series-1/15"
              />
            </label>
            <label className="sr-only" htmlFor="dept">Department</label>
            <select
              id="dept"
              value={dept}
              onChange={(e) => setDept(e.target.value)}
              className="h-8 rounded-full border border-line-strong bg-surface px-3 text-[14px] font-medium text-ink-2 outline-none focus:border-series-1"
            >
              <option>All departments</option>
              {DEPARTMENTS.map((d) => <option key={d.name}>{d.name}</option>)}
            </select>
            <Segmented
              label="Filter"
              value={filter}
              onChange={setFilter}
              options={[
                { value: "all", label: "All" },
                { value: "blockers", label: "Blockers" },
                { value: "stretched", label: "Stretched" },
              ]}
            />
          </div>

          {rows.length === 0 ? (
            <EmptyState
              icon={<SearchX size={18} />}
              title="No check-ins match"
              body="Try a different name, department or filter."
              action={<Button size="sm" onClick={() => { setQuery(""); setDept("All departments"); setFilter("all"); }}>Clear filters</Button>}
            />
          ) : (
            <ul className="divide-y divide-line">
              {rows.map((c) => {
                const e = byId.get(c.staffId)!;
                return (
                  <li key={c.staffId}>
                    <button
                      onClick={() => setOpen(c)}
                      className="grid w-full grid-cols-[auto_1fr_auto] items-start gap-x-3 gap-y-1 px-4 py-3 text-left transition-colors duration-150 hover:bg-surface-2/60 sm:grid-cols-[auto_200px_1fr_auto] sm:items-center"
                    >
                      <Avatar name={e.staffName} />
                      <span className="min-w-0">
                        <span className="block truncate text-[14.5px] font-medium">{e.staffName}</span>
                        <span className="block truncate text-[13.5px] text-muted">{e.department} · <span className="tnum">{c.submittedAt}</span></span>
                      </span>
                      <span className="col-span-2 col-start-2 row-start-2 min-w-0 sm:col-span-1 sm:col-start-auto sm:row-start-auto">
                        <span className="line-clamp-1 text-[14px] text-ink-2">{c.plan}</span>
                        {c.blocker && (
                          <span className="mt-0.5 flex items-center gap-1 text-[13.5px] text-critical-ink">
                            <AlertTriangle size={11} aria-hidden className="shrink-0" /> <span className="truncate">{c.blocker}</span>
                          </span>
                        )}
                      </span>
                      <span className="col-start-3 row-start-1 sm:col-start-auto sm:row-start-auto"><MoodBadge mood={c.mood} /></span>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
          <p className="border-t border-line px-4 py-2.5 text-[13.5px] text-muted">
            Showing <span className="tnum">{rows.length}</span> of <span className="tnum">{checkIns.length}</span> responses
          </p>
        </Card>

        <Card title="Awaiting reply" description={`${pending.length} people`} bodyClassName="px-0 pb-2 pt-3" className="self-start">
          <ul className="max-h-[520px] overflow-y-auto">
            {pending.map((e) => (
              <li key={e.staffId} className="flex items-center gap-2.5 px-6 py-2.5">
                <Avatar name={e.staffName} size={24} />
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-[14px] font-medium">{e.staffName}</span>
                  <span className="block truncate text-[13px] text-muted">{e.department}</span>
                </span>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <CheckInSheet checkIn={open} onClose={() => setOpen(null)} />
    </div>
  );
}

function CheckInSheet({ checkIn, onClose }: { checkIn: CheckIn | null; onClose: () => void }) {
  // Keep the last record rendered while the sheet slides out.
  const [last, setLast] = useState<CheckIn | null>(null);
  if (checkIn && checkIn !== last) setLast(checkIn);
  const c = checkIn ?? last;
  const e = c ? byId.get(c.staffId)! : null;
  const open = Boolean(checkIn);

  useEffect(() => {
    if (!open) return;
    const onKey = (ev: KeyboardEvent) => ev.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  return (
    <div className={cx("fixed inset-0 z-50", open ? "pointer-events-auto" : "pointer-events-none")} aria-hidden={!open}>
      <div onClick={onClose} className={cx("absolute inset-0 bg-black/25 transition-opacity duration-200", open ? "opacity-100" : "opacity-0")} />
      <aside
        role="dialog"
        aria-label="Check-in details"
        className={cx(
          "absolute inset-y-2 right-2 flex w-[min(420px,calc(100vw-16px))] flex-col rounded-2xl border border-line bg-surface shadow-pop transition-transform duration-300 ease-[cubic-bezier(0.32,0.72,0,1)]",
          open ? "translate-x-0" : "translate-x-[calc(100%+16px)]",
        )}
      >
        {c && e && (
          <>
            <header className="flex items-start gap-3 border-b border-line p-5">
              <Avatar name={e.staffName} size={36} />
              <div className="min-w-0 flex-1">
                <p className="text-[15.5px] font-semibold">{e.staffName}</p>
                <p className="text-[13.5px] text-muted">{e.role} · {e.department}</p>
              </div>
              <button onClick={onClose} aria-label="Close" className="press grid size-8 place-items-center rounded-full text-ink-2 hover:bg-surface-2">
                <X size={16} />
              </button>
            </header>
            <dl className="flex-1 space-y-5 overflow-y-auto p-5">
              <Answer q="How are you today?"><MoodBadge mood={c.mood} /></Answer>
              <Answer q="What do you plan to achieve today?">{c.plan}</Answer>
              <Answer q="Who is aware of these plans?">{c.aware.join(", ")}</Answer>
              <Answer q="Any blockers?">
                {c.blocker ? <Badge tone="critical" icon={<AlertTriangle size={11} />}>{c.blocker}</Badge> : <span className="text-muted">None</span>}
              </Answer>
              <Answer q="What’s new outside of work?">{c.outside ?? <span className="text-muted">Skipped</span>}</Answer>
            </dl>
            <footer className="border-t border-line px-6 py-3.5 text-[13.5px] text-muted">
              Submitted <span className="tnum">{c.submittedAt}</span> via Microsoft Teams
            </footer>
          </>
        )}
      </aside>
    </div>
  );
}

function Answer({ q, children }: { q: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-[13px] font-medium text-muted">{q}</dt>
      <dd className="mt-1.5 text-[14.5px] text-ink">{children}</dd>
    </div>
  );
}
