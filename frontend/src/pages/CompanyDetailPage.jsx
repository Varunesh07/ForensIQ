import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client.js";
import { CompanyHistoryChart } from "../components/Charts.jsx";
import { Badge, MetricCard, PageHeader, SectionCard, StatePanel } from "../components/UI.jsx";
import {
  ALL_METRICS,
  CORE_METRICS,
  METRIC_MAP,
  formatFiscalYear,
  formatInteger,
  formatMetricValue,
  formatScore,
  formatStatusLabel,
  isFiniteNumber,
  metricLabel,
} from "../utils/format.js";

export default function CompanyDetailPage() {
  const { companyId } = useParams();
  const [selectedMetric, setSelectedMetric] = useState("sales_growth");
  const [selectedFy, setSelectedFy] = useState("");
  const [state, setState] = useState({ loading: true, error: null, data: null });

  useEffect(() => {
    const controller = new AbortController();
    setState({ loading: true, error: null, data: null });
    Promise.all([
      api.companyDetail(companyId, controller.signal),
      api.companyHistory(companyId, controller.signal),
      api.companyPeers(companyId, {}, controller.signal),
      api.companyObservations(companyId, { page: 1, page_size: 50 }, controller.signal),
    ])
      .then(([detail, history, peers, observations]) => {
        setState({ loading: false, error: null, data: { detail, history, peers, observations } });
      })
      .catch((err) => {
        if (err?.name === "AbortError") return;
        setState({ loading: false, error: err, data: null });
      });
    return () => controller.abort();
  }, [companyId]);

  if (state.loading || state.error) {
    return (
      <>
        <PageHeader title={`Company: ${companyId}`} />
        <StatePanel loading={state.loading} error={state.error} />
      </>
    );
  }

  const { detail, history, peers, observations } = state.data;
  const filteredPeers = selectedFy
    ? peers.comparisons.filter((c) => String(c.fy_end_year) === String(selectedFy))
    : peers.comparisons;
  const metricMeta = METRIC_MAP[selectedMetric];

  return (
    <div className="space-y-6">
      <PageHeader
        title={`${detail.company_name || detail.symbol} (${detail.symbol})`}
        subtitle={`Reporting basis: ${detail.basis} · Available fiscal years: ${detail.available_fiscal_years.map(formatFiscalYear).join(", ")} · No interpolation applied`}
        actions={
          <Link
            to="/companies"
            className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            ← Back to Companies
          </Link>
        }
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard label="Observations" value={formatInteger(detail.observation_count)} detail={`${formatInteger(detail.core_eligible_count)} core eligible`} />
        <MetricCard label="Scored / Withheld" value={`${detail.scored_count} / ${detail.quality_withheld_count}`} detail={`${detail.reference_only_count} FY2018–22 reference`} />
        <MetricCard
          label="Best Global Rank"
          value={detail.best_rank !== null ? `#${detail.best_rank}` : "Unranked"}
          detail="Fixed 617-row empirical tail queue"
        />
        <MetricCard
          label="Alert Records"
          value={formatInteger(detail.total_alert_records)}
          detail={detail.has_historical_case ? "Has archived research case" : "No archived case record"}
        />
      </div>

      {/* Single Configurable Historical Line Chart */}
      <SectionCard
        title="Financial History Chart"
        subtitle={metricMeta?.description || "Select a single metric. Missing fiscal years are left blank and never interpolated."}
        actions={
          <select
            aria-label="Select financial metric"
            value={selectedMetric}
            onChange={(e) => setSelectedMetric(e.target.value)}
            className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-800"
          >
            <optgroup label="Core Screening Ratios">
              {CORE_METRICS.map((m) => (
                <option key={m.key} value={m.key}>
                  {m.label} ({m.unit === "multiple" ? "x" : "%"})
                </option>
              ))}
            </optgroup>
            <optgroup label="Additional Ratios">
              {ALL_METRICS.slice(CORE_METRICS.length).map((m) => (
                <option key={m.key} value={m.key}>
                  {m.label} ({m.unit === "multiple" ? "x" : "%"})
                </option>
              ))}
            </optgroup>
          </select>
        }
      >
        <CompanyHistoryChart items={history.items} metricKey={selectedMetric} />
      </SectionCard>

      {/* Financial Ratio History Table */}
      <SectionCard
        title="Financial Ratio History"
        subtitle={history.units_note}
      >
        <div className="overflow-x-auto">
          <table className="w-full min-w-[820px] border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500">
                <th className="py-2 pr-3 font-medium">FY</th>
                <th className="py-2 pr-3 font-medium">Status</th>
                <th className="py-2 pr-3 text-right font-medium">Rev Growth</th>
                <th className="py-2 pr-3 text-right font-medium">Net Margin</th>
                <th className="py-2 pr-3 text-right font-medium">Asset Growth</th>
                <th className="py-2 pr-3 text-right font-medium">OCF / Assets</th>
                <th className="py-2 pr-3 text-right font-medium">Accruals</th>
                <th className="py-2 pr-3 text-right font-medium">Current Ratio</th>
                <th className="py-2 pr-3 text-right font-medium">Asset Turnover</th>
                <th className="py-2 font-medium">History</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {history.items.map((row) => (
                <tr key={row.id} className="hover:bg-slate-50">
                  <td className="py-2 pr-3 font-medium tabular-nums">
                    {row.population_status === "scored_candidate" ? (
                      <Link to={`/anomalies/${row.id}`} className="text-blue-700 hover:underline">
                        {formatFiscalYear(row.fy_end_year)}
                      </Link>
                    ) : (
                      formatFiscalYear(row.fy_end_year)
                    )}
                  </td>
                  <td className="py-2 pr-3">
                    <Badge
                      tone={
                        row.population_status === "scored_candidate"
                          ? "accent"
                          : row.population_status === "quality_withheld"
                          ? "caution"
                          : "neutral"
                      }
                    >
                      {formatStatusLabel(row.population_status)}
                    </Badge>
                  </td>
                  <td className="py-2 pr-3 text-right tabular-nums">{formatMetricValue("sales_growth", row.sales_growth)}</td>
                  <td className="py-2 pr-3 text-right tabular-nums">{formatMetricValue("net_margin", row.net_margin)}</td>
                  <td className="py-2 pr-3 text-right tabular-nums">{formatMetricValue("asset_growth", row.asset_growth)}</td>
                  <td className="py-2 pr-3 text-right tabular-nums">{formatMetricValue("ocf_assets", row.ocf_assets)}</td>
                  <td className="py-2 pr-3 text-right tabular-nums">{formatMetricValue("accruals", row.accruals)}</td>
                  <td className="py-2 pr-3 text-right tabular-nums">{formatMetricValue("current_ratio", row.current_ratio)}</td>
                  <td className="py-2 pr-3 text-right tabular-nums">{formatMetricValue("asset_turnover", row.asset_turnover)}</td>
                  <td className="py-2 text-slate-600">{formatStatusLabel(row.history_status)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SectionCard>

      {/* Observations & Eligibility Table */}
      <SectionCard
        title="Observation Eligibility & Scoring Status"
        subtitle="Click a scored observation to inspect statistical tail contributions, ML diagnostics, and evidence."
      >
        <div className="overflow-x-auto">
          <table className="w-full min-w-[740px] border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500">
                <th className="py-2 pr-3 font-medium">Observation</th>
                <th className="py-2 pr-3 font-medium">Partition</th>
                <th className="py-2 pr-3 font-medium">Status</th>
                <th className="py-2 pr-3 text-right font-medium">Global Rank</th>
                <th className="py-2 pr-3 text-right font-medium">Tail Score</th>
                <th className="py-2 pr-3 text-right font-medium">IF Rank</th>
                <th className="py-2 pr-3 font-medium">Peer Support</th>
                <th className="py-2 font-medium text-right">Alerts</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {observations.items.map((obs) => (
                <tr key={obs.id} className="hover:bg-slate-50">
                  <td className="py-2 pr-3 font-medium">
                    {obs.population_status === "scored_candidate" ? (
                      <Link to={`/anomalies/${obs.id}`} className="text-blue-700 hover:underline">
                        {obs.id}
                      </Link>
                    ) : (
                      <span className="text-slate-700">{obs.id}</span>
                    )}
                  </td>
                  <td className="py-2 pr-3 text-slate-600">{formatStatusLabel(obs.partition)}</td>
                  <td className="py-2 pr-3 text-slate-700">{formatStatusLabel(obs.population_status)}</td>
                  <td className="py-2 pr-3 text-right tabular-nums">
                    {obs.rank !== null ? `#${obs.rank}` : <span className="text-slate-400">Unranked</span>}
                  </td>
                  <td className="py-2 pr-3 text-right font-mono tabular-nums">{formatScore(obs.Tail)}</td>
                  <td className="py-2 pr-3 text-right tabular-nums">
                    {obs.if_rank !== null ? `#${obs.if_rank}` : <span className="text-slate-400">—</span>}
                  </td>
                  <td className="py-2 pr-3">
                    {obs.peer_support_status === "industry_supported" ? (
                      <Badge tone="positive">Industry supported</Badge>
                    ) : obs.peer_support_status === "pooled_fallback" ? (
                      <Badge tone="caution">Pooled fallback</Badge>
                    ) : (
                      <span className="text-slate-400">Not scored</span>
                    )}
                  </td>
                  <td className="py-2 text-right tabular-nums">{obs.alert_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SectionCard>

      {/* Peer / Reference Comparison Table */}
      <SectionCard
        title="Peer / Reference Comparison"
        subtitle={`${peers.limitation} Minimum industry support: ${peers.minimum_industry_support.observations} observations and ${peers.minimum_industry_support.companies} companies.`}
        actions={
          <select
            aria-label="Filter peer comparisons by fiscal year"
            value={selectedFy}
            onChange={(e) => setSelectedFy(e.target.value)}
            className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-800"
          >
            <option value="">All scored years</option>
            {[...new Set(peers.comparisons.map((c) => c.fy_end_year))].map((fy) => (
              <option key={fy} value={fy}>
                FY{fy}
              </option>
            ))}
          </select>
        }
      >
        {filteredPeers.length === 0 ? (
          <div className="py-4 text-xs text-slate-500">
            No scored observations available for peer/reference comparison. Reference-only and quality-withheld years are excluded.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-3 font-medium">FY</th>
                  <th className="py-2 pr-3 font-medium">Feature</th>
                  <th className="py-2 pr-3 text-right font-medium">Observed</th>
                  <th className="py-2 pr-3 font-medium">Reference Type</th>
                  <th className="py-2 pr-3 text-right font-medium">Ref Median</th>
                  <th className="py-2 pr-3 text-right font-medium">Q25–Q75</th>
                  <th className="py-2 pr-3 text-right font-medium">Percentile</th>
                  <th className="py-2 text-right font-medium">Support (Obs / Firms)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredPeers.map((c) => (
                  <tr key={`${c.id}_${c.feature}`} className="hover:bg-slate-50">
                    <td className="py-1.5 pr-3 tabular-nums">{formatFiscalYear(c.fy_end_year)}</td>
                    <td className="py-1.5 pr-3 font-medium text-slate-800">{metricLabel(c.feature)}</td>
                    <td className="py-1.5 pr-3 text-right tabular-nums">{formatMetricValue(c.feature, c.value)}</td>
                    <td className="py-1.5 pr-3">
                      <Badge tone={c.reference_population_type === "industry_supported" ? "positive" : "caution"}>
                        {formatStatusLabel(c.reference_population_type)}
                      </Badge>
                    </td>
                    <td className="py-1.5 pr-3 text-right tabular-nums">{formatMetricValue(c.feature, c.peer_median)}</td>
                    <td className="py-1.5 pr-3 text-right tabular-nums text-slate-600">
                      {formatMetricValue(c.feature, c.peer_q25)} to {formatMetricValue(c.feature, c.peer_q75)}
                    </td>
                    <td className="py-1.5 pr-3 text-right tabular-nums">
                      {isFiniteNumber(c.peer_mid_percentile) ? `${(c.peer_mid_percentile * 100).toFixed(1)}th` : "Unavailable"}
                    </td>
                    <td className="py-1.5 text-right tabular-nums text-slate-600">
                      {c.peer_reference_n} / {c.peer_reference_companies}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </SectionCard>
    </div>
  );
}
