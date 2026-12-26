import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import {
  AlertTriangle,
  Building2,
  ClipboardCheck,
  FileSearch,
  FlaskConical,
  LayoutDashboard,
  Menu,
  X,
} from "lucide-react";

const NAV_ITEMS = [
  { to: "/", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/companies", label: "Companies", icon: Building2 },
  { to: "/anomalies", label: "Anomalies", icon: AlertTriangle },
  { to: "/data-quality", label: "Data Quality", icon: ClipboardCheck, pending: true },
  { to: "/investigations", label: "Investigations", icon: FileSearch, pending: true },
  { to: "/research", label: "Research", icon: FlaskConical, pending: true },
];

export default function AppShell({ readiness }) {
  const [mobileOpen, setMobileOpen] = useState(false);

  const sidebarContent = (
    <div className="flex h-full flex-col bg-slate-900 text-slate-200">
      <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
        <div>
          <div className="text-base font-semibold tracking-tight text-white">ForensIQ India</div>
          <div className="text-xs text-slate-400">Standalone anomaly screening</div>
        </div>
        <button
          type="button"
          className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-white lg:hidden"
          onClick={() => setMobileOpen(false)}
          aria-label="Close navigation"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 space-y-1 px-3 py-4" aria-label="Primary">
        {NAV_ITEMS.map(({ to, label, icon: Icon, end, pending }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={() => setMobileOpen(false)}
            className={({ isActive }) =>
              `flex items-center justify-between rounded-md px-3 py-2 text-sm font-medium transition-colors ${
                isActive
                  ? "bg-blue-600 text-white"
                  : "text-slate-300 hover:bg-slate-800 hover:text-white"
              }`
            }
          >
            <span className="flex items-center gap-2.5">
              <Icon className="h-4 w-4 shrink-0" />
              <span>{label}</span>
            </span>
            {pending && (
              <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] font-medium text-slate-400">
                3B
              </span>
            )}
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-slate-800 px-4 py-3 text-xs text-slate-400">
        <div className="flex items-center gap-2">
          <span
            className={`h-2 w-2 rounded-full ${
              readiness?.ready ? "bg-emerald-400" : readiness === null ? "bg-amber-400" : "bg-rose-400"
            }`}
          />
          <span>
            {readiness?.ready
              ? "Backend ready"
              : readiness === null
              ? "Checking backend..."
              : "Backend unavailable"}
          </span>
        </div>
        {readiness?.dataset_version && (
          <div className="mt-1 truncate text-[11px] text-slate-500">
            Dataset: {readiness.dataset_version}
          </div>
        )}
        <div className="mt-2 text-[11px] leading-snug text-slate-500">
          Educational retrospective prototype. No fraud or credit-risk claims.
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-slate-50 lg:flex">
      {/* Desktop fixed sidebar */}
      <aside className="hidden lg:fixed lg:inset-y-0 lg:left-0 lg:block lg:w-60">{sidebarContent}</aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div className="w-60 shrink-0">{sidebarContent}</div>
          <button
            type="button"
            className="flex-1 bg-slate-900/50"
            onClick={() => setMobileOpen(false)}
            aria-label="Close overlay"
          />
        </div>
      )}

      {/* Main area */}
      <div className="flex-1 lg:pl-60">
        <header className="sticky top-0 z-20 flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 lg:hidden">
          <div className="text-sm font-semibold text-slate-900">ForensIQ India</div>
          <button
            type="button"
            className="rounded-md border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-50"
            onClick={() => setMobileOpen(true)}
            aria-label="Open navigation"
          >
            <Menu className="h-5 w-5" />
          </button>
        </header>

        <main className="mx-auto max-w-[1400px] px-4 py-6 sm:px-6 lg:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
