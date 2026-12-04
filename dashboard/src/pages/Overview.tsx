import { useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, ArrowRight, ArrowUpRight, CalendarClock, Check, Download, Undo2 } from "lucide-react";
import {
  WEEK_LABEL, TIMESHEET_DEADLINE, approvals, blockerThemes, blockersToday, byId, capacity, checkIns,
  employees, expectedToday, me, myHistory, myTimesheet, onLeaveToday, projects, respondedToday,
  responseTrend, utilization,
} from "../data/mock";
import { BarList, LineChart, PlanVsActual, Sparkline } from "../components/charts";
import { useRole } from "../components/Shell";
import { ApprovalTrack, CheckInForm, MoodBadge } from "../components/workflow";
import { Avatar, Badge, Button, Card, EmptyState, Meter, PageHeader, StatTile, cx } from "../components/ui";

export default function Overview() {
  const role = useRole();
  return (
    <div key={role}>
      {role === "pmo" && <PmoOverview />}
      {role === "manager" && <ManagerOverview />}
      {role === "employee" && <EmployeeOverview />}
    </div>
  );
}

const rate = Math.round((respondedToday / expectedToday) * 100);

/* ───────────────────────────── PMO / COO ───────────────────────────── */

function PmoOverview() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="Enterprise overview"
        description={`${employees.length} people across ${utilization.length} functions · Week of ${WEEK_LABEL}`}
        actions={
          <Button>
            <Download size={14} aria-hidden /> Export
          </Button>
        }
      />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatTile label="Check-in rate today" value={rate} unit="%" delta={rate - 86} deltaLabel="pts vs yesterday">
          <Sparkline values={responseTrend.map((d) => d.value)} />
        </StatTile>
        <StatTile label="Enterprise utilization" value="77" unit="%" delta={2} deltaLabel="pts vs last week">
          <Sparkline values={[71, 73, 72, 75, 75, 77]} />
        </StatTile>
        <StatTile label="Timesheets in review" value={approvals.length} delta={-6} deltaLabel="vs last week" upIsGood={false}>
          <Sparkline values={[52, 47, 49, 44, 44, 38]} />
        </StatTile>
        <StatTile label="Open blockers" value={blockersToday} delta={2} deltaLabel="vs yesterday" upIsGood={false}>
          <Sparkline values={[22, 19, 21, 17, 16, blockersToday]} />
        </StatTile>
      </div>

      <Card title="Approval pipeline" description="Timesheets for weeks ending Nov 22 and Nov 29" action={<Link to="/approvals" className="inline-flex items-center gap-1 text-[14px] font-medium text-ink-2 hover:text-ink">Open queue <ArrowRight size={13} /></Link>}>
        <ApprovalTrack />
      </Card>

      <div className="grid gap-6 lg:grid-cols-5">
        <Card
          className="lg:col-span-3"
          title="Check-in response rate"
          description={`Share of employees not on leave who replied · ${onLeaveToday} on leave today`}
        >
          <LineChart data={responseTrend} seriesLabel="Response rate" height={420} />
        </Card>
        <Card className="lg:col-span-2" title="Utilization by function" description="Logged ÷ available hours, this week">
          <BarList data={utilization} target={80} />
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <Card className="lg:col-span-3" title="Planned vs actual capacity" description="Hours across the organization · current week in progress">
          <PlanVsActual data={capacity.map((c) => ({ label: c.week, planned: c.planned, actual: c.actual }))} format={(v) => `${v.toLocaleString()} h`} height={280} />
        </Card>
        <Card className="lg:col-span-2" title="Blocker themes" description="Extracted from today’s check-ins">
          <ul className="divide-y divide-line">
            {blockerThemes.map((b) => (
              <li key={b.theme} className="flex items-center gap-3 py-2.5 first:pt-0 last:pb-0">
                <span className="flex-1 text-[14.5px] text-ink">{b.theme}</span>
                <span className={cx("tnum w-10 text-right text-[13.5px]", b.trend > 0 ? "text-critical-ink" : b.trend < 0 ? "text-good-ink" : "text-muted")}>
                  {b.trend > 0 ? `+${b.trend}` : b.trend === 0 ? "–" : b.trend}
                </span>
                <span className="tnum w-6 text-right text-[14.5px] font-semibold">{b.count}</span>
              </li>
            ))}
          </ul>
          <p className="mt-4 text-[13px] text-muted">Change vs last Friday</p>
        </Card>
      </div>

      <Card title="Projects" description="Planned vs logged hours, this month" bodyClassName="px-0 pb-1 pt-3">
        <ProjectTable />
      </Card>
    </div>
  );
}

function ProjectTable() {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[620px] text-left text-[14.5px]">
        <thead>
          <tr className="border-b border-line text-[13px] text-muted">
            <th className="px-6 pb-2 font-medium">Project</th>
            <th className="px-3 pb-2 text-right font-medium">People</th>
            <th className="px-3 pb-2 text-right font-medium">Planned</th>
            <th className="px-3 pb-2 text-right font-medium">Logged</th>
            <th className="w-[22%] px-3 pb-2 font-medium">Burn</th>
            <th className="px-6 pb-2 text-right font-medium">Status</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {projects.map((p) => {
            const pct = Math.round((p.actual / p.planned) * 100);
            return (
              <tr key={p.name} className="transition-colors duration-150 hover:bg-surface-2/60">
                <td className="px-6 py-3.5 font-medium text-ink">{p.name}</td>
                <td className="tnum px-3 py-3 text-right text-ink-2">{p.people}</td>
                <td className="tnum px-3 py-3 text-right text-ink-2">{p.planned} h</td>
                <td className="tnum px-3 py-3 text-right text-ink">{p.actual} h</td>
                <td className="px-3 py-3">
                  <div className="flex items-center gap-2">
                    <Meter value={pct} max={120} tone={pct > 100 ? "critical" : "series"} />
                    <span className="tnum w-9 text-right text-[13.5px] text-muted">{pct}%</span>
                  </div>
                </td>
                <td className="px-6 py-3.5 text-right">
                  {p.status === "On track" && <Badge tone="good" icon={<Check size={12} />}>On track</Badge>}
                  {p.status === "Over" && <Badge tone="critical" icon={<ArrowUpRight size={12} />}>Over plan</Badge>}
                  {p.status === "Under" && <Badge tone="warning" icon={<AlertTriangle size={11} />}>Behind</Badge>}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

/* ───────────────────────────── Manager ───────────────────────────── */

const team = employees.filter((e) => e.department === "Engineering");
const teamIds = new Set(team.map((e) => e.staffId));
const teamCheckIns = checkIns.filter((c) => teamIds.has(c.staffId));
const teamExpected = team.filter((e) => !e.onLeave).length;

function ManagerOverview() {
  const [queue, setQueue] = useState(() => approvals.filter((a) => a.stage === "pm" || a.stage === "functional").slice(0, 6));
  const [done, setDone] = useState<{ id: string; action: "approved" | "returned" }[]>([]);
  const act = (id: string, action: "approved" | "returned") => {
    setDone((d) => [...d, { id, action }]);
    setQueue((q) => q.filter((a) => a.id !== id));
  };
  const teamBlockers = teamCheckIns.filter((c) => c.blocker);

  return (
    <div className="space-y-6">
      <PageHeader title="Engineering" description={`Your team of ${team.length} · Week of ${WEEK_LABEL}`} />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatTile label="Team check-ins today" value={`${teamCheckIns.length}/${teamExpected}`} footnote={`${team.length - teamExpected} on leave`} />
        <StatTile label="Team utilization" value="88" unit="%" delta={3} deltaLabel="pts vs last week" />
        <StatTile label="Awaiting your approval" value={queue.length} footnote="Week ending Nov 29" />
        <StatTile label="Blockers raised" value={teamBlockers.length} footnote="From today’s check-ins" />
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <Card
          className="lg:col-span-3"
          title="Timesheet approvals"
          description="Approve, or return with comments to the employee"
          action={<Link to="/approvals" className="inline-flex items-center gap-1 text-[14px] font-medium text-ink-2 hover:text-ink">All <ArrowRight size={13} /></Link>}
          bodyClassName="px-0 pb-2 pt-3"
        >
          {queue.length === 0 ? (
            <EmptyState icon={<Check size={18} />} title="You’re all caught up" body={`${done.length} timesheets handled. New submissions arrive as employees submit before Saturday 11:59 PM.`} />
          ) : (
            <ul className="divide-y divide-line">
              {queue.map((a) => {
                const e = byId.get(a.staffId)!;
                return (
                  <li key={a.id} className="flex flex-wrap items-center gap-3 px-6 py-3.5">
                    <Avatar name={e.staffName} />
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-[14.5px] font-medium">{e.staffName}</p>
                      <p className="truncate text-[13.5px] text-muted">{a.project} · <span className="tnum">{a.hours} h</span></p>
                    </div>
                    {a.exception && <Badge tone="warning" icon={<AlertTriangle size={11} />}>Reopened</Badge>}
                    <div className="flex gap-1.5">
                      <Button size="sm" variant="ghost" onClick={() => act(a.id, "returned")}>
                        <Undo2 size={13} aria-hidden /> Return
                      </Button>
                      <Button size="sm" variant="primary" onClick={() => act(a.id, "approved")}>
                        <Check size={13} aria-hidden /> Approve
                      </Button>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </Card>

        <Card className="lg:col-span-2" title="Blockers in your team" description="Raised in today’s check-ins">
          {teamBlockers.length === 0 ? (
            <EmptyState icon={<Check size={18} />} title="No blockers today" body="Nobody on your team reported a blocker." />
          ) : (
            <ul className="space-y-3">
              {teamBlockers.map((c) => {
                const e = byId.get(c.staffId)!;
                return (
                  <li key={c.staffId} className="flex gap-3">
                    <Avatar name={e.staffName} size={26} />
                    <div className="min-w-0">
                      <p className="text-[14px] font-medium">{e.staffName}</p>
                      <p className="text-[14px] text-ink-2">{c.blocker}</p>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </Card>
      </div>

      <Card title="Today’s check-ins" description="Latest first" bodyClassName="px-0 pb-1 pt-3" action={<Link to="/check-ins" className="inline-flex items-center gap-1 text-[14px] font-medium text-ink-2 hover:text-ink">View all <ArrowRight size={13} /></Link>}>
        <ul className="divide-y divide-line">
          {teamCheckIns.slice(0, 6).map((c) => {
            const e = byId.get(c.staffId)!;
            return (
              <li key={c.staffId} className="grid grid-cols-[auto_1fr] gap-3 px-6 py-3.5 sm:grid-cols-[auto_180px_1fr_auto] sm:items-center">
                <Avatar name={e.staffName} />
                <div className="min-w-0">
                  <p className="truncate text-[14.5px] font-medium">{e.staffName}</p>
                  <p className="tnum text-[13.5px] text-muted">{c.submittedAt}</p>
                </div>
                <p className="col-span-2 text-[14px] text-ink-2 sm:col-span-1">{c.plan}</p>
                <div className="col-span-2 sm:col-span-1"><MoodBadge mood={c.mood} /></div>
              </li>
            );
          })}
        </ul>
      </Card>
    </div>
  );
}

/* ───────────────────────────── Employee ───────────────────────────── */

function EmployeeOverview() {
  const total = myTimesheet.reduce((n, r) => n + r.hours.reduce((a, b) => a + b, 0), 0);
  const byProject = Object.entries(
    myTimesheet.reduce<Record<string, number>>((acc, r) => {
      acc[r.project] = (acc[r.project] ?? 0) + r.hours.reduce((a, b) => a + b, 0);
      return acc;
    }, {}),
  ).sort((a, b) => b[1] - a[1]);

  return (
    <div className="space-y-6">
      <PageHeader title={`Good morning, ${me.staffName.split(" ")[0]}`} description={`${me.role} · ${me.department} · Reports to ${me.manager}`} />

      <div className="grid gap-6 lg:grid-cols-5">
        <Card className="lg:col-span-3" title="Today’s check-in" description="Friday, December 4 · takes about a minute">
          <CheckInForm />
        </Card>

        <div className="grid grid-cols-2 gap-3 lg:col-span-2 lg:grid-cols-1 lg:content-start">
          <StatTile label="Hours this week" value={total} unit="h" footnote="of 40 h available" />
          <StatTile label="My utilization" value={Math.round((total / 40) * 100)} unit="%" delta={4} deltaLabel="pts vs last week" />
          <div className="col-span-2 flex items-center gap-3 rounded-2xl border border-warning/40 bg-warning/[0.08] p-4 lg:col-span-1">
            <CalendarClock size={18} className="shrink-0 text-warning-ink" aria-hidden />
            <div className="min-w-0 flex-1">
              <p className="text-[14px] font-semibold text-ink">Timesheet due {TIMESHEET_DEADLINE}</p>
              <p className="text-[13.5px] text-ink-2">Pre-filled from your check-ins. Locks after the deadline.</p>
            </div>
            <Link to="/timesheets" className="press inline-flex h-7 shrink-0 items-center rounded-full bg-primary px-3 text-[13.5px] font-medium text-primary-ink">
              Review
            </Link>
          </div>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Where my time went" description="This week, by project">
          <ul className="space-y-3.5">
            {byProject.map(([project, hours]) => (
              <li key={project}>
                <div className="mb-1.5 flex items-baseline justify-between gap-3">
                  <span className="truncate text-[14px] text-ink">{project}</span>
                  <span className="tnum text-[14px] font-medium">{hours} h</span>
                </div>
                <Meter value={hours} max={total} />
              </li>
            ))}
          </ul>
        </Card>
        <Card title="Weekly hours" description="Last 6 weeks">
          <LineChart
            data={myHistory.map((h) => ({ date: h.week, value: h.value }))}
            domain={[30, 45]}
            format={(v) => `${v}h`}
            seriesLabel="Hours logged"
            height={180}
          />
        </Card>
      </div>
    </div>
  );
}
