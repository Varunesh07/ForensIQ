import { useEffect, useState } from "react";
import { api } from "../api/client.js";
import { ModelComparisonChart } from "../components/Charts.jsx";
import { Badge, PageHeader, PaginationBar, SectionCard, StatePanel } from "../components/UI.jsx";
import {
  CASE_OUTCOMES,
  formatFiscalYear,
  formatInteger,
  formatScore,
  formatStatusLabel,
} from "../utils/format.js";

const EXP_METRICS = [
  { key: "ap", label: "Average Precision (AP)" },
  { key: "auc", label: "ROC-AUC" },
  { key: "f1", label: "F1 Score" },
  { key: "r20", label: "Recall @ 20" },
  { key: "r50", label: "Recall @ 50" },
];

export default function ResearchPage() {
  const [summaryState, setSummaryState] = useState({ loading: true, error: null, summary: null, models: null, limits: null });
  const [expFilters, setExpFilters] = useState({ design: "time", config: "F1", part: "test", metric: "ap", page: 1, page_size: 25 });
  const [expState, setExpState] = useState({ loading: true, error: null, data: null });
  const [caseFilters, setCaseFilters] = useState({ symbol: "", outcome_category: "", in_panel_only: false, page: 1, page_size: 27 });
  const [caseState, setCaseState] = useState({ loading: true, error: null, data: null });
  const [selectedCase, setSelectedCase] = useState(null);

  useEffect(() => {
    const controller = new AbortController();
    Promise.all([
      api.researchSummary(controller.signal),
      api.researchModels({}, controller.signal),
      api.researchLimitations(controller.signal),
    ])
      .then(([summary, models, limits]) => {
        setSummaryState({ loading: false, error: null, summary, models, limits });
      })
      .catch((err) => {
        if (err?.name === "AbortError") return;
        setSummaryState({ loading: false, error: err, summary: null, models: null, limits: null });
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setExpState((p) => ({ ...p, loading: true, error: null }));
    api
      .researchExperiments(
        {
          design: expFilters.design,
          config: expFilters.config,
          part: expFilters.part,
          page: expFilters.page,
          page_size: expFilters.page_size,
        },
        controller.signal
      )
      .then((data) => setExpState({ loading: false, error: null, data }))
      .catch((err) => {
        if (err?.name === "AbortError") return;
        setExpState({ loading: false, error: err, data: null });
      });
    return () => controller.abort();
  }, [expFilters.design, expFilters.config, expFilters.part, expFilters.page, expFilters.page_size]);

  useEffect(() => {
    const controller = new AbortController();
    setCaseState((p) => ({ ...p, loading: true, error: null }));
    api
      .cases(
        {
          symbol: caseFilters.symbol,
          outcome_category: caseFilters.outcome_category,
          in_panel_only: caseFilters.in_panel_only ? "true" : "",
          page: caseFilters.page,
          page_size: caseFilters.page_size,
        },
        controller.signal
      )
      .then((data) => setCaseState({ loading: false, error: null, data }))
      .catch((err) => {
        if (err?.name === "AbortError") return;
        setCaseState({ loading: false, error: err, data: null });
      });
    return () => controller.abort();
  }, [caseFilters]);

  const { summary, models, limits } = summaryState;
  const metricInfo = EXP_METRICS.find((m) => m.key === expFilters.metric) || EXP_METRICS[0];
  const expItems = expState.data?.items || [];
  const caseItems = caseState.data?.items || [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Research, Evaluation & Historical Cases"
        subtitle="Archived feasibility experiments, retrospective conditional cash evaluation, model roles, limitations, and historical case library."
      />

      <div className="rounded-md border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
        <strong>Important disclaimer:</strong> Synthetic anomaly-detection metrics reflect archived controlled injection
        experiments only. They are <strong>not</strong> real-world fraud detection accuracy; confirmed fraud labels
        were not used.
      </div>

      <StatePanel loading={summaryState.loading} error={summaryState.error} />

      {summary && (
        <>
          {/* Dataset & Split Methodology */}
          <SectionCard title="Dataset & Split Methodology">
            <div className="grid grid-cols-1 gap-4 text-xs sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <div className="text-slate-500">Frozen Reference</div>
                <div className="mt-0.5 font-medium text-slate-900">{summary.split_methodology.reference_period}</div>
              </div>
              <div>
                <div className="text-slate-500">Validation Partition</div>
                <div className="mt-0.5 font-medium text-slate-900">{summary.split_methodology.validation_period}</div>
              </div>
              <div>
                <div className="text-slate-500">Historical Test Partition</div>
                <div className="mt-0.5 font-medium text-slate-900">{summary.split_methodology.historical_test_period}</div>
              </div>
              <div>
                <div className="text-slate-500">Point-in-Time Filing Dates</div>
                <div className="mt-0.5 font-medium text-slate-900">
                  {summary.split_methodology.point_in_time_claim ? "Claimed" : "Not established (retrospective)"}
                </div>
              </div>
            </div>
          </SectionCard>

          {/* Cash Flow Regression (Application Retrospective) */}
          <SectionCard
            title="Cash Flow Regression — Application Retrospective Evaluation"
            subtitle="RidgePlus vs. training median baseline on the common in-support cohorts (cash-yield fractions)"
          >
            <div className="overflow-x-auto">
              <table className="w-full min-w-[640px] border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500">
                    <th className="py-2 pr-3 font-medium">Partition</th>
                    <th className="py-2 pr-3 font-medium">Model</th>
                    <th className="py-2 pr-3 text-right font-medium">Obs (n)</th>
                    <th className="py-2 pr-3 text-right font-medium">MAE</th>
                    <th className="py-2 pr-3 text-right font-medium">RMSE</th>
                    <th className="py-2 text-right font-medium">R²</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {summary.application_cash_evaluation.map((row) => (
                    <tr key={`${row.partition}_${row.model}`}>
                      <td className="py-1.5 pr-3 font-medium text-slate-800">{row.partition}</td>
                      <td className="py-1.5 pr-3">{row.model}</td>
                      <td className="py-1.5 pr-3 text-right tabular-nums">{formatInteger(row.observations)}</td>
                      <td className="py-1.5 pr-3 text-right font-mono tabular-nums">{formatScore(row.mae, 5)}</td>
                      <td className="py-1.5 pr-3 text-right font-mono tabular-nums">{formatScore(row.rmse, 5)}</td>
                      <td className="py-1.5 text-right font-mono tabular-nums">{formatScore(row.r2, 5)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </SectionCard>
        </>
      )}

      {/* Configurable Synthetic Model Comparison Chart + Table */}
      <SectionCard
        title="Statistical & ML Model Comparison (Archived Synthetic Injection Experiments)"
        subtitle="Do not compare metrics across different designs, feature configs, or partitions."
        actions={
          <div className="flex flex-wrap gap-2">
            <select
              aria-label="Evaluation design"
              value={expFilters.design}
              onChange={(e) => setExpFilters((p) => ({ ...p, design: e.target.value, page: 1 }))}
              className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
            >
              <option value="time">Design: time</option>
              <option value="firm">Design: firm</option>
            </select>
            <select
              aria-label="Feature configuration"
              value={expFilters.config}
              onChange={(e) => setExpFilters((p) => ({ ...p, config: e.target.value, page: 1 }))}
              className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
            >
              {["F1", "F0", "F2", "F3", "F4", "F5", "F6"].map((c) => (
                <option key={c} value={c}>
                  Config: {c}
                </option>
              ))}
            </select>
            <select
              aria-label="Evaluation partition"
              value={expFilters.part}
              onChange={(e) => setExpFilters((p) => ({ ...p, part: e.target.value, page: 1 }))}
              className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
            >
              <option value="test">Part: test</option>
              <option value="valid">Part: valid</option>
            </select>
            <select
              aria-label="Comparison metric"
              value={expFilters.metric}
              onChange={(e) => setExpFilters((p) => ({ ...p, metric: e.target.value }))}
              className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
            >
              {EXP_METRICS.map((m) => (
                <option key={m.key} value={m.key}>
                  Metric: {m.label}
                </option>
              ))}
            </select>
          </div>
        }
      >
        <StatePanel
          loading={expState.loading}
          error={expState.error}
          empty={!expState.loading && !expState.error && expItems.length === 0}
          emptyMessage="No archived synthetic experiments matched this combination."
        />
        {!expState.loading && !expState.error && expItems.length > 0 && (
          <div className="space-y-4">
            <ModelComparisonChart items={expItems} metricKey={metricInfo.key} metricLabel={metricInfo.label} />
            <div className="overflow-x-auto">
              <table className="w-full min-w-[740px] border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500">
                    <th className="py-1.5 pr-3 font-medium">Model</th>
                    <th className="py-1.5 pr-3 font-medium">Family</th>
                    <th className="py-1.5 pr-3 text-right font-medium">AP</th>
                    <th className="py-1.5 pr-3 text-right font-medium">ROC-AUC</th>
                    <th className="py-1.5 pr-3 text-right font-medium">F1</th>
                    <th className="py-1.5 pr-3 text-right font-medium">Recall@20</th>
                    <th className="py-1.5 text-right font-medium">Recall@50</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {expItems.map((r) => (
                    <tr key={`${r.design}_${r.config}_${r.part}_${r.model}`}>
                      <td className="py-1.5 pr-3 font-medium text-slate-800">{r.model}</td>
                      <td className="py-1.5 pr-3 text-slate-600">{r.family}</td>
                      <td className="py-1.5 pr-3 text-right font-mono tabular-nums">{formatScore(r.ap)}</td>
                      <td className="py-1.5 pr-3 text-right font-mono tabular-nums">{formatScore(r.auc)}</td>
                      <td className="py-1.5 pr-3 text-right font-mono tabular-nums">{formatScore(r.f1)}</td>
                      <td className="py-1.5 pr-3 text-right font-mono tabular-nums">{formatScore(r.r20)}</td>
                      <td className="py-1.5 text-right font-mono tabular-nums">{formatScore(r.r50)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <PaginationBar
              pagination={expState.data.pagination}
              onPageChange={(page) => setExpFilters((p) => ({ ...p, page }))}
            />
          </div>
        )}
      </SectionCard>

      {/* Historical Case Library (27 authoritative records) */}
      <SectionCard
        title="Historical Case Library (Archived Research Findings)"
        subtitle="Authoritative Phase 0A.1 / 0C.3 case investigations and Astra ledger holds. These are archived research records (not new user investigations)."
      >
        <div className="mb-3 flex flex-wrap items-center gap-3 text-xs">
          <input
            type="text"
            value={caseFilters.symbol}
            onChange={(e) => setCaseFilters((p) => ({ ...p, symbol: e.target.value.trim().toUpperCase(), page: 1 }))}
            placeholder="Filter symbol (e.g. ITC)"
            className="rounded border border-slate-300 bg-white px-2.5 py-1 text-xs"
          />
          <select
            value={caseFilters.outcome_category}
            onChange={(e) => setCaseFilters((p) => ({ ...p, outcome_category: e.target.value, page: 1 }))}
            className="rounded border border-slate-300 bg-white px-2.5 py-1 text-xs"
          >
            <option value="">All outcomes</option>
            {CASE_OUTCOMES.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
          <label className="flex items-center gap-1.5 text-slate-700">
            <input
              type="checkbox"
              checked={caseFilters.in_panel_only}
              onChange={(e) => setCaseFilters((p) => ({ ...p, in_panel_only: e.target.checked, page: 1 }))}
            />
            In application panel only
          </label>
        </div>

        <StatePanel
          loading={caseState.loading}
          error={caseState.error}
          empty={!caseState.loading && !caseState.error && caseItems.length === 0}
          emptyMessage="No archived cases matched the filters."
        />

        {!caseState.loading && !caseState.error && caseItems.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[780px] border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-1.5 pr-3 font-medium">Case ID</th>
                  <th className="py-1.5 pr-3 font-medium">Issuer / FY</th>
                  <th className="py-1.5 pr-3 font-medium">Source Phase</th>
                  <th className="py-1.5 pr-3 font-medium">Outcome</th>
                  <th className="py-1.5 pr-3 font-medium">Panel</th>
                  <th className="py-1.5 font-medium">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {caseItems.map((c) => (
                  <tr key={c.case_id} className="hover:bg-slate-50">
                    <td className="py-1.5 pr-3 font-mono text-[11px] text-slate-700">{c.case_id}</td>
                    <td className="py-1.5 pr-3 font-medium text-slate-900">
                      {c.symbol} {formatFiscalYear(c.fy_end_year)}
                    </td>
                    <td className="py-1.5 pr-3 text-slate-600">{c.case_source_phase}</td>
                    <td className="py-1.5 pr-3">
                      <Badge
                        tone={
                          c.outcome_category === "source_or_scope_issue"
                            ? "caution"
                            : c.outcome_category === "inconclusive"
                            ? "neutral"
                            : "accent"
                        }
                      >
                        {formatStatusLabel(c.outcome_category)}
                      </Badge>
                    </td>
                    <td className="py-1.5 pr-3">
                      {c.in_application_panel ? (
                        <span className="text-slate-700">{formatStatusLabel(c.application_population_status)}</span>
                      ) : (
                        <span className="text-slate-400">Outside panel</span>
                      )}
                    </td>
                    <td className="py-1.5">
                      <button
                        type="button"
                        onClick={() => setSelectedCase(c)}
                        className="font-medium text-blue-700 hover:underline"
                      >
                        View
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {selectedCase && (
          <div className="mt-4 rounded-md border border-slate-300 bg-slate-50 p-4 text-xs">
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="font-semibold text-slate-900">
                  {selectedCase.case_id} — {selectedCase.company_name || selectedCase.symbol} ({formatFiscalYear(selectedCase.fy_end_year)})
                </div>
                <div className="mt-0.5 text-slate-500">
                  Outcome: {selectedCase.outcome_classification} · Archived research finding (not a new user investigation)
                </div>
              </div>
              <button
                type="button"
                onClick={() => setSelectedCase(null)}
                className="rounded border border-slate-300 bg-white px-2 py-1 text-[11px] text-slate-700"
              >
                Close
              </button>
            </div>
            <p className="mt-2 leading-relaxed text-slate-800">{selectedCase.finding_summary}</p>
            <p className="mt-2 text-slate-600">
              <strong>Limitations:</strong> {selectedCase.limitations}
            </p>
            {selectedCase.source_url && (
              <div className="mt-2">
                <a href={selectedCase.source_url} target="_blank" rel="noreferrer" className="text-blue-700 hover:underline">
                  Open archived source document{selectedCase.source_pages ? ` (pp. ${selectedCase.source_pages})` : ""}
                </a>
              </div>
            )}
          </div>
        )}
      </SectionCard>

      {/* Model Roles + Limitations + Deferred Features */}
      {models && limits && (
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
          <SectionCard title="Approved Model Roles" subtitle={models.note}>
            <div className="max-h-[360px] overflow-y-auto">
              <table className="w-full border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500">
                    <th className="py-1.5 pr-3 font-medium">Component</th>
                    <th className="py-1.5 pr-3 font-medium">Role</th>
                    <th className="py-1.5 font-medium">Decision</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {models.model_roles.map((r) => (
                    <tr key={r.component}>
                      <td className="py-1.5 pr-3 font-medium text-slate-800">{r.component}</td>
                      <td className="py-1.5 pr-3 text-slate-600">{r.role}</td>
                      <td className="py-1.5 text-slate-600">{r.decision}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </SectionCard>

          <SectionCard title="Deferred / Unsupported Features & Limitations">
            <div className="space-y-4">
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-500">
                      <th className="py-1 pr-3 font-medium">Feature</th>
                      <th className="py-1 pr-3 font-medium">Decision</th>
                      <th className="py-1 font-medium">Reason</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {limits.unsupported_features.map((f) => (
                      <tr key={f.feature}>
                        <td className="py-1 pr-3 font-medium text-slate-800">{f.feature}</td>
                        <td className="py-1 pr-3 text-slate-600">{f.decision}</td>
                        <td className="py-1 text-slate-600">{f.reason}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <ul className="list-disc space-y-1 pl-4 text-xs text-slate-700">
                {limits.remaining_limitations.map((l) => (
                  <li key={l.limitation}>
                    <strong>{l.limitation}:</strong> {l.consequence}
                  </li>
                ))}
              </ul>
            </div>
          </SectionCard>
        </div>
      )}
    </div>
  );
}
