import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client.js";
import { Badge, PageHeader, PaginationBar, SectionCard, StatePanel } from "../components/UI.jsx";
import { formatFiscalYear, formatInteger } from "../utils/format.js";

const FISCAL_YEARS = [2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026];

export default function CompaniesPage() {
  const [searchInput, setSearchInput] = useState("");
  const [filters, setFilters] = useState({
    search: "",
    fy_end_year: "",
    population_status: "",
    sort_by: "symbol",
    sort_dir: "asc",
    page: 1,
    page_size: 20,
  });
  const [state, setState] = useState({ loading: true, error: null, data: null });

  useEffect(() => {
    const controller = new AbortController();
    setState((prev) => ({ ...prev, loading: true, error: null }));
    api
      .companies(filters, controller.signal)
      .then((data) => setState({ loading: false, error: null, data }))
      .catch((err) => {
        if (err?.name === "AbortError") return;
        setState({ loading: false, error: err, data: null });
      });
    return () => controller.abort();
  }, [filters]);

  function handleSearchSubmit(e) {
    e.preventDefault();
    setFilters((prev) => ({ ...prev, search: searchInput.trim(), page: 1 }));
  }

  function updateFilter(key, value) {
    setFilters((prev) => ({ ...prev, [key]: value, page: 1 }));
  }

  const items = state.data?.items || [];

  return (
    <div className="space-y-5">
      <PageHeader
        title="Company Explorer"
        subtitle="Standalone non-financial issuers in the pinned historical snapshot (restricted industry assignments omitted)"
      />

      <SectionCard>
        <form onSubmit={handleSearchSubmit} className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div className="lg:col-span-2">
            <label htmlFor="company-search" className="mb-1 block text-xs font-medium text-slate-600">
              Search symbol or company name
            </label>
            <div className="flex gap-2">
              <input
                id="company-search"
                type="text"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="e.g. E2E, ITC, Biocon..."
                className="w-full rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
              />
              <button
                type="submit"
                className="rounded-md bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700"
              >
                Search
              </button>
            </div>
          </div>

          <div>
            <label htmlFor="co-fy" className="mb-1 block text-xs font-medium text-slate-600">
              Fiscal Year
            </label>
            <select
              id="co-fy"
              value={filters.fy_end_year}
              onChange={(e) => updateFilter("fy_end_year", e.target.value)}
              className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-sm text-slate-900"
            >
              <option value="">All years</option>
              {FISCAL_YEARS.map((fy) => (
                <option key={fy} value={fy}>
                  FY{fy}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="co-status" className="mb-1 block text-xs font-medium text-slate-600">
              Observation Status
            </label>
            <select
              id="co-status"
              value={filters.population_status}
              onChange={(e) => updateFilter("population_status", e.target.value)}
              className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-sm text-slate-900"
            >
              <option value="">All statuses</option>
              <option value="scored_candidate">Scored candidate</option>
              <option value="reference_only">Reference only</option>
              <option value="quality_withheld">Quality withheld</option>
            </select>
          </div>

          <div>
            <label htmlFor="co-sort" className="mb-1 block text-xs font-medium text-slate-600">
              Sort By
            </label>
            <select
              id="co-sort"
              value={`${filters.sort_by}:${filters.sort_dir}`}
              onChange={(e) => {
                const [sort_by, sort_dir] = e.target.value.split(":");
                setFilters((prev) => ({ ...prev, sort_by, sort_dir, page: 1 }));
              }}
              className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-sm text-slate-900"
            >
              <option value="symbol:asc">Symbol (A–Z)</option>
              <option value="company_name:asc">Company name (A–Z)</option>
              <option value="best_rank:asc">Best global rank</option>
              <option value="observation_count:desc">Most observations</option>
              <option value="last_fy:desc">Latest fiscal year</option>
            </select>
          </div>
        </form>
      </SectionCard>

      <StatePanel
        loading={state.loading}
        error={state.error}
        empty={!state.loading && !state.error && items.length === 0}
        emptyMessage="No companies matched the current filters."
      />

      {!state.loading && !state.error && items.length > 0 && (
        <SectionCard>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-3 font-medium">Symbol</th>
                  <th className="py-2 pr-3 font-medium">Company Name</th>
                  <th className="py-2 pr-3 font-medium">Fiscal Span</th>
                  <th className="py-2 pr-3 text-right font-medium">Obs</th>
                  <th className="py-2 pr-3 text-right font-medium">Scored</th>
                  <th className="py-2 pr-3 text-right font-medium">Withheld</th>
                  <th className="py-2 pr-3 text-right font-medium">Best Global Rank</th>
                  <th className="py-2 font-medium">Case Archive</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((co) => (
                  <tr key={co.symbol} className="hover:bg-slate-50">
                    <td className="py-2 pr-3 font-medium">
                      <Link to={`/companies/${co.symbol}`} className="text-blue-700 hover:underline">
                        {co.symbol}
                      </Link>
                    </td>
                    <td className="py-2 pr-3 text-slate-800">{co.company_name || "Unavailable"}</td>
                    <td className="py-2 pr-3 tabular-nums text-slate-600">
                      {formatFiscalYear(co.first_fy)}–{formatFiscalYear(co.last_fy)}
                    </td>
                    <td className="py-2 pr-3 text-right tabular-nums">{formatInteger(co.observation_count)}</td>
                    <td className="py-2 pr-3 text-right tabular-nums">{formatInteger(co.scored_count)}</td>
                    <td className="py-2 pr-3 text-right tabular-nums">{formatInteger(co.quality_withheld_count)}</td>
                    <td className="py-2 pr-3 text-right tabular-nums">
                      {co.best_rank !== null ? `#${co.best_rank}` : <span className="text-slate-400">Unranked</span>}
                    </td>
                    <td className="py-2">
                      {co.has_historical_case ? (
                        <Badge tone="accent">Archived case</Badge>
                      ) : (
                        <span className="text-slate-400">—</span>
                      )}
                    </td>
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
