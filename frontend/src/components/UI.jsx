export function PageHeader({ title, subtitle, actions }) {
  return (
    <div className="mb-6 flex flex-col gap-3 border-b border-slate-200 pb-4 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-slate-900">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-slate-600">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function MetricCard({ label, value, detail }) {
  return (
    <div className="rounded-md border border-slate-200 bg-white px-4 py-3.5">
      <div className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</div>
      <div className="mt-1 text-2xl font-semibold tabular-nums text-slate-900">{value}</div>
      {detail && <div className="mt-1 text-xs text-slate-500">{detail}</div>}
    </div>
  );
}

export function SectionCard({ title, subtitle, actions, children }) {
  return (
    <section className="rounded-md border border-slate-200 bg-white">
      {(title || actions) && (
        <div className="flex flex-col gap-2 border-b border-slate-200 px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            {title && <h2 className="text-sm font-semibold text-slate-900">{title}</h2>}
            {subtitle && <p className="text-xs text-slate-500">{subtitle}</p>}
          </div>
          {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
        </div>
      )}
      <div className="p-4">{children}</div>
    </section>
  );
}

const BADGE_STYLES = {
  neutral: "bg-slate-100 text-slate-700 border-slate-200",
  accent: "bg-blue-50 text-blue-700 border-blue-200",
  caution: "bg-amber-50 text-amber-800 border-amber-200",
  positive: "bg-emerald-50 text-emerald-800 border-emerald-200",
  negative: "bg-rose-50 text-rose-800 border-rose-200",
};

export function Badge({ children, tone = "neutral" }) {
  return (
    <span
      className={`inline-flex items-center rounded border px-1.5 py-0.5 text-[11px] font-medium whitespace-nowrap ${
        BADGE_STYLES[tone] || BADGE_STYLES.neutral
      }`}
    >
      {children}
    </span>
  );
}

export function StatePanel({ loading, error, empty, emptyMessage = "No matching records found." }) {
  if (loading) {
    return (
      <div className="rounded-md border border-slate-200 bg-white px-4 py-8 text-center text-sm text-slate-500">
        Loading analytical data...
      </div>
    );
  }
  if (error) {
    return (
      <div className="rounded-md border border-rose-200 bg-rose-50 px-4 py-4 text-sm text-rose-800">
        <div className="font-medium">Unable to load data</div>
        <div className="mt-1 text-xs text-rose-700">{error.message || String(error)}</div>
      </div>
    );
  }
  if (empty) {
    return (
      <div className="rounded-md border border-slate-200 bg-white px-4 py-8 text-center text-sm text-slate-500">
        {emptyMessage}
      </div>
    );
  }
  return null;
}

export function PaginationBar({ pagination, onPageChange }) {
  if (!pagination || pagination.total_pages <= 1) return null;
  const { page, total_pages, total_items, page_size } = pagination;
  const start = total_items === 0 ? 0 : (page - 1) * page_size + 1;
  const end = Math.min(page * page_size, total_items);
  return (
    <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
      <div className="tabular-nums">
        Showing {start}–{end} of {total_items}
      </div>
      <div className="flex items-center gap-1.5">
        <button
          type="button"
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
          className="rounded border border-slate-300 bg-white px-2.5 py-1 font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
        >
          Previous
        </button>
        <span className="px-2 tabular-nums">
          Page {page} of {total_pages}
        </span>
        <button
          type="button"
          disabled={page >= total_pages}
          onClick={() => onPageChange(page + 1)}
          className="rounded border border-slate-300 bg-white px-2.5 py-1 font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
        >
          Next
        </button>
      </div>
    </div>
  );
}
