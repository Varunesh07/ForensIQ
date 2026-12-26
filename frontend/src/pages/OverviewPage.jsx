import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client.js";
import { Badge, MetricCard, PageHeader, SectionCard, StatePanel } from "../components/UI.jsx";
import {
  formatFiscalYear,
  formatInteger,
  formatScore,
  formatStatusLabel,
} from "../utils/format.js";

export default function OverviewPage() {
  const [state, setState] = useState({ loading: true, error: null, data: null });

  useEffect(() => {
    const controller = new AbortController();
    Promise.all([
      api.overview(controller.signal),
      api.overviewTrends(controller.signal),
      api.anomalies({ budget: 10, page: 1, page_size: 10 }, controller.signal),
      api.metadata(controller.signal),
    ])
      .then(([overview, trends, topAnomalies, metadata]) => {
        setState({ loading: false, error: null, data: { overview, trends, topAnomalies, metadata } });
      })
      .catch((err) => {
        if (err?.name === "AbortError") return;
        setState({ loading: false, error: err, data: null });
      });
    return () => controller.abort();
  }, []);

  if (state.loading || state.error) {
    return (
      <>
        <PageHeader title="Financial Overview" subtitle="Historical standalone anomaly screening snapshot" />
        <StatePanel loading={state.loading} error={state.error} />
      </>
    );
  }

  const { overview, trends, topAnomalies, metadata } = state.data;
  const pop = overview.populations;
  const alerts = overview.alerts;
  const models = overview.models;
  const ev = overview.evidence_coverage;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Financial Overview"
        subtitle={`Offline snapshot · ${formatFiscalYear(pop.first_fy)}–${formatFiscalYear(pop.last_fy)} · Reporting basis: ${overview.reporting_basis} · Dataset: ${overview.versions.dataset_version}`}
        actions={
          <Link
            to="/anomalies"
            className="rounded-md bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700"
          >
            Open Investigation Queue
          </Link>
        }
      />

      {/* 4 Primary Metric Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Companies"
          value={formatInteger(pop.companies)}
          detail={`${formatInteger(pop.core_eligible_companies)} with core-eligible rows`}
        />
        <MetricCard
          label="Financial Observations"
          value={formatInteger(pop.extended_observations)}
          detail={`${formatInteger(pop.reference_only_observations)} FY2018–22 reference only`}
        />
        <MetricCard
          label="Scored Observations"
          value={formatInteger(pop.scored_observations)}
          detail={`${formatInteger(pop.validation_fy2023_observations)} FY2023 · ${formatInteger(pop.historical_test_fy2024_26_observations)} FY2024–26`}
        />
        <MetricCard
          label="Quality Withheld"
          value={formatInteger(pop.quality_withheld_observations)}
          detail="Separate review queue (unranked)"
        />
      </div>

      {/* Top Investigation Candidates */}
      <SectionCard
        title="Top Investigation Candidates (Primary Empirical Tail Queue)"
        subtitle="Frozen FY2018–22 reference · Higher tail score indicates greater rarity on the approved direction, not fraud probability."
        actions={
          <Link to="/anomalies" className="text-xs font-medium text-blue-600 hover:underline">
            View all {formatInteger(pop.scored_observations)} →
          </Link>
        }
      >
        <div className="overflow-x-auto">
          <table className="w-full min-w-[780px] border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500">
                <th className="py-2 pr-3 font-medium">Global Rank</th>
                <th className="py-2 pr-3 font-medium">Company</th>
                <th className="py-2 pr-3 font-medium">FY</th>
                <th className="py-2 pr-3 font-medium text-right">Tail Score</th>
                <th className="py-2 pr-3 font-medium">Tie Group</th>
                <th className="py-2 pr-3 font-medium">IF Rank / Top-20</th>
                <th className="py-2 pr-3 font-medium">Primary Signal</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {topAnomalies.items.map((row) => (
                <tr key={row.id} className="hover:bg-slate-50">
                  <td className="py-2 pr-3 font-medium tabular-nums">#{row.global_rank}</td>
                  <td className="py-2 pr-3">
                    <Link to={`/anomalies/${row.id}`} className="font-medium text-blue-700 hover:underline">
                      {row.symbol}
                    </Link>
                    <div className="max-w-[200px] truncate text-[11px] text-slate-500">{row.company_name}</div>
                  </td>
                  <td className="py-2 pr-3 tabular-nums">{formatFiscalYear(row.fy_end_year)}</td>
                  <td className="py-2 pr-3 text-right font-mono tabular-nums">{formatScore(row.Tail)}</td>
                  <td className="py-2 pr-3">
                    {row.is_tied ? (
                      <Badge tone="caution">Tie ({row.tie_count})</Badge>
                    ) : (
                      <span className="text-slate-400">Unique</span>
                    )}
                  </td>
                  <td className="py-2 pr-3 tabular-nums">
                    #{row.if_rank} · <span className="text-slate-600">{formatStatusLabel(row.agreement_20)}</span>
                  </td>
                  <td className="max-w-[300px] truncate py-2 pr-3 text-slate-700">{row.headline_summary}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SectionCard>

      {/* Alert Category Summary + Statistical & ML Coverage */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <SectionCard
          title="Financial Alert Category Summary"
          subtitle={`${formatInteger(alerts.totals.alert_records)} alert records across ${formatInteger(alerts.totals.distinct_observations)} observations and ${formatInteger(alerts.totals.distinct_companies)} companies. Alert records are one-to-many per observation.`}
        >
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-3 font-medium">Category</th>
                  <th className="py-2 pr-3 font-medium">Role</th>
                  <th className="py-2 pr-3 text-right font-medium">Alert Records</th>
                  <th className="py-2 pr-3 text-right font-medium">Observations</th>
                  <th className="py-2 text-right font-medium">Companies</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {alerts.by_category.map((cat) => (
                  <tr key={cat.alert_category} className="hover:bg-slate-50">
                    <td className="py-2 pr-3 font-medium text-slate-800">{cat.alert_category}</td>
                    <td className="py-2 pr-3 text-slate-500">{cat.alert_role}</td>
                    <td className="py-2 pr-3 text-right tabular-nums">{formatInteger(cat.alert_records)}</td>
                    <td className="py-2 pr-3 text-right tabular-nums">{formatInteger(cat.distinct_observations)}</td>
                    <td className="py-2 text-right tabular-nums">{formatInteger(cat.distinct_companies)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SectionCard>

        <SectionCard
          title="Statistical, ML & Provenance Coverage"
          subtitle="Read-only analytical diagnostics and evidence availability"
        >
          <table className="w-full border-collapse text-left text-xs">
            <tbody className="divide-y divide-slate-100">
              <tr>
                <td className="py-2 text-slate-600">Scored observations with ≥1 alert</td>
                <td className="py-2 text-right font-medium tabular-nums">
                  {formatInteger(pop.scored_with_at_least_one_alert)} / {formatInteger(pop.scored_observations)}
                </td>
              </tr>
              <tr>
                <td className="py-2 text-slate-600">Tied primary empirical tail observations</td>
                <td className="py-2 text-right font-medium tabular-nums">
                  {formatInteger(overview.ties.tied_observations)} (max tie group {overview.ties.max_tie_count})
                </td>
              </tr>
              <tr>
                <td className="py-2 text-slate-600">Industry-supported vs. pooled fallback</td>
                <td className="py-2 text-right font-medium tabular-nums">
                  {formatInteger(pop.industry_supported_observations)} industry · {formatInteger(pop.pooled_fallback_observations)} pooled
                </td>
              </tr>
              <tr>
                <td className="py-2 text-slate-600">Isolation Forest scored (experimental)</td>
                <td className="py-2 text-right font-medium tabular-nums">{formatInteger(models.isolation_forest_scored)}</td>
              </tr>
              <tr>
                <td className="py-2 text-slate-600">RidgePlus conditional cash yield</td>
                <td className="py-2 text-right font-medium tabular-nums">
                  {formatInteger(models.ridge_supported_predictions)} supported · {formatInteger(models.ridge_unsupported_predictions)} withheld
                </td>
              </tr>
              <tr>
                <td className="py-2 text-slate-600">Working-capital gated (TR / Inv / Both / Core)</td>
                <td className="py-2 text-right font-medium tabular-nums">
                  {pop.receivables_gap_eligible} / {pop.inventory_gap_eligible} / {pop.both_wc_gaps_eligible} / {pop.both_wc_gaps_core_eligible}
                </td>
              </tr>
              <tr>
                <td className="py-2 text-slate-600">Provenance links with source document</td>
                <td className="py-2 text-right font-medium tabular-nums">
                  {formatInteger(ev.document_linked_links)} / {formatInteger(ev.total_links)} ({formatInteger(ev.unlinked_links)} unlinked)
                </td>
              </tr>
              <tr>
                <td className="py-2 text-slate-600">Archived historical research cases</td>
                <td className="py-2 text-right font-medium tabular-nums">
                  {formatInteger(overview.historical_cases.total_cases)} ({formatInteger(overview.historical_cases.in_panel_cases)} in panel)
                </td>
              </tr>
            </tbody>
          </table>
        </SectionCard>
      </div>

      {/* Fiscal-Year Coverage Table */}
      <SectionCard
        title="Fiscal-Year Coverage"
        subtitle="Historical standalone panel composition by fiscal year (FY2018–FY2022 form the frozen reference)"
      >
        <div className="overflow-x-auto">
          <table className="w-full min-w-[680px] border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500">
                <th className="py-2 pr-3 font-medium">Fiscal Year</th>
                <th className="py-2 pr-3 text-right font-medium">Total Obs</th>
                <th className="py-2 pr-3 text-right font-medium">Companies</th>
                <th className="py-2 pr-3 text-right font-medium">Reference Only</th>
                <th className="py-2 pr-3 text-right font-medium">Scored</th>
                <th className="py-2 pr-3 text-right font-medium">Withheld</th>
                <th className="py-2 pr-3 text-right font-medium">Alert Records</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {trends.years.map((y) => (
                <tr key={y.fy_end_year} className="hover:bg-slate-50">
                  <td className="py-1.5 pr-3 font-medium tabular-nums">{formatFiscalYear(y.fy_end_year)}</td>
                  <td className="py-1.5 pr-3 text-right tabular-nums">{formatInteger(y.total_observations)}</td>
                  <td className="py-1.5 pr-3 text-right tabular-nums">{formatInteger(y.companies)}</td>
                  <td className="py-1.5 pr-3 text-right tabular-nums">{formatInteger(y.reference_only)}</td>
                  <td className="py-1.5 pr-3 text-right tabular-nums">{formatInteger(y.scored_candidates)}</td>
                  <td className="py-1.5 pr-3 text-right tabular-nums">{formatInteger(y.quality_withheld)}</td>
                  <td className="py-1.5 pr-3 text-right tabular-nums">{formatInteger(y.alert_records)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SectionCard>

      {/* Limitations */}
      <SectionCard title="Key Dataset & Analytical Limitations">
        <ul className="list-disc space-y-1 pl-5 text-xs text-slate-700">
          {metadata.limitations.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </SectionCard>
    </div>
  );
}
