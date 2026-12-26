import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api/client.js";
import EvidenceTable from "../components/EvidenceTable.jsx";
import { Badge, MetricCard, PageHeader, PaginationBar, SectionCard, StatePanel } from "../components/UI.jsx";
import {
  formatCrore,
  formatFiscalYear,
  formatInteger,
  formatStatusLabel,
  splitPipe,
} from "../utils/format.js";

const FISCAL_YEARS = [2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026];

export default function DataQualityPage() {
  const navigate = useNavigate();
  const [symbolInput, setSymbolInput] = useState("");
  const [filters, setFilters] = useState({
    symbol: "",
    fy_end_year: "",
    reason: "",
    page: 1,
    page_size: 20,
  });
  const [summaryState, setSummaryState] = useState({ loading: true, error: null, data: null });
  const [listState, setListState] = useState({ loading: true, error: null, data: null });
  const [corrState, setCorrState] = useState({ loading: true, error: null, data: null });
  const [selectedId, setSelectedId] = useState(null);
  const [detailState, setDetailState] = useState({ loading: false, error: null, detail: null, evidence: null });
  const [invMsg, setInvMsg] = useState({ busy: false, error: null, existingId: null });

  useEffect(() => {
    const controller = new AbortController();
    Promise.all([
      api.dataQualitySummary(controller.signal),
      api.dataQualityCorrections(controller.signal),
    ])
      .then(([summary, corrections]) => {
        setSummaryState({ loading: false, error: null, data: summary });
        setCorrState({ loading: false, error: null, data: corrections });
      })
      .catch((err) => {
        if (err?.name === "AbortError") return;
        setSummaryState({ loading: false, error: err, data: null });
        setCorrState({ loading: false, error: err, data: null });
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setListState((prev) => ({ ...prev, loading: true, error: null }));
    api
      .dataQualityObservations(filters, controller.signal)
      .then((data) => setListState({ loading: false, error: null, data }))
      .catch((err) => {
        if (err?.name === "AbortError") return;
        setListState({ loading: false, error: err, data: null });
      });
    return () => controller.abort();
  }, [filters]);

  useEffect(() => {
    if (!selectedId) return undefined;
    const controller = new AbortController();
    setInvMsg({ busy: false, error: null, existingId: null });
    setDetailState({ loading: true, error: null, detail: null, evidence: null });
    Promise.all([
      api.dataQualityObservationDetail(selectedId, controller.signal),
      api.observationEvidence(selectedId, { page: 1, page_size: 30 }, controller.signal),
    ])
      .then(([detail, evidence]) => {
        setDetailState({ loading: false, error: null, detail, evidence });
      })
      .catch((err) => {
        if (err?.name === "AbortError") return;
        setDetailState({ loading: false, error: err, detail: null, evidence: null });
      });
    return () => controller.abort();
  }, [selectedId]);

  async function handleStartQualityReview(obsId) {
    setInvMsg({ busy: true, error: null, existingId: null });
    try {
      const created = await api.createInvestigation({
        observation_id: obsId,
        investigation_type: "quality_review",
        title: `Quality review: ${obsId}`,
      });
      navigate(`/investigations/${created.investigation_id}`);
    } catch (err) {
      if (err.status === 409) {
        try {
          const existing = await api.investigations({
            observation_id: obsId,
            investigation_type: "quality_review",
            include_archived: false,
          });
          const match = existing.items?.[0];
          setInvMsg({
            busy: false,
            error: "An active quality-review investigation already exists for this observation.",
            existingId: match?.investigation_id || null,
          });
          return;
        } catch {
          // Fall through to generic message
        }
      }
      setInvMsg({ busy: false, error: err.message, existingId: null });
    }
  }

  function handleSymbolSubmit(e) {
    e.preventDefault();
    setFilters((prev) => ({ ...prev, symbol: symbolInput.trim().toUpperCase(), page: 1 }));
  }

  const summary = summaryState.data;
  const items = listState.data?.items || [];
  const totalEvidenceLinks = summary?.evidence_availability?.reduce((acc, r) => acc + (r.links || 0), 0) || 0;
  const unlinkedEvidenceLinks =
    summary?.evidence_availability?.find((r) => r.source_availability_status === "no_source_document_linked")?.links || 0;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Data Quality Centre"
        subtitle="Separate review queue for quality-withheld observations (unranked). Eligibility holds do not confirm extraction errors."
      />

      <StatePanel loading={summaryState.loading} error={summaryState.error} />

      {summary && (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <MetricCard
              label="Quality-Withheld Obs"
              value={formatInteger(summary.quality_withheld_observations)}
              detail="Separate from ranked queue"
            />
            <MetricCard
              label="Anomaly Ranks Assigned"
              value={formatInteger(summary.anomaly_ranks_assigned)}
              detail="Strictly unranked (null)"
            />
            <MetricCard
              label="Versioned Corrections"
              value={formatInteger(corrState.data?.total_corrections ?? 0)}
              detail={summary.corrections_by_version.map((c) => `${c.version}: ${c.corrections}`).join(" · ")}
            />
            <MetricCard
              label="Unlinked Provenance"
              value={`${formatInteger(unlinkedEvidenceLinks)} / ${formatInteger(totalEvidenceLinks)}`}
              detail="Dataset extraction only"
            />
          </div>

          <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
            <SectionCard title="By Eligibility Reason" subtitle="Observations may carry multiple reasons">
              <table className="w-full border-collapse text-left text-xs">
                <tbody className="divide-y divide-slate-100">
                  {summary.by_reason_code.map((r) => (
                    <tr key={r.reason_code}>
                      <td className="py-1.5 font-mono text-[11px] text-slate-700">{r.reason_code}</td>
                      <td className="py-1.5 text-right font-medium tabular-nums">{r.observations}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </SectionCard>

            <SectionCard title="By Withheld Core Feature">
              <table className="w-full border-collapse text-left text-xs">
                <tbody className="divide-y divide-slate-100">
                  {summary.by_withheld_feature.map((f) => (
                    <tr key={f.feature}>
                      <td className="py-1.5 text-slate-700">{f.feature}</td>
                      <td className="py-1.5 text-right font-medium tabular-nums">{f.observations}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </SectionCard>

            <SectionCard title="Provenance Availability" subtitle="Across all 1,082 panel observations">
              <table className="w-full border-collapse text-left text-xs">
                <tbody className="divide-y divide-slate-100">
                  {summary.evidence_availability.map((e) => (
                    <tr key={e.source_availability_status}>
                      <td className="py-1.5 text-slate-700">{formatStatusLabel(e.source_availability_status)}</td>
                      <td className="py-1.5 text-right font-medium tabular-nums">{formatInteger(e.links)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </SectionCard>
          </div>
        </>
      )}

      {/* Filter & Paginated Withheld Queue */}
      <SectionCard
        title="Quality-Withheld Observations (Unranked)"
        subtitle={summary?.note || "Click any row to inspect restriction details, evidence provenance, and start a quality review."}
      >
        <form onSubmit={handleSymbolSubmit} className="mb-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div>
            <label htmlFor="dq-symbol" className="mb-1 block text-xs font-medium text-slate-600">
              Company Symbol
            </label>
            <div className="flex gap-1.5">
              <input
                id="dq-symbol"
                type="text"
                value={symbolInput}
                onChange={(e) => setSymbolInput(e.target.value)}
                placeholder="e.g. ITC, SUVEN"
                className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
              />
              <button type="submit" className="rounded-md bg-slate-800 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-900">
                Go
              </button>
            </div>
          </div>

          <div>
            <label htmlFor="dq-fy" className="mb-1 block text-xs font-medium text-slate-600">
              Fiscal Year
            </label>
            <select
              id="dq-fy"
              value={filters.fy_end_year}
              onChange={(e) => setFilters((p) => ({ ...p, fy_end_year: e.target.value, page: 1 }))}
              className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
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
            <label htmlFor="dq-reason" className="mb-1 block text-xs font-medium text-slate-600">
              Eligibility Reason
            </label>
            <select
              id="dq-reason"
              value={filters.reason}
              onChange={(e) => setFilters((p) => ({ ...p, reason: e.target.value, page: 1 }))}
              className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
            >
              <option value="">All reasons</option>
              {(summary?.by_reason_code || []).map((r) => (
                <option key={r.reason_code} value={r.reason_code}>
                  {r.reason_code} ({r.observations})
                </option>
              ))}
            </select>
          </div>
        </form>

        <StatePanel
          loading={listState.loading}
          error={listState.error}
          empty={!listState.loading && !listState.error && items.length === 0}
          emptyMessage="No withheld observations matched the current filters."
        />

        {!listState.loading && !listState.error && items.length > 0 && (
          <>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[780px] border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500">
                    <th className="py-2 pr-3 font-medium">Observation</th>
                    <th className="py-2 pr-3 font-medium">FY</th>
                    <th className="py-2 pr-3 font-medium">Anomaly Rank</th>
                    <th className="py-2 pr-3 font-medium">Reason Codes</th>
                    <th className="py-2 pr-3 font-medium">Withheld Features</th>
                    <th className="py-2 font-medium">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {items.map((row) => (
                    <tr
                      key={row.id}
                      className={`hover:bg-slate-50 ${selectedId === row.id ? "bg-blue-50/50" : ""}`}
                    >
                      <td className="py-2 pr-3 font-medium">
                        <button
                          type="button"
                          onClick={() => setSelectedId(row.id)}
                          className="text-blue-700 hover:underline"
                        >
                          {row.id}
                        </button>
                      </td>
                      <td className="py-2 pr-3 tabular-nums">{formatFiscalYear(row.fy_end_year)}</td>
                      <td className="py-2 pr-3 text-slate-400">Unranked</td>
                      <td className="py-2 pr-3">
                        <div className="flex flex-wrap gap-1">
                          {splitPipe(row.review_reason_codes).map((code) => (
                            <Badge key={code} tone="caution">
                              {code}
                            </Badge>
                          ))}
                        </div>
                      </td>
                      <td className="py-2 pr-3 text-slate-700">
                        {splitPipe(row.withheld_features).join(", ") || "—"}
                      </td>
                      <td className="py-2">
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => setSelectedId(row.id)}
                            className="text-xs font-medium text-blue-700 hover:underline"
                          >
                            Inspect
                          </button>
                          <Link
                            to={`/companies/${row.symbol}`}
                            className="text-xs text-slate-600 hover:underline"
                          >
                            Company
                          </Link>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <PaginationBar
              pagination={listState.data.pagination}
              onPageChange={(page) => setFilters((p) => ({ ...p, page }))}
            />
          </>
        )}
      </SectionCard>

      {/* Selected Quality Observation Detail */}
      {selectedId && (
        <SectionCard
          title={`Quality Restriction Detail: ${selectedId}`}
          subtitle="Source fields, feature eligibility holds, and linked provenance"
          actions={
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={invMsg.busy}
                onClick={() => handleStartQualityReview(selectedId)}
                className="rounded-md bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700 disabled:opacity-50"
              >
                {invMsg.busy ? "Starting..." : "Start Quality Review"}
              </button>
              <button
                type="button"
                onClick={() => setSelectedId(null)}
                className="rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-700 hover:bg-slate-50"
              >
                Close
              </button>
            </div>
          }
        >
          {invMsg.error && (
            <div className="mb-3 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
              {invMsg.error}{" "}
              {invMsg.existingId && (
                <Link to={`/investigations/${invMsg.existingId}`} className="font-medium text-blue-700 underline">
                  Open existing investigation ({invMsg.existingId}) →
                </Link>
              )}
            </div>
          )}

          <StatePanel loading={detailState.loading} error={detailState.error} />

          {detailState.detail && (
            <div className="space-y-4">
              <div className="rounded border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
                <div className="font-semibold text-slate-900">{detailState.detail.headline}</div>
                <p className="mt-1 leading-relaxed">{detailState.detail.financial_interpretation}</p>
                <div className="mt-2 text-[11px] text-slate-500">{detailState.detail.limitations}</div>
              </div>

              {detailState.detail.feature_restriction_details?.length > 0 && (
                <div className="overflow-x-auto">
                  <table className="w-full border-collapse text-left text-xs">
                    <thead>
                      <tr className="border-b border-slate-200 text-slate-500">
                        <th className="py-1.5 pr-3 font-medium">Feature</th>
                        <th className="py-1.5 pr-3 font-medium">Eligibility State</th>
                        <th className="py-1.5 pr-3 font-medium">Restriction Reasons</th>
                        <th className="py-1.5 font-medium">Calculation Note</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {detailState.detail.feature_restriction_details.map((fr) => (
                        <tr key={fr.feature}>
                          <td className="py-1.5 pr-3 font-medium text-slate-800">{fr.feature}</td>
                          <td className="py-1.5 pr-3">{fr.eligibility_state}</td>
                          <td className="py-1.5 pr-3 font-mono text-[11px] text-slate-600">
                            {Array.isArray(fr.review_reasons) ? fr.review_reasons.join(", ") : fr.review_reasons}
                          </td>
                          <td className="py-1.5 text-slate-600">{fr.calculation_reason || "—"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              <div>
                <h3 className="mb-2 text-xs font-semibold text-slate-800">Source Provenance</h3>
                <EvidenceTable items={detailState.evidence?.items || []} />
              </div>
            </div>
          )}
        </SectionCard>
      )}

      {/* Versioned Corrections Ledger */}
      <SectionCard
        title="Versioned Correction Ledger"
        subtitle={corrState.data?.note || "Original vs. source-supported corrected INR crore values across versions 0A.1, PAT_v1, and C3_TR_v1."}
      >
        <StatePanel loading={corrState.loading} error={corrState.error} />
        {corrState.data && (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[820px] border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-3 font-medium">Version</th>
                  <th className="py-2 pr-3 font-medium">Issuer / FY</th>
                  <th className="py-2 pr-3 font-medium">Field</th>
                  <th className="py-2 pr-3 text-right font-medium">Original</th>
                  <th className="py-2 pr-3 text-right font-medium">Corrected</th>
                  <th className="py-2 pr-3 font-medium">Action</th>
                  <th className="py-2 pr-3 font-medium">Reason</th>
                  <th className="py-2 font-medium">Source</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {corrState.data.items.map((c) => (
                  <tr key={c.correction_id} className="hover:bg-slate-50">
                    <td className="py-1.5 pr-3">
                      <Badge tone={c.version === "C3_TR_v1" ? "caution" : "neutral"}>{c.version}</Badge>
                    </td>
                    <td className="py-1.5 pr-3 font-medium">
                      <Link to={`/companies/${c.symbol}`} className="text-blue-700 hover:underline">
                        {c.symbol}
                      </Link>{" "}
                      <span className="tabular-nums text-slate-500">{formatFiscalYear(c.fy_end_year)}</span>
                    </td>
                    <td className="py-1.5 pr-3 text-slate-800">{c.field}</td>
                    <td className="py-1.5 pr-3 text-right tabular-nums">{formatCrore(c.original_value)}</td>
                    <td className="py-1.5 pr-3 text-right font-medium tabular-nums">{formatCrore(c.corrected_value)}</td>
                    <td className="py-1.5 pr-3 text-slate-600">{c.action}</td>
                    <td className="max-w-[260px] py-1.5 pr-3 text-slate-600">{c.reason}</td>
                    <td className="py-1.5">
                      {c.evidence_url ? (
                        <a href={c.evidence_url} target="_blank" rel="noreferrer" className="text-blue-700 hover:underline">
                          Source{c.evidence_page ? ` (p.${c.evidence_page})` : ""}
                        </a>
                      ) : (
                        <span className="text-slate-400">Unavailable</span>
                      )}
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
