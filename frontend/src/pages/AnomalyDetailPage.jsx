import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client.js";
import { RidgeCashComparisonChart } from "../components/Charts.jsx";
import { Badge, PageHeader, SectionCard, StatePanel } from "../components/UI.jsx";
import {
  formatCrore,
  formatFiscalYear,
  formatFractionPct,
  formatMetricValue,
  formatPercentagePoints,
  formatScore,
  formatSignedNumber,
  formatStatusLabel,
  metricLabel,
} from "../utils/format.js";

export default function AnomalyDetailPage() {
  const { observationId } = useParams();
  const [statTab, setStatTab] = useState("tail");
  const [invStatus, setInvStatus] = useState({ busy: false, message: null, error: null });
  const [state, setState] = useState({ loading: true, error: null, data: null });

  useEffect(() => {
    const controller = new AbortController();
    setState({ loading: true, error: null, data: null });
    setInvStatus({ busy: false, message: null, error: null });
    Promise.all([
      api.anomalyDetail(observationId, controller.signal),
      api.anomalyModels(observationId, controller.signal),
      api.anomalyQuestions(observationId, controller.signal),
      api.observationEvidence(observationId, { page: 1, page_size: 20 }, controller.signal),
    ])
      .then(([detail, models, questions, evidence]) => {
        setState({ loading: false, error: null, data: { detail, models, questions, evidence } });
      })
      .catch((err) => {
        if (err?.name === "AbortError") return;
        setState({ loading: false, error: err, data: null });
      });
    return () => controller.abort();
  }, [observationId]);

  async function handleStartInvestigation() {
    setInvStatus({ busy: true, message: null, error: null });
    try {
      const created = await api.createInvestigation({
        observation_id: observationId,
        investigation_type: "financial_anomaly",
        title: `Review ${observationId}`,
      });
      setInvStatus({
        busy: false,
        message: `Investigation ${created.investigation_id} created (status: ${created.review_status}).`,
        error: null,
      });
    } catch (err) {
      setInvStatus({
        busy: false,
        message: null,
        error: err.status === 409 ? "An active investigation already exists for this observation." : err.message,
      });
    }
  }

  if (state.loading || state.error) {
    return (
      <>
        <PageHeader title={`Observation: ${observationId}`} />
        <StatePanel loading={state.loading} error={state.error} />
      </>
    );
  }

  const { detail, models, questions, evidence } = state.data;
  const ifSummary = models.isolation_forest?.summary;
  const ifDiag = models.isolation_forest?.median_replacement_diagnostics || [];
  const ridge = models.ridge_cash?.summary;
  const hist = detail.historical_context;

  return (
    <div className="space-y-6">
      <PageHeader
        title={`${detail.company_name || detail.symbol} (${detail.id})`}
        subtitle={`${formatFiscalYear(detail.fy_end_year)} · Reporting basis: ${detail.basis} · Global rank #${detail.rank} · Dataset: ${detail.dataset_version}`}
        actions={
          <>
            <Link
              to={`/companies/${detail.symbol}`}
              className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              Company History
            </Link>
            <button
              type="button"
              disabled={invStatus.busy}
              onClick={handleStartInvestigation}
              className="rounded-md bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {invStatus.busy ? "Creating..." : "Start Investigation"}
            </button>
          </>
        }
      />

      {invStatus.message && (
        <div className="rounded-md border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs text-emerald-800">
          {invStatus.message} Workspace UI will be added in Phase 3B.
        </div>
      )}
      {invStatus.error && (
        <div className="rounded-md border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-800">
          {invStatus.error}
        </div>
      )}

      {/* 1. Financial Summary */}
      <SectionCard
        title="Financial Summary"
        subtitle={detail.tie_policy_note}
      >
        <div className="grid grid-cols-2 gap-4 text-xs sm:grid-cols-3 lg:grid-cols-6">
          <div>
            <div className="text-slate-500">Global Rank</div>
            <div className="mt-0.5 text-lg font-semibold tabular-nums">#{detail.rank}</div>
          </div>
          <div>
            <div className="text-slate-500">Empirical Tail Score</div>
            <div className="mt-0.5 font-mono text-lg font-semibold tabular-nums">{formatScore(detail.Tail)}</div>
          </div>
          <div>
            <div className="text-slate-500">Tie Group</div>
            <div className="mt-0.5 font-medium">
              {detail.is_tied ? `${detail.tie_count} tied (from #${detail.tie_start_rank})` : "Unique"}
            </div>
          </div>
          <div>
            <div className="text-slate-500">Peer Reference</div>
            <div className="mt-0.5">
              <Badge tone={detail.peer_support_status === "industry_supported" ? "positive" : "caution"}>
                {formatStatusLabel(detail.peer_support_status)}
              </Badge>
            </div>
          </div>
          <div>
            <div className="text-slate-500">Fiscal Period</div>
            <div className="mt-0.5 font-medium tabular-nums">{formatFiscalYear(detail.fy_end_year)}</div>
          </div>
          <div>
            <div className="text-slate-500">Reporting Basis</div>
            <div className="mt-0.5 font-medium capitalize">{detail.basis}</div>
          </div>
        </div>
        <div className="mt-4 rounded border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-700">
          <span className="font-medium">Primary drivers:</span> {detail.headline_summary}
          <div className="mt-1 text-slate-500">{detail.tie_explanation}</div>
        </div>
      </SectionCard>

      {/* 2. Plain-Language Interpretation */}
      <SectionCard
        title="Plain-Language Interpretation (Backend-Generated)"
        subtitle="Deterministic explanations from validated statistical, model, and historical outputs"
      >
        {detail.alerts.length === 0 ? (
          <div className="text-xs text-slate-500">
            No directional alert categories were triggered for this observation. Review statistical and model context below.
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {detail.alerts.map((alert) => (
              <div key={alert.explanation_id} className="py-3 first:pt-0 last:pb-0">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={alert.queue_type === "secondary_ml_diagnostic" ? "accent" : "neutral"}>
                    {alert.alert_category}
                  </Badge>
                  <span className="text-xs font-semibold text-slate-900">{alert.headline}</span>
                </div>
                <p className="mt-1 text-xs leading-relaxed text-slate-700">{alert.financial_interpretation}</p>
                <div className="mt-1 text-[11px] text-slate-500">
                  Method: {alert.applicable_method} · Trigger: <code className="font-mono">{alert.trigger_rule}</code>
                </div>
              </div>
            ))}
          </div>
        )}
      </SectionCard>

      {/* 3. Detailed Statistical Analysis */}
      <SectionCard
        title="Detailed Statistical Analysis"
        subtitle="Comparison against frozen FY2018–22 pooled reference and peer/fallback cohort"
        actions={
          <div className="flex gap-1">
            {[
              { id: "tail", label: "Tail & Z / Robust" },
              { id: "peer", label: "Peer Context" },
              { id: "history", label: "Historical Indicators" },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setStatTab(tab.id)}
                className={`rounded px-2.5 py-1 text-xs font-medium ${
                  statTab === tab.id
                    ? "bg-slate-900 text-white"
                    : "border border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        }
      >
        {statTab === "tail" && (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[780px] border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-3 font-medium">Feature</th>
                  <th className="py-2 pr-3 text-right font-medium">Observed</th>
                  <th className="py-2 pr-3 text-right font-medium">Ref Median</th>
                  <th className="py-2 pr-3 text-right font-medium">Q10–Q90</th>
                  <th className="py-2 pr-3 text-right font-medium">Tail (Dir)</th>
                  <th className="py-2 pr-3 text-right font-medium">Z (Dir)</th>
                  <th className="py-2 pr-3 text-right font-medium">Mod Z</th>
                  <th className="py-2 text-right font-medium">IQR Dev</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {detail.feature_contributions.map((fc) => (
                  <tr key={fc.feature} className="hover:bg-slate-50">
                    <td className="py-2 pr-3 font-medium text-slate-800">{metricLabel(fc.feature)}</td>
                    <td className="py-2 pr-3 text-right tabular-nums">{formatMetricValue(fc.feature, fc.value)}</td>
                    <td className="py-2 pr-3 text-right tabular-nums">{formatMetricValue(fc.feature, fc.median)}</td>
                    <td className="py-2 pr-3 text-right tabular-nums text-slate-600">
                      {formatMetricValue(fc.feature, fc.q10)} to {formatMetricValue(fc.feature, fc.q90)}
                    </td>
                    <td className="py-2 pr-3 text-right font-mono tabular-nums">{formatScore(fc.tail_directional)}</td>
                    <td className="py-2 pr-3 text-right tabular-nums">{formatSignedNumber(fc.z_directional)}</td>
                    <td className="py-2 pr-3 text-right tabular-nums">{formatSignedNumber(fc.mad_z)}</td>
                    <td className="py-2 text-right tabular-nums">{formatSignedNumber(fc.iqr_deviation)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {statTab === "peer" && (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[680px] border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-3 font-medium">Feature</th>
                  <th className="py-2 pr-3 font-medium">Reference Type</th>
                  <th className="py-2 pr-3 text-right font-medium">Observed</th>
                  <th className="py-2 pr-3 text-right font-medium">Ref Median</th>
                  <th className="py-2 pr-3 text-right font-medium">Q25–Q75</th>
                  <th className="py-2 font-medium">Fallback Note</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {detail.feature_contributions.map((fc) => (
                  <tr key={fc.feature} className="hover:bg-slate-50">
                    <td className="py-2 pr-3 font-medium text-slate-800">{metricLabel(fc.feature)}</td>
                    <td className="py-2 pr-3">
                      <Badge tone={fc.reference_population_type === "industry_supported" ? "positive" : "caution"}>
                        {formatStatusLabel(fc.reference_population_type)}
                      </Badge>
                    </td>
                    <td className="py-2 pr-3 text-right tabular-nums">{formatMetricValue(fc.feature, fc.value)}</td>
                    <td className="py-2 pr-3 text-right tabular-nums">{formatMetricValue(fc.feature, fc.peer_median)}</td>
                    <td className="py-2 pr-3 text-right tabular-nums text-slate-600">
                      {formatMetricValue(fc.feature, fc.peer_q25)} to {formatMetricValue(fc.feature, fc.peer_q75)}
                    </td>
                    <td className="py-2 text-slate-500">
                      {fc.peer_fallback_reason ? "Pooled reference used (not industry comparison)" : "Sufficient industry support"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {statTab === "history" && (
          <div className="grid grid-cols-2 gap-4 text-xs sm:grid-cols-3 lg:grid-cols-4">
            <div>
              <div className="text-slate-500">History Status</div>
              <div className="mt-0.5 font-medium">{formatStatusLabel(hist?.history_status)}</div>
            </div>
            <div>
              <div className="text-slate-500">Prior Consecutive Years</div>
              <div className="mt-0.5 font-medium tabular-nums">{hist?.prior_consecutive ?? 0}</div>
            </div>
            <div>
              <div className="text-slate-500">Repeated Negative Cash</div>
              <div className="mt-0.5 font-medium">{hist?.repeated_negative_cash ? "Yes" : "No / Unavailable"}</div>
            </div>
            <div>
              <div className="text-slate-500">Repeated Positive Accruals</div>
              <div className="mt-0.5 font-medium">{hist?.repeat_positive_accruals ? "Yes" : "No / Unavailable"}</div>
            </div>
            <div>
              <div className="text-slate-500">Margin Drop (vs prior)</div>
              <div className="mt-0.5 font-medium tabular-nums">
                {hist?.margin_drop != null ? formatPercentagePoints(-hist.margin_drop) : "Unavailable"}
              </div>
            </div>
            <div>
              <div className="text-slate-500">Cash Yield Drop (vs prior)</div>
              <div className="mt-0.5 font-medium tabular-nums">
                {hist?.cash_drop != null ? formatPercentagePoints(-hist.cash_drop) : "Unavailable"}
              </div>
            </div>
            <div>
              <div className="text-slate-500">Rolling Prior Cash Median</div>
              <div className="mt-0.5 font-medium tabular-nums">{formatFractionPct(hist?.cash_prior_median)}</div>
            </div>
            <div>
              <div className="text-slate-500">Rolling Prior EWMA (0.5)</div>
              <div className="mt-0.5 font-medium tabular-nums">{formatFractionPct(hist?.cash_prior_ewma)}</div>
            </div>
          </div>
        )}
      </SectionCard>

      {/* 4. Machine Learning Analysis */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <SectionCard
          title="Isolation Forest (Experimental Secondary Diagnostic)"
          subtitle={models.isolation_forest?.limitation}
        >
          <div className="mb-3 grid grid-cols-3 gap-3 text-xs">
            <div>
              <div className="text-slate-500">IF Rank</div>
              <div className="font-semibold tabular-nums">#{ifSummary?.if_rank}</div>
            </div>
            <div>
              <div className="text-slate-500">Anomaly Score</div>
              <div className="font-mono font-semibold tabular-nums">{formatScore(ifSummary?.if_anomaly_score)}</div>
            </div>
            <div>
              <div className="text-slate-500">Top-20 Agreement</div>
              <div className="font-medium">{formatStatusLabel(models.agreement_20)}</div>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-1.5 pr-3 font-medium">Feature</th>
                  <th className="py-1.5 pr-3 text-right font-medium">Observed</th>
                  <th className="py-1.5 pr-3 text-right font-medium">Training Median</th>
                  <th className="py-1.5 text-right font-medium">Score Shift (non-causal)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {ifDiag.map((d) => (
                  <tr key={d.feature}>
                    <td className="py-1.5 pr-3 text-slate-800">{metricLabel(d.feature)}</td>
                    <td className="py-1.5 pr-3 text-right tabular-nums">{formatMetricValue(d.feature, d.observed_value)}</td>
                    <td className="py-1.5 pr-3 text-right tabular-nums">{formatMetricValue(d.feature, d.training_raw_median)}</td>
                    <td className="py-1.5 text-right font-mono tabular-nums">{formatSignedNumber(d.median_replacement_impact, 4)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </SectionCard>

        <SectionCard
          title="RidgePlus Conditional Cash Yield"
          subtitle={models.ridge_cash?.limitation}
        >
          {ridge?.ridge_prediction_eligible ? (
            <>
              <div className="mb-3 grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
                <div>
                  <div className="text-slate-500">Actual</div>
                  <div className="font-semibold tabular-nums">{formatFractionPct(ridge.actual_cash_yield)}</div>
                </div>
                <div>
                  <div className="text-slate-500">Expected</div>
                  <div className="font-semibold tabular-nums">{formatFractionPct(ridge.ridge_expected_cash_yield)}</div>
                </div>
                <div>
                  <div className="text-slate-500">Residual</div>
                  <div className="font-semibold tabular-nums">{formatPercentagePoints(ridge.ridge_cash_residual)}</div>
                </div>
                <div>
                  <div className="text-slate-500">Weak-Cash Rank</div>
                  <div className="font-semibold tabular-nums">#{ridge.ridge_weak_cash_rank} / 601</div>
                </div>
              </div>
              <RidgeCashComparisonChart
                actual={ridge.actual_cash_yield}
                expected={ridge.ridge_expected_cash_yield}
                median={ridge.median_cash_prediction}
              />
            </>
          ) : (
            <div className="space-y-3">
              <div className="rounded-md border border-amber-200 bg-amber-50 px-3 py-3 text-xs text-amber-900">
                <div className="font-semibold">Operational RidgePlus prediction withheld</div>
                <p className="mt-1">
                  Reason: <code className="font-mono">{ridge?.ridge_eligibility_reason || "outside_training_support"}</code>
                  {ridge?.ridge_unsupported_predictors && (
                    <>
                      {" "}· Out-of-support predictor(s): <strong>{ridge.ridge_unsupported_predictors}</strong>
                    </>
                  )}
                </p>
                <p className="mt-1 text-amber-800">
                  No extrapolated expected cash yield or residual rank is displayed.
                </p>
              </div>
              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="rounded border border-slate-200 p-3">
                  <div className="text-slate-500">Actual CFO / Closing Assets</div>
                  <div className="mt-0.5 text-base font-semibold tabular-nums">{formatFractionPct(ridge?.actual_cash_yield)}</div>
                </div>
                <div className="rounded border border-slate-200 p-3">
                  <div className="text-slate-500">Training Median Comparator</div>
                  <div className="mt-0.5 text-base font-semibold tabular-nums">{formatFractionPct(ridge?.median_cash_prediction)}</div>
                </div>
              </div>
            </div>
          )}
        </SectionCard>
      </div>

      {/* 5. Evidence & Suggested Investigation Questions */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <div className="xl:col-span-2">
          <SectionCard
            title="Source Evidence Preview"
            subtitle="Dataset extraction provenance is distinct from independent source-document verification."
          >
            <div className="overflow-x-auto">
              <table className="w-full min-w-[680px] border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500">
                    <th className="py-2 pr-3 font-medium">Field / Year</th>
                    <th className="py-2 pr-3 text-right font-medium">Original</th>
                    <th className="py-2 pr-3 text-right font-medium">Corrected</th>
                    <th className="py-2 pr-3 text-right font-medium">Selected</th>
                    <th className="py-2 pr-3 font-medium">Verification</th>
                    <th className="py-2 font-medium">Source</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {evidence.items.map((ev) => (
                    <tr key={ev.evidence_link_id} className="hover:bg-slate-50">
                      <td className="py-1.5 pr-3 font-medium text-slate-800">
                        {ev.field} ({formatFiscalYear(ev.input_year)})
                      </td>
                      <td className="py-1.5 pr-3 text-right tabular-nums">{formatCrore(ev.original_extracted_value)}</td>
                      <td className="py-1.5 pr-3 text-right tabular-nums">
                        {ev.field_corrected ? formatCrore(ev.corrected_value) : <span className="text-slate-400">—</span>}
                      </td>
                      <td className="py-1.5 pr-3 text-right tabular-nums">{formatCrore(ev.selected_calculation_value)}</td>
                      <td className="py-1.5 pr-3">
                        <Badge tone={ev.field_corrected || ev.field_verified ? "positive" : "neutral"}>
                          {formatStatusLabel(ev.verification_status)}
                        </Badge>
                      </td>
                      <td className="py-1.5">
                        {ev.source_url ? (
                          <a
                            href={ev.source_url}
                            target="_blank"
                            rel="noreferrer"
                            className="text-blue-700 hover:underline"
                          >
                            Source{ev.page_reference ? ` (p.${ev.page_reference})` : ""}
                          </a>
                        ) : (
                          <span className="text-slate-400">{formatStatusLabel(ev.source_availability_status)}</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </SectionCard>
        </div>

        <SectionCard
          title="Suggested Investigation Questions"
          subtitle={questions.note}
        >
          {questions.items.length === 0 ? (
            <div className="text-xs text-slate-500">No suggested questions for this observation.</div>
          ) : (
            <ul className="space-y-3 text-xs">
              {questions.items.map((q) => (
                <li key={q.question_id} className="rounded border border-slate-200 bg-slate-50 p-2.5">
                  <div className="text-[11px] font-medium text-blue-700">{q.alert_category}</div>
                  <div className="mt-0.5 font-medium text-slate-900">{q.question_text}</div>
                  <div className="mt-1 text-[11px] text-slate-500">{q.question_rationale}</div>
                </li>
              ))}
            </ul>
          )}
        </SectionCard>
      </div>
    </div>
  );
}
