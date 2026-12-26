import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api/client.js";
import { Badge, PageHeader, PaginationBar, SectionCard, StatePanel } from "../components/UI.jsx";
import {
  INVESTIGATION_DISPOSITIONS,
  INVESTIGATION_STATUSES,
  INVESTIGATION_TYPES,
  formatStatusLabel,
} from "../utils/format.js";

export default function InvestigationsPage() {
  const navigate = useNavigate();
  const [filters, setFilters] = useState({
    review_status: "",
    review_disposition: "",
    investigation_type: "",
    include_archived: false,
    page: 1,
    page_size: 20,
  });
  const [state, setState] = useState({ loading: true, error: null, data: null });
  const [formOpen, setFormOpen] = useState(false);
  const [form, setForm] = useState({
    observation_id: "",
    investigation_type: "financial_anomaly",
    title: "",
    analyst_summary: "",
  });
  const [formState, setFormState] = useState({ busy: false, error: null, existingId: null });

  useEffect(() => {
    const controller = new AbortController();
    setState((prev) => ({ ...prev, loading: true, error: null }));
    api
      .investigations(
        {
          review_status: filters.review_status,
          review_disposition: filters.review_disposition,
          investigation_type: filters.investigation_type,
          include_archived: filters.include_archived ? "true" : "",
          page: filters.page,
          page_size: filters.page_size,
        },
        controller.signal
      )
      .then((data) => setState({ loading: false, error: null, data }))
      .catch((err) => {
        if (err?.name === "AbortError") return;
        setState({ loading: false, error: err, data: null });
      });
    return () => controller.abort();
  }, [filters]);

  async function handleCreate(e) {
    e.preventDefault();
    const obsId = form.observation_id.trim();
    if (!obsId) {
      setFormState({ busy: false, error: "Observation ID is required.", existingId: null });
      return;
    }
    setFormState({ busy: true, error: null, existingId: null });
    try {
      const created = await api.createInvestigation({
        observation_id: obsId,
        investigation_type: form.investigation_type,
        title: form.title.trim() || null,
        analyst_summary: form.analyst_summary.trim() || null,
      });
      navigate(`/investigations/${created.investigation_id}`);
    } catch (err) {
      if (err.status === 409) {
        try {
          const existing = await api.investigations({
            observation_id: obsId,
            investigation_type: form.investigation_type,
            include_archived: false,
          });
          const match = existing.items?.[0];
          setFormState({
            busy: false,
            error: "An active investigation of this type already exists for that observation.",
            existingId: match?.investigation_id || null,
          });
          return;
        } catch {
          // fall through
        }
      }
      setFormState({ busy: false, error: err.message, existingId: null });
    }
  }

  const items = state.data?.items || [];

  return (
    <div className="space-y-5">
      <PageHeader
        title="Investigation Workspace"
        subtitle="Single-user local SQLite review state. Analyst notes and dispositions are stored separately from immutable analytical scores and rankings."
        actions={
          <button
            type="button"
            onClick={() => {
              setFormOpen((v) => !v);
              setFormState({ busy: false, error: null, existingId: null });
            }}
            className="rounded-md bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700"
          >
            {formOpen ? "Hide Create Form" : "New Investigation"}
          </button>
        }
      />

      {formOpen && (
        <SectionCard
          title="Create Investigation"
          subtitle="Use 'financial_anomaly' for scored candidates (617) or 'quality_review' for withheld observations (53). Reference-only rows cannot be opened."
        >
          <form onSubmit={handleCreate} className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label htmlFor="new-inv-obs" className="mb-1 block text-xs font-medium text-slate-600">
                Observation ID
              </label>
              <input
                id="new-inv-obs"
                type="text"
                value={form.observation_id}
                onChange={(e) => setForm((p) => ({ ...p, observation_id: e.target.value }))}
                placeholder="e.g. E2E_2025 or ITC_2025"
                className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
              />
            </div>

            <div>
              <label htmlFor="new-inv-type" className="mb-1 block text-xs font-medium text-slate-600">
                Investigation Type
              </label>
              <select
                id="new-inv-type"
                value={form.investigation_type}
                onChange={(e) => setForm((p) => ({ ...p, investigation_type: e.target.value }))}
                className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
              >
                {INVESTIGATION_TYPES.map((t) => (
                  <option key={t.value} value={t.value}>
                    {t.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="lg:col-span-2">
              <label htmlFor="new-inv-title" className="mb-1 block text-xs font-medium text-slate-600">
                Title (optional)
              </label>
              <input
                id="new-inv-title"
                type="text"
                maxLength={200}
                value={form.title}
                onChange={(e) => setForm((p) => ({ ...p, title: e.target.value }))}
                placeholder="Short review heading"
                className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
              />
            </div>

            <div className="sm:col-span-2 lg:col-span-4">
              <label htmlFor="new-inv-summary" className="mb-1 block text-xs font-medium text-slate-600">
                Analyst Summary (optional)
              </label>
              <textarea
                id="new-inv-summary"
                rows={2}
                maxLength={4000}
                value={form.analyst_summary}
                onChange={(e) => setForm((p) => ({ ...p, analyst_summary: e.target.value }))}
                placeholder="Initial review scope or hypothesis..."
                className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
              />
            </div>

            {formState.error && (
              <div className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900 sm:col-span-2 lg:col-span-4">
                {formState.error}{" "}
                {formState.existingId && (
                  <Link to={`/investigations/${formState.existingId}`} className="font-medium text-blue-700 underline">
                    Open existing investigation ({formState.existingId}) →
                  </Link>
                )}
              </div>
            )}

            <div className="flex items-center gap-2 sm:col-span-2 lg:col-span-4">
              <button
                type="submit"
                disabled={formState.busy}
                className="rounded-md bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700 disabled:opacity-50"
              >
                {formState.busy ? "Creating..." : "Create Investigation"}
              </button>
              <span className="text-[11px] text-slate-500">
                User-authored reviews are stored separately from automated explanations and archived research cases.
              </span>
            </div>
          </form>
        </SectionCard>
      )}

      {/* Filters */}
      <SectionCard>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label htmlFor="inv-status" className="mb-1 block text-xs font-medium text-slate-600">
              Review Status
            </label>
            <select
              id="inv-status"
              value={filters.review_status}
              onChange={(e) => setFilters((p) => ({ ...p, review_status: e.target.value, page: 1 }))}
              className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
            >
              <option value="">All statuses</option>
              {INVESTIGATION_STATUSES.map((s) => (
                <option key={s.value} value={s.value}>
                  {s.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="inv-disp" className="mb-1 block text-xs font-medium text-slate-600">
              Disposition
            </label>
            <select
              id="inv-disp"
              value={filters.review_disposition}
              onChange={(e) => setFilters((p) => ({ ...p, review_disposition: e.target.value, page: 1 }))}
              className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
            >
              <option value="">All dispositions</option>
              {INVESTIGATION_DISPOSITIONS.map((d) => (
                <option key={d.value} value={d.value}>
                  {d.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="inv-type" className="mb-1 block text-xs font-medium text-slate-600">
              Type
            </label>
            <select
              id="inv-type"
              value={filters.investigation_type}
              onChange={(e) => setFilters((p) => ({ ...p, investigation_type: e.target.value, page: 1 }))}
              className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
            >
              <option value="">All types</option>
              {INVESTIGATION_TYPES.map((t) => (
                <option key={t.value} value={t.value}>
                  {t.label}
                </option>
              ))}
            </select>
          </div>

          <div className="flex items-end pb-1">
            <label className="flex items-center gap-2 text-xs text-slate-700">
              <input
                type="checkbox"
                checked={filters.include_archived}
                onChange={(e) => setFilters((p) => ({ ...p, include_archived: e.target.checked, page: 1 }))}
                className="rounded border-slate-300"
              />
              Include archived investigations
            </label>
          </div>
        </div>
      </SectionCard>

      <StatePanel
        loading={state.loading}
        error={state.error}
        empty={!state.loading && !state.error && items.length === 0}
        emptyMessage="No investigations found. Start one from an anomaly detail page, a quality-withheld row, or click 'New Investigation'."
      />

      {!state.loading && !state.error && items.length > 0 && (
        <SectionCard>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[780px] border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-3 font-medium">Investigation</th>
                  <th className="py-2 pr-3 font-medium">Observation</th>
                  <th className="py-2 pr-3 font-medium">Type</th>
                  <th className="py-2 pr-3 font-medium">Status</th>
                  <th className="py-2 pr-3 font-medium">Disposition</th>
                  <th className="py-2 pr-3 text-right font-medium">Notes</th>
                  <th className="py-2 font-medium">Updated</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((inv) => (
                  <tr key={inv.investigation_id} className="hover:bg-slate-50">
                    <td className="py-2 pr-3 font-medium">
                      <Link to={`/investigations/${inv.investigation_id}`} className="text-blue-700 hover:underline">
                        {inv.title || inv.investigation_id}
                      </Link>
                      <div className="font-mono text-[10px] text-slate-400">{inv.investigation_id}</div>
                    </td>
                    <td className="py-2 pr-3 font-medium text-slate-800">{inv.observation_id}</td>
                    <td className="py-2 pr-3">
                      <Badge tone={inv.investigation_type === "quality_review" ? "caution" : "accent"}>
                        {formatStatusLabel(inv.investigation_type)}
                      </Badge>
                    </td>
                    <td className="py-2 pr-3">
                      <Badge tone={inv.is_archived ? "neutral" : inv.review_status === "closed" ? "positive" : "accent"}>
                        {inv.is_archived ? "Archived" : formatStatusLabel(inv.review_status)}
                      </Badge>
                    </td>
                    <td className="py-2 pr-3 text-slate-700">
                      {inv.review_disposition ? formatStatusLabel(inv.review_disposition) : <span className="text-slate-400">None</span>}
                    </td>
                    <td className="py-2 pr-3 text-right tabular-nums">{inv.note_count}</td>
                    <td className="py-2 tabular-nums text-slate-500">{inv.updated_at.slice(0, 10)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <PaginationBar
            pagination={state.data.pagination}
            onPageChange={(page) => setFilters((p) => ({ ...p, page }))}
          />
        </SectionCard>
      )}
    </div>
  );
}
