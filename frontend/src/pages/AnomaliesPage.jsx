import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api/client.js";
import { Badge, PageHeader, PaginationBar, SectionCard, StatePanel } from "../components/UI.jsx";
import {
  formatFiscalYear,
  formatScore,
  formatStatusLabel,
  parseBudgetParam,
} from "../utils/format.js";

const SCORED_YEARS = [2023, 2024, 2025, 2026];
const ALERT_CATEGORIES = [
  "Earnings quality",
  "Unusual growth",
  "Weak cash generation",
  "Working capital",
  "Liquidity",
  "Historical deterioration",
  "Multivariate unusualness",
];

export default function AnomaliesPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const urlBudget = parseBudgetParam(searchParams.get("budget"));
  const [symbolInput, setSymbolInput] = useState("");
  const [filters, setFilters] = useState(() => ({
    budget: urlBudget,
    fy_end_year: "",
    symbol: "",
    alert_category: "",
    agreement_20: "",
    peer_support_status: "",
    page: 1,
    page_size: 20,
  }));
  const [state, setState] = useState({ loading: true, error: null, data: null });

  // Keep budget filter synced if the user navigates directly to /anomalies?budget=...
  useEffect(() => {
    setFilters((prev) => (prev.budget === urlBudget ? prev : { ...prev, budget: urlBudget, page: 1 }));
  }, [urlBudget]);

  useEffect(() => {
    const controller = new AbortController();
    setState((prev) => ({ ...prev, loading: true, error: null }));
    api
      .anomalies(filters, controller.signal)
      .then((data) => setState({ loading: false, error: null, data }))
      .catch((err) => {
        if (err?.name === "AbortError") return;
        setState({ loading: false, error: err, data: null });
      });
    return () => controller.abort();
  }, [filters]);

  const hasFilter = Boolean(
    filters.budget || filters.fy_end_year || filters.symbol || filters.alert_category || filters.agreement_20 || filters.peer_support_status
  );

  function updateFilter(key, value) {
    if (key === "budget") {
      const safeBudget = parseBudgetParam(value);
      const nextParams = new URLSearchParams(searchParams);
      if (safeBudget) nextParams.set("budget", safeBudget);
      else nextParams.delete("budget");
      setSearchParams(nextParams, { replace: true });
      setFilters((prev) => ({ ...prev, budget: safeBudget, page: 1 }));
      return;
    }
    setFilters((prev) => ({ ...prev, [key]: value, page: 1 }));
  }

  function handleSymbolSubmit(e) {
    e.preventDefault();
    setFilters((prev) => ({ ...prev, symbol: symbolInput.trim().toUpperCase(), page: 1 }));
  }

  const items = state.data?.items || [];

  return (
    <div className="space-y-5">
      <PageHeader
        title="Anomaly Intelligence Queue"
        subtitle="Ranked by the five-feature directional empirical tail against the frozen FY2018–22 reference. Scores indicate statistical rarity, not fraud probabilities or severity labels."
      />

      {/* Review Budget Quick Selector + Filters */}
      <SectionCard>
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <span className="text-xs font-medium text-slate-600">Review budget:</span>
          {[
            { value: "", label: "All (617)" },
            { value: "5", label: "Top 5" },
            { value: "10", label: "Top 10" },
            { value: "20", label: "Top 20" },
            { value: "50", label: "Top 50" },
          ].map((opt) => (
            <button
              key={opt.value}
              type="button"
              onClick={() => updateFilter("budget", opt.value)}
              className={`rounded border px-2.5 py-1 text-xs font-medium ${
                String(filters.budget) === opt.value
                  ? "border-blue-600 bg-blue-600 text-white"
                  : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>

        <form onSubmit={handleSymbolSubmit} className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div>
            <label htmlFor="anom-symbol" className="mb-1 block text-xs font-medium text-slate-600">
              Company Symbol
            </label>
            <div className="flex gap-1.5">
              <input
                id="anom-symbol"
                type="text"
                value={symbolInput}
                onChange={(e) => setSymbolInput(e.target.value)}
                placeholder="e.g. GRSE"
                className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900"
              />
              <button type="submit" className="rounded-md bg-slate-800 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-slate-900">
                Go
              </button>
            </div>
          </div>

          <div>
            <label htmlFor="anom-fy" className="mb-1 block text-xs font-medium text-slate-600">
              Fiscal Year
            </label>
            <select
              id="anom-fy"
              value={filters.fy_end_year}
              onChange={(e) => updateFilter("fy_end_year", e.target.value)}
              className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900"
            >
              <option value="">All scored years</option>
              {SCORED_YEARS.map((fy) => (
                <option key={fy} value={fy}>
                  FY{fy}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="anom-cat" className="mb-1 block text-xs font-medium text-slate-600">
              Alert Category
            </label>
            <select
              id="anom-cat"
              value={filters.alert_category}
              onChange={(e) => updateFilter("alert_category", e.target.value)}
              className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900"
            >
              <option value="">All categories</option>
              {ALERT_CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="anom-agree" className="mb-1 block text-xs font-medium text-slate-600">
              Top-20 Model Agreement
            </label>
            <select
              id="anom-agree"
              value={filters.agreement_20}
              onChange={(e) => updateFilter("agreement_20", e.target.value)}
              className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900"
            >
              <option value="">All observations</option>
              <option value="both">Both (Tail + IF)</option>
              <option value="statistical_only">Tail only</option>
              <option value="isolation_only">IF only</option>
              <option value="neither">Outside both top-20</option>
            </select>
          </div>

          <div>
            <label htmlFor="anom-peer" className="mb-1 block text-xs font-medium text-slate-600">
              Peer Reference
            </label>
            <select
              id="anom-peer"
              value={filters.peer_support_status}
              onChange={(e) => updateFilter("peer_support_status", e.target.value)}
              className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900"
            >
              <option value="">All references</option>
              <option value="industry_supported">Industry supported</option>
              <option value="pooled_fallback">Pooled fallback</option>
            </select>
          </div>
        </form>
      </SectionCard>

      <StatePanel
        loading={state.loading}
        error={state.error}
        empty={!state.loading && !state.error && items.length === 0}
        emptyMessage="No scored observations matched the current filters."
      />

      {!state.loading && !state.error && items.length > 0 && (
        <SectionCard
          subtitle={state.data.ranking_note}
        >
          <div className="overflow-x-auto">
            <table className="w-full min-w-[920px] border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-3 font-medium">Global Rank</th>
                  {hasFilter && <th className="py-2 pr-3 font-medium">Filtered #</th>}
                  <th className="py-2 pr-3 font-medium">Company</th>
                  <th className="py-2 pr-3 font-medium">FY</th>
                  <th className="py-2 pr-3 text-right font-medium">Tail Score</th>
                  <th className="py-2 pr-3 font-medium">Tie Group</th>
                  <th className="py-2 pr-3 font-medium">Reference</th>
                  <th className="py-2 pr-3 font-medium">IF / Agreement</th>
                  <th className="py-2 pr-3 font-medium">RidgePlus Cash</th>
                  <th className="py-2 font-medium">Primary Signal</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((row) => (
                  <tr key={row.id} className="hover:bg-slate-50">
                    <td className="py-2 pr-3 font-semibold tabular-nums">#{row.global_rank}</td>
                    {hasFilter && (
                      <td className="py-2 pr-3 tabular-nums text-slate-500">#{row.filtered_position}</td>
                    )}
                    <td className="py-2 pr-3">
                      <Link to={`/anomalies/${row.id}`} className="font-medium text-blue-700 hover:underline">
                        {row.symbol}
                      </Link>
                      <div className="max-w-[180px] truncate text-[11px] text-slate-500">{row.company_name}</div>
                    </td>
                    <td className="py-2 pr-3 tabular-nums">{formatFiscalYear(row.fy_end_year)}</td>
                    <td className="py-2 pr-3 text-right font-mono tabular-nums">{formatScore(row.Tail)}</td>
                    <td className="py-2 pr-3">
                      {row.is_tied ? (
                        <Badge tone="caution">Tie {row.tie_count} (from #{row.tie_start_rank})</Badge>
                      ) : (
                        <span className="text-slate-400">Unique</span>
                      )}
                    </td>
                    <td className="py-2 pr-3">
                      <Badge tone={row.peer_support_status === "industry_supported" ? "positive" : "caution"}>
                        {row.peer_support_status === "industry_supported" ? "Industry" : "Pooled"}
                      </Badge>
                    </td>
                    <td className="py-2 pr-3 tabular-nums">
                      #{row.if_rank} · <span className="text-slate-600">{formatStatusLabel(row.agreement_20)}</span>
                    </td>
                    <td className="py-2 pr-3">
                      {row.ridge_prediction_eligible ? (
                        <span className="text-slate-700">Rank #{row.ridge_weak_cash_rank}</span>
                      ) : (
                        <Badge tone="caution">Withheld</Badge>
                      )}
                    </td>
                    <td className="max-w-[260px] truncate py-2 text-slate-700">{row.headline_summary}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <PaginationBar
            pagination={state.data.pagination}
            onPageChange={(page) => setFilters((prev) => ({ ...prev, page }))}
          />
        </SectionCard>
      )}
    </div>
  );
}
