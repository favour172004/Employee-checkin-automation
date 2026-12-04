import { useState } from "react";
import { AlertTriangle, Check, CheckCheck, Undo2, X } from "lucide-react";
import { STAGES, approvals as seed, byId, type Stage } from "../data/mock";
import { ApprovalTrack } from "../components/workflow";
import { Avatar, Badge, Button, Card, EmptyState, PageHeader, cx } from "../components/ui";

type Outcome = { id: string; action: "approved" | "returned"; comment?: string };

export default function Approvals() {
  const [stage, setStage] = useState<Stage | "all">("all");
  const [handled, setHandled] = useState<Outcome[]>([]);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [returning, setReturning] = useState<string | null>(null);
  const [comment, setComment] = useState("");

  const done = new Set(handled.map((h) => h.id));
  const rows = seed.filter((a) => !done.has(a.id) && (stage === "all" || a.stage === stage));
  const allSelected = rows.length > 0 && rows.every((r) => selected.has(r.id));

  const approve = (ids: string[]) => {
    setHandled((h) => [...h, ...ids.map((id) => ({ id, action: "approved" as const }))]);
    setSelected(new Set());
  };
  const toggle = (id: string) =>
    setSelected((s) => {
      const next = new Set(s);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  const approvedCount = handled.filter((h) => h.action === "approved").length;
  const returnedCount = handled.length - approvedCount;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Approvals"
        description="External projects start with the project manager, internal projects with the functional manager"
        actions={handled.length > 0 && (
          <span className="text-[14px] text-muted">
            <span className="tnum font-medium text-ink">{approvedCount}</span> approved ·{" "}
            <span className="tnum font-medium text-ink">{returnedCount}</span> returned this session
          </span>
        )}
      />

      <ApprovalTrack active={stage} onSelect={(s) => setStage((cur) => (cur === s ? "all" : s))} />

      <Card bodyClassName="p-0">
        <div className="flex min-h-[52px] flex-wrap items-center gap-3 border-b border-line px-6 py-3">
          {selected.size > 0 ? (
            <>
              <span className="tnum text-[14.5px] font-medium">{selected.size} selected</span>
              <Button size="sm" variant="primary" onClick={() => approve([...selected])}>
                <CheckCheck size={13} aria-hidden /> Approve selected
              </Button>
              <Button size="sm" variant="ghost" onClick={() => setSelected(new Set())}>Clear</Button>
            </>
          ) : (
            <>
              <p className="text-[14.5px] font-semibold">
                {stage === "all" ? "All stages" : STAGES.find((s) => s.key === stage)!.label}
              </p>
              <span className="tnum text-[14px] text-muted">{rows.length} timesheets</span>
              {stage !== "all" && (
                <button onClick={() => setStage("all")} className="press ml-auto inline-flex items-center gap-1 rounded-full px-2 py-1 text-[13.5px] text-ink-2 hover:bg-surface-2">
                  <X size={12} aria-hidden /> Show all stages
                </button>
              )}
            </>
          )}
        </div>

        {rows.length === 0 ? (
          <EmptyState icon={<Check size={18} />} title="Nothing waiting here" body="Every timesheet at this stage has been handled. Approved weeks move to the next approver automatically." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[820px] text-[14.5px]">
              <thead>
                <tr className="border-b border-line text-left text-[13px] text-muted">
                  <th className="w-10 py-3 pl-6">
                    <input
                      type="checkbox"
                      aria-label="Select all"
                      checked={allSelected}
                      onChange={() => setSelected(allSelected ? new Set() : new Set(rows.map((r) => r.id)))}
                      className="size-3.5 accent-[var(--ink)]"
                    />
                  </th>
                  <th className="px-3 py-2.5 font-medium">Employee</th>
                  <th className="px-3 py-2.5 font-medium">Project</th>
                  <th className="px-3 py-2.5 font-medium">Week</th>
                  <th className="px-3 py-2.5 text-right font-medium">Hours</th>
                  <th className="px-3 py-2.5 font-medium">With</th>
                  <th className="px-3 py-2.5 text-right font-medium">Waiting</th>
                  <th className="px-6 py-3" />
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {rows.map((a) => {
                  const e = byId.get(a.staffId)!;
                  const isReturning = returning === a.id;
                  return (
                    <tr key={a.id} className={cx("align-top transition-colors duration-150", selected.has(a.id) ? "bg-series-1/[0.05]" : "hover:bg-surface-2/60")}>
                      <td className="py-3.5 pl-6">
                        <input type="checkbox" aria-label={`Select ${e.staffName}`} checked={selected.has(a.id)} onChange={() => toggle(a.id)} className="mt-1.5 size-3.5 accent-[var(--ink)]" />
                      </td>
                      <td className="px-3 py-3">
                        <div className="flex items-center gap-2.5">
                          <Avatar name={e.staffName} size={26} />
                          <div className="min-w-0">
                            <p className="truncate font-medium">{e.staffName}</p>
                            <p className="truncate text-[13px] text-muted">{e.department}</p>
                          </div>
                        </div>
                      </td>
                      <td className="px-3 py-3">
                        <p className="max-w-[240px] truncate text-ink">{a.project}</p>
                        <p className="mt-0.5 flex items-center gap-1.5 text-[13px] text-muted">
                          {a.kind}
                          {a.exception && <Badge tone="warning" icon={<AlertTriangle size={10} />}>Reopened by exception</Badge>}
                        </p>
                      </td>
                      <td className="whitespace-nowrap px-3 py-3 text-ink-2">{a.week}</td>
                      <td className="tnum px-3 py-3 text-right font-medium">{a.hours} h</td>
                      <td className="whitespace-nowrap px-3 py-3 text-ink-2">{STAGES.find((s) => s.key === a.stage)!.label}</td>
                      <td className={cx("tnum px-3 py-3 text-right", a.waitingDays >= 5 ? "font-medium text-critical-ink" : "text-ink-2")}>{a.waitingDays}d</td>
                      <td className="px-6 py-2.5">
                        {isReturning ? (
                          <form
                            className="flex w-[260px] flex-col gap-2"
                            onSubmit={(ev) => {
                              ev.preventDefault();
                              setHandled((h) => [...h, { id: a.id, action: "returned", comment }]);
                              setReturning(null);
                              setComment("");
                            }}
                          >
                            <textarea
                              autoFocus
                              rows={2}
                              value={comment}
                              onChange={(ev) => setComment(ev.target.value)}
                              placeholder="What should they change?"
                              className="w-full resize-none rounded-lg border border-line-strong bg-surface px-2.5 py-1.5 text-[14px] outline-none focus:border-series-1 focus:ring-3 focus:ring-series-1/15"
                            />
                            <div className="flex justify-end gap-1.5">
                              <Button type="button" size="sm" variant="ghost" onClick={() => setReturning(null)}>Cancel</Button>
                              <Button type="submit" size="sm" disabled={!comment.trim()}>Return to employee</Button>
                            </div>
                          </form>
                        ) : (
                          <div className="flex justify-end gap-1.5">
                            <Button size="sm" variant="ghost" onClick={() => { setReturning(a.id); setComment(""); }}>
                              <Undo2 size={13} aria-hidden /> Return
                            </Button>
                            <Button size="sm" variant="primary" onClick={() => approve([a.id])}>
                              <Check size={13} aria-hidden /> Approve
                            </Button>
                          </div>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
