import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import {
  BarChart3, Blocks, CalendarClock, CheckCheck, FolderKanban, LayoutGrid, Menu, MessageSquareText,
  Moon, Sun, Users, X,
} from "lucide-react";
import { approvals, me, respondedToday } from "../data/mock";
import { Avatar, Segmented, cx } from "./ui";

export type Role = "employee" | "manager" | "pmo";
const RoleContext = createContext<Role>("pmo");
export const useRole = () => useContext(RoleContext);

const ROLES: { value: Role; label: string }[] = [
  { value: "employee", label: "Employee" },
  { value: "manager", label: "Manager" },
  { value: "pmo", label: "PMO · COO" },
];

const NAV = [
  { to: "/", label: "Overview", icon: LayoutGrid, count: undefined as number | undefined },
  { to: "/check-ins", label: "Check-ins", icon: MessageSquareText, count: respondedToday },
  { to: "/timesheets", label: "Timesheets", icon: CalendarClock, count: undefined },
  { to: "/approvals", label: "Approvals", icon: CheckCheck, count: approvals.length },
];

const LATER = [
  { label: "People", icon: Users },
  { label: "Projects", icon: FolderKanban },
  { label: "Reports", icon: BarChart3 },
  { label: "Integrations", icon: Blocks },
];

type Theme = "light" | "dark";

function useTheme(): [Theme, () => void] {
  const [theme, setTheme] = useState<Theme>(() => {
    try {
      const saved = localStorage.getItem("theme");
      if (saved === "light" || saved === "dark") return saved;
    } catch { /* storage unavailable */ }
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  });
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try { localStorage.setItem("theme", theme); } catch { /* storage unavailable */ }
  }, [theme]);
  return [theme, () => setTheme((t) => (t === "dark" ? "light" : "dark"))];
}

function Brand() {
  return (
    <div className="flex items-center gap-2.5 px-2">
      <span className="grid size-9 place-items-center rounded-xl bg-primary text-[13.5px] font-bold tracking-tight text-primary-ink">
        W
      </span>
      <div className="leading-tight">
        <p className="text-[14.5px] font-semibold tracking-[-0.01em]">Work Intelligence</p>
        <p className="text-[13px] text-muted">Heirs Technology</p>
      </div>
    </div>
  );
}

function SidebarContent({ onNavigate, theme, toggleTheme }: { onNavigate?: () => void; theme: Theme; toggleTheme: () => void }) {
  return (
    <div className="flex h-full flex-col gap-7 px-4 py-5">
      <Brand />
      <nav aria-label="Main" className="flex flex-col gap-0.5">
        {NAV.map(({ to, label, icon: Icon, count }) => (
          <NavLink
            key={to}
            to={to}
            end={to === "/"}
            onClick={onNavigate}
            className={({ isActive }) =>
              cx(
                "press flex h-10 items-center gap-3 rounded-xl px-3 text-[14.5px] font-medium",
                isActive ? "bg-surface text-ink shadow-[0_1px_2px_rgb(0_0_0/0.06)] ring-1 ring-line" : "text-ink-2 hover:bg-surface-2 hover:text-ink",
              )
            }
          >
            <Icon size={18} strokeWidth={1.75} aria-hidden />
            <span className="flex-1">{label}</span>
            {count !== undefined && <span className="tnum text-[13px] text-muted">{count}</span>}
          </NavLink>
        ))}
      </nav>

      <div>
        <p className="px-2.5 pb-1.5 text-[12.5px] font-medium uppercase tracking-[0.06em] text-muted">Organization</p>
        <div className="flex flex-col gap-0.5">
          {LATER.map(({ label, icon: Icon }) => (
            <span key={label} aria-disabled className="flex h-10 cursor-default items-center gap-3 rounded-xl px-3 text-[14.5px] font-medium text-muted/70">
              <Icon size={18} strokeWidth={1.75} aria-hidden />
              <span className="flex-1">{label}</span>
              <span className="rounded-full bg-surface-2 px-1.5 text-[12px] ring-1 ring-line">Soon</span>
            </span>
          ))}
        </div>
      </div>

      <div className="mt-auto flex items-center gap-2.5 rounded-xl px-2 py-2">
        <Avatar name={me.staffName} size={30} />
        <div className="min-w-0 flex-1 leading-tight">
          <p className="truncate text-[14px] font-medium">{me.staffName}</p>
          <p className="truncate text-[13px] text-muted">{me.role}</p>
        </div>
        <button
          onClick={toggleTheme}
          aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
          className="press grid size-8 place-items-center rounded-full text-ink-2 hover:bg-surface-2 hover:text-ink"
        >
          {theme === "dark" ? <Sun size={16} strokeWidth={1.75} /> : <Moon size={16} strokeWidth={1.75} />}
        </button>
      </div>
    </div>
  );
}

export function Shell({ children }: { children?: ReactNode }) {
  const [role, setRole] = useState<Role>("pmo");
  const [theme, toggleTheme] = useTheme();
  const [drawer, setDrawer] = useState(false);
  const location = useLocation();

  useEffect(() => setDrawer(false), [location.pathname]);
  useEffect(() => {
    if (!drawer) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setDrawer(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [drawer]);

  return (
    <RoleContext.Provider value={role}>
      <div className="min-h-dvh lg:grid lg:grid-cols-[272px_1fr]">
        <aside className="sticky top-0 hidden h-dvh border-r border-line bg-bg lg:block">
          <SidebarContent theme={theme} toggleTheme={toggleTheme} />
        </aside>

        {/* Mobile drawer */}
        <div className={cx("fixed inset-0 z-40 lg:hidden", drawer ? "pointer-events-auto" : "pointer-events-none")} aria-hidden={!drawer}>
          <div
            onClick={() => setDrawer(false)}
            className={cx("absolute inset-0 bg-black/30 transition-opacity duration-200", drawer ? "opacity-100" : "opacity-0")}
          />
          <div
            role="dialog"
            aria-label="Navigation"
            className={cx(
              "absolute inset-y-0 left-0 w-[264px] border-r border-line bg-bg transition-transform duration-300 ease-[cubic-bezier(0.32,0.72,0,1)]",
              drawer ? "translate-x-0" : "-translate-x-full",
            )}
          >
            <button onClick={() => setDrawer(false)} aria-label="Close navigation" className="absolute right-3 top-4 grid size-8 place-items-center rounded-full text-ink-2 hover:bg-surface-2">
              <X size={16} />
            </button>
            <SidebarContent onNavigate={() => setDrawer(false)} theme={theme} toggleTheme={toggleTheme} />
          </div>
        </div>

        <div className="min-w-0">
          <header className="sticky top-0 z-30 border-b border-line bg-bg/85 backdrop-blur-md">
            <div className="mx-auto flex h-16 max-w-[1760px] items-center gap-3 px-4 sm:px-6 lg:px-10">
              <button onClick={() => setDrawer(true)} aria-label="Open navigation" className="press -ml-1 grid size-8 place-items-center rounded-full text-ink-2 hover:bg-surface-2 lg:hidden">
                <Menu size={18} />
              </button>
              <p className="hidden text-[14px] text-muted sm:block">
                Fri, Dec 4 <span className="mx-1.5 text-line-strong">/</span> Week 49
              </p>
              <div className="ml-auto flex items-center gap-3">
                <span className="hidden items-center gap-1.5 text-[13.5px] text-muted md:flex">
                  <span className="relative flex size-2">
                    <span className="absolute inline-flex size-full animate-ping rounded-full bg-good opacity-50" />
                    <span className="relative inline-flex size-2 rounded-full bg-good" />
                  </span>
                  Check-ins sent 8:45 AM
                </span>
                <Segmented label="View as" options={ROLES} value={role} onChange={setRole} />
              </div>
            </div>
          </header>
          <main className="mx-auto max-w-[1760px] px-4 pb-16 pt-6 sm:px-6 lg:px-10 lg:pt-10">{children ?? <Outlet />}</main>
        </div>
      </div>
    </RoleContext.Provider>
  );
}
