// Synthetic data for the dashboard design. Shapes mirror the workbook columns
// (Staff Name, Staff ID, Email, Department) plus the check-in, timesheet and
// approval records described in the process flow. Nothing here is real.

export const TODAY = "2026-12-04"; // Friday
export const WEEK_LABEL = "Nov 30 – Dec 5";
export const TIMESHEET_DEADLINE = "Sat, Dec 5 · 11:59 PM";

export type Mood = "Great" | "Good" | "Okay" | "Stretched";
export type Stage = "pm" | "functional" | "pmo" | "coo";

export interface Employee {
  staffId: string;
  staffName: string;
  email: string;
  department: string;
  role: string;
  onLeave: boolean;
}

export interface CheckIn {
  staffId: string;
  submittedAt: string; // HH:MM, Africa/Lagos
  mood: Mood;
  plan: string;
  aware: string[];
  blocker: string | null;
  outside: string | null;
}

export interface ApprovalItem {
  id: string;
  staffId: string;
  week: string;
  hours: number;
  project: string;
  kind: "External" | "Internal";
  stage: Stage;
  waitingDays: number;
  exception: boolean;
}

// Deterministic PRNG so the design renders the same every time.
function seeded(seed: number) {
  let s = seed;
  return () => {
    s = (s * 1664525 + 1013904223) % 4294967296;
    return s / 4294967296;
  };
}
const rand = seeded(42);
const pick = <T,>(items: readonly T[]) => items[Math.floor(rand() * items.length)];

const FIRST = [
  "Adaeze", "Tunde", "Chiamaka", "Ifeoluwa", "Emeka", "Funmilayo", "Obinna", "Zainab",
  "Kelechi", "Temitope", "Ngozi", "Babatunde", "Amaka", "Segun", "Halima", "Chidi",
  "Bisola", "Ikenna", "Yetunde", "Uche", "Damilola", "Nneka", "Olumide", "Aisha",
  "Femi", "Oluchi", "Tobi", "Hauwa", "Kunle", "Ebere",
];
const LAST = [
  "Okafor", "Adeyemi", "Nwosu", "Balogun", "Eze", "Ogunleye", "Ibrahim", "Okonkwo",
  "Adebayo", "Uzor", "Lawal", "Chukwu", "Afolabi", "Bello", "Obi", "Salami",
  "Nnamdi", "Oyelaran", "Musa", "Onyeka",
];

export const DEPARTMENTS = [
  { name: "Engineering", size: 34, roles: ["Software Engineer", "Senior Engineer", "QA Engineer"] },
  { name: "Data & AI", size: 14, roles: ["Data Analyst", "ML Engineer"] },
  { name: "Product & Design", size: 12, roles: ["Product Manager", "Product Designer"] },
  { name: "Sales", size: 16, roles: ["Account Executive", "Solutions Consultant"] },
  { name: "Operations", size: 13, roles: ["Operations Analyst", "Service Desk Lead"] },
  { name: "Finance", size: 12, roles: ["Financial Analyst", "Accountant"] },
  { name: "Human Resources", size: 9, roles: ["HR Business Partner", "Talent Partner"] },
  { name: "Infrastructure", size: 8, roles: ["Cloud Engineer", "Network Engineer"] },
  { name: "PMO", size: 8, roles: ["Project Manager", "Delivery Lead"] },
] as const;

export const employees: Employee[] = DEPARTMENTS.flatMap((dept, d) =>
  Array.from({ length: dept.size }, (_, i) => {
    const first = pick(FIRST);
    const last = pick(LAST);
    const n = d * 100 + i + 1;
    return {
      staffId: `HT-${String(n).padStart(4, "0")}`,
      staffName: `${first} ${last}`,
      email: `${first}.${last}@example.com`.toLowerCase(),
      department: dept.name,
      role: pick(dept.roles),
      onLeave: rand() < 0.045,
    };
  }),
);

export const byId = new Map(employees.map((e) => [e.staffId, e]));

const PLANS = [
  "Finish the claims API pagination and open a PR for review",
  "Run UAT with the Heirs Insurance team on the onboarding flow",
  "Close out November reconciliation and share variance notes",
  "Draft Q1 hiring plan for the data team",
  "Migrate the reporting jobs to the new warehouse",
  "Sprint planning, then pair on the payments retry logic",
  "Prepare the client steering-committee deck",
  "Fix the flaky integration tests in the policy service",
  "Interview two candidates and write up feedback",
  "Patch the VPN gateways and update the runbook",
];
const BLOCKERS = [
  "Waiting on UAT sign-off from the client",
  "Staging environment has been down since morning",
  "Need access to the production read replica",
  "Requirements for the renewal flow are still changing",
  "Blocked on vendor API credentials",
];
const OUTSIDE = [
  "Started a 5k training plan",
  "Finished reading Atomic Habits",
  "My sister's wedding this weekend",
  null, null, null,
];
const MOODS: Mood[] = ["Great", "Good", "Good", "Good", "Okay", "Okay", "Stretched"];

const active = employees.filter((e) => !e.onLeave);
export const onLeaveToday = employees.length - active.length;

export const checkIns: CheckIn[] = active
  .filter(() => rand() < 0.84)
  .map((e) => {
    const minutes = 8 * 60 + 45 + Math.floor(rand() * 150);
    return {
      staffId: e.staffId,
      submittedAt: `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`,
      mood: pick(MOODS),
      plan: pick(PLANS),
      aware: [pick(active).staffName.split(" ")[0], pick(active).staffName.split(" ")[0]],
      blocker: rand() < 0.16 ? pick(BLOCKERS) : null,
      outside: pick(OUTSIDE),
    };
  })
  .sort((a, b) => b.submittedAt.localeCompare(a.submittedAt));

export const expectedToday = active.length;
export const respondedToday = checkIns.length;
export const blockersToday = checkIns.filter((c) => c.blocker).length;

// Response rate, last 16 weekdays (%), oldest first.
export const responseTrend = [
  { date: "Nov 13", value: 71 }, { date: "Nov 14", value: 68 }, { date: "Nov 17", value: 74 },
  { date: "Nov 18", value: 77 }, { date: "Nov 19", value: 75 }, { date: "Nov 20", value: 79 },
  { date: "Nov 21", value: 72 }, { date: "Nov 24", value: 80 }, { date: "Nov 25", value: 82 },
  { date: "Nov 26", value: 81 }, { date: "Nov 27", value: 84 }, { date: "Nov 28", value: 78 },
  { date: "Dec 1", value: 85 }, { date: "Dec 2", value: 83 },
  { date: "Dec 3", value: 86 },
  { date: "Dec 4", value: Math.round((respondedToday / expectedToday) * 100) },
];

// Utilization this week: logged ÷ available hours (%).
export const utilization = [
  { label: "Engineering", value: 88 },
  { label: "Data & AI", value: 84 },
  { label: "Infrastructure", value: 81 },
  { label: "PMO", value: 79 },
  { label: "Product & Design", value: 76 },
  { label: "Operations", value: 72 },
  { label: "Finance", value: 69 },
  { label: "Sales", value: 63 },
  { label: "Human Resources", value: 58 },
];

// Planned vs actual capacity, hours across the org, last 6 weeks.
export const capacity = [
  { week: "Oct 26", planned: 4720, actual: 4310 },
  { week: "Nov 2", planned: 4720, actual: 4480 },
  { week: "Nov 9", planned: 4680, actual: 4390 },
  { week: "Nov 16", planned: 4760, actual: 4620 },
  { week: "Nov 23", planned: 4760, actual: 4550 },
  { week: "Nov 30", planned: 4800, actual: 3920 },
];

export const STAGES: { key: Stage; label: string; owner: string }[] = [
  { key: "pm", label: "Project manager", owner: "External projects" },
  { key: "functional", label: "Functional manager", owner: "Internal projects" },
  { key: "pmo", label: "Head of PMO", owner: "Time logged by PMs" },
  { key: "coo", label: "COO", owner: "Final batch approval" },
];

const PROJECTS = [
  { name: "Heirs Insurance — Claims Portal", kind: "External" as const },
  { name: "Transcorp Power — Billing", kind: "External" as const },
  { name: "UBA — Treasury Dashboards", kind: "External" as const },
  { name: "Internal — Data Platform", kind: "Internal" as const },
  { name: "Internal — Hiring & Onboarding", kind: "Internal" as const },
  { name: "Internal — Security Hardening", kind: "Internal" as const },
];

export const approvals: ApprovalItem[] = Array.from({ length: 38 }, (_, i) => {
  const project = pick(PROJECTS);
  const stageRoll = rand();
  const stage: Stage =
    stageRoll < 0.42 ? (project.kind === "External" ? "pm" : "functional")
      : stageRoll < 0.68 ? "functional"
        : stageRoll < 0.88 ? "pmo"
          : "coo";
  return {
    id: `TS-${2400 + i}`,
    staffId: pick(active).staffId,
    week: i < 30 ? "Nov 23 – 29" : "Nov 16 – 22",
    hours: 32 + Math.round(rand() * 14),
    project: project.name,
    kind: project.kind,
    stage,
    waitingDays: 1 + Math.floor(rand() * (i < 30 ? 4 : 9)),
    exception: rand() < 0.08,
  };
});

export const projects = [
  { name: "Heirs Insurance — Claims Portal", planned: 620, actual: 588, people: 14, status: "On track" },
  { name: "Transcorp Power — Billing", planned: 410, actual: 452, people: 9, status: "Over" },
  { name: "UBA — Treasury Dashboards", planned: 300, actual: 214, people: 6, status: "Under" },
  { name: "Internal — Data Platform", planned: 360, actual: 341, people: 8, status: "On track" },
  { name: "Internal — Security Hardening", planned: 180, actual: 96, people: 4, status: "Under" },
] as const;

export const blockerThemes = [
  { theme: "Environment / access", count: 9, trend: +3 },
  { theme: "Client sign-off", count: 7, trend: +1 },
  { theme: "Changing requirements", count: 5, trend: -2 },
  { theme: "Vendor dependency", count: 3, trend: 0 },
];

// The signed-in employee's own week (Employee view + Timesheets page).
export const me = {
  staffName: "Damilola Adebayo",
  role: "Software Engineer",
  department: "Engineering",
  manager: "Chidi Okafor",
};

export const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"] as const;

export interface TimesheetRow {
  activity: string;
  project: string;
  fromCheckIn: boolean;
  hours: [number, number, number, number, number];
}

export const myTimesheet: TimesheetRow[] = [
  { activity: "Claims API pagination", project: "Heirs Insurance — Claims Portal", fromCheckIn: true, hours: [4, 3, 2, 0, 0] },
  { activity: "UAT support", project: "Heirs Insurance — Claims Portal", fromCheckIn: true, hours: [0, 2, 3, 4, 3] },
  { activity: "Payments retry logic", project: "Transcorp Power — Billing", fromCheckIn: true, hours: [2, 2, 1, 2, 2] },
  { activity: "Code review", project: "Internal — Data Platform", fromCheckIn: false, hours: [1, 0.5, 1, 1, 1] },
  { activity: "Sprint ceremonies", project: "Internal — Hiring & Onboarding", fromCheckIn: false, hours: [1, 0, 0, 1, 1.5] },
];

export const myHistory = [
  { week: "Oct 26", value: 39 }, { week: "Nov 2", value: 41 }, { week: "Nov 9", value: 38 },
  { week: "Nov 16", value: 42 }, { week: "Nov 23", value: 40 }, { week: "Nov 30", value: 41.5 },
];
