export const MISSING_LABEL = "Unavailable";

export const CORE_METRICS = [
  {
    key: "sales_growth",
    label: "Revenue growth",
    unit: "fraction",
    description: "Year-over-year operating revenue change (S / S0 - 1).",
  },
  {
    key: "net_margin",
    label: "Net profit margin",
    unit: "fraction",
    description: "Total annual PAT divided by operating revenue (P / S).",
  },
  {
    key: "asset_growth",
    label: "Asset growth",
    unit: "fraction",
    description: "Year-over-year closing total assets change (A / A0 - 1).",
  },
  {
    key: "ocf_assets",
    label: "Operating cash flow yield",
    unit: "fraction",
    description: "Operating cash flow divided by closing total assets (C / A).",
  },
  {
    key: "accruals",
    label: "Accruals ratio",
    unit: "fraction",
    description: "Profit less operating cash flow over average assets ((P - C) / avg(A)).",
  },
];

export const EXTRA_METRICS = [
  { key: "ROA", label: "Return on assets", unit: "fraction", description: "PAT / average assets." },
  { key: "ROE", label: "Return on equity", unit: "fraction", description: "PAT / average equity (exploratory)." },
  { key: "ocf_margin", label: "OCF margin", unit: "fraction", description: "CFO / operating revenue." },
  { key: "pbt_margin", label: "PBT margin", unit: "fraction", description: "Profit before tax / revenue." },
  { key: "fcf_margin", label: "FCF margin", unit: "fraction", description: "(CFO + capex) / revenue (exploratory)." },
  { key: "equity_assets", label: "Equity / assets", unit: "fraction", description: "Funding share only; not debt." },
  { key: "nwc_assets", label: "Net working capital / assets", unit: "fraction", description: "(CA - CL) / closing assets." },
  { key: "current_ratio", label: "Current ratio", unit: "multiple", description: "Current assets / current liabilities." },
  { key: "asset_turnover", label: "Asset turnover", unit: "multiple", description: "Revenue / average assets (Ridge predictor)." },
];

export const ALL_METRICS = [...CORE_METRICS, ...EXTRA_METRICS];

export const METRIC_MAP = Object.fromEntries(ALL_METRICS.map((m) => [m.key, m]));

export function isFiniteNumber(value) {
  return typeof value === "number" && Number.isFinite(value);
}

/**
 * Formats a backend decimal-fraction ratio (e.g. 0.123 -> "12.3%").
 * Never converts null/undefined/NaN to zero.
 */
export function formatFractionPct(value, decimals = 1) {
  if (!isFiniteNumber(value)) return MISSING_LABEL;
  return `${(value * 100).toFixed(decimals)}%`;
}

/**
 * Formats a difference of decimal-fraction ratios in percentage points (e.g. -0.147 -> "-14.7 pp").
 */
export function formatPercentagePoints(value, decimals = 1) {
  if (!isFiniteNumber(value)) return MISSING_LABEL;
  const pp = value * 100;
  const sign = pp > 0 ? "+" : "";
  return `${sign}${pp.toFixed(decimals)} pp`;
}

export function formatCrore(value, decimals = 2) {
  if (!isFiniteNumber(value)) return MISSING_LABEL;
  return `INR ${value.toLocaleString("en-IN", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  })} cr`;
}

export function formatMultiple(value, decimals = 2) {
  if (!isFiniteNumber(value)) return MISSING_LABEL;
  return `${value.toFixed(decimals)}x`;
}

export function formatScore(value, decimals = 4) {
  if (!isFiniteNumber(value)) return MISSING_LABEL;
  return value.toFixed(decimals);
}

export function formatSignedNumber(value, decimals = 2) {
  if (!isFiniteNumber(value)) return MISSING_LABEL;
  const sign = value > 0 ? "+" : "";
  return `${sign}${value.toFixed(decimals)}`;
}

export function formatFiscalYear(value) {
  if (!isFiniteNumber(value)) return MISSING_LABEL;
  return `FY${Math.trunc(value)}`;
}

export function formatInteger(value) {
  if (!isFiniteNumber(value)) return MISSING_LABEL;
  return Math.trunc(value).toLocaleString("en-IN");
}

export function formatMetricValue(key, value) {
  const unit = METRIC_MAP[key]?.unit || "fraction";
  if (unit === "multiple") return formatMultiple(value);
  return formatFractionPct(value);
}

export const INVESTIGATION_STATUSES = [
  { value: "open", label: "Open" },
  { value: "in_review", label: "In review" },
  { value: "closed", label: "Closed" },
];

export const INVESTIGATION_DISPOSITIONS = [
  { value: "unusual_financial_behaviour", label: "Unusual financial behaviour" },
  { value: "explained_exceptional_event", label: "Explained exceptional event" },
  { value: "data_quality_or_scope_issue", label: "Data-quality or scope issue" },
  { value: "further_investigation_required", label: "Further investigation required" },
  { value: "inconclusive", label: "Inconclusive" },
];

export const INVESTIGATION_TYPES = [
  { value: "financial_anomaly", label: "Financial anomaly" },
  { value: "quality_review", label: "Quality review" },
];

export const CASE_OUTCOMES = [
  { value: "valid_unusual", label: "Valid unusual behaviour" },
  { value: "explained_exceptional", label: "Explained exceptional event" },
  { value: "source_or_scope_issue", label: "Source or scope issue" },
  { value: "further_investigation", label: "Further investigation required" },
  { value: "inconclusive", label: "Inconclusive" },
];

export function formatStatusLabel(value) {
  if (!value) return MISSING_LABEL;
  const labels = {
    scored_candidate: "Scored candidate",
    reference_only: "Reference only (FY2018–22)",
    quality_withheld: "Quality withheld",
    industry_supported: "Industry supported",
    pooled_fallback: "Pooled fallback",
    mixed_fallback: "Mixed fallback",
    insufficient_history: "Insufficient history",
    adjacent_prior: "Adjacent prior (1 yr)",
    rolling_history: "Rolling history (3–5 yrs)",
    quality_or_scope_withheld: "Chain reset (quality/scope)",
    both: "Both (Tail + IF)",
    statistical_only: "Tail only",
    isolation_only: "IF only",
    neither: "Outside both top-20",
    validation: "Validation (FY2023)",
    historical_test: "Historical test (FY2024–26)",
    source_supported_correction: "Source-supported correction",
    independently_verified_field: "Independently verified",
    direct_supported_cell: "Directly supported cell",
    targeted_evidence_linked: "Targeted evidence linked",
    original_dataset_extraction: "Dataset extraction only",
    no_source_document_linked: "No document linked",
    local_pdf_archived: "Archived PDF",
    archived_pdf_sha256: "Archived PDF (SHA-256)",
    online_filing_read_no_binary: "Online filing read (no binary)",
    online_or_indexed_extract: "Online / indexed extract",
    unavailable_blocked: "Source unavailable / blocked",
    url_linked_no_local_binary: "URL linked (no local binary)",
    open: "Open",
    in_review: "In review",
    closed: "Closed",
    financial_anomaly: "Financial anomaly",
    quality_review: "Quality review",
    unusual_financial_behaviour: "Unusual financial behaviour",
    explained_exceptional_event: "Explained exceptional event",
    data_quality_or_scope_issue: "Data-quality or scope issue",
    further_investigation_required: "Further investigation required",
    inconclusive: "Inconclusive",
    valid_unusual: "Valid unusual behaviour",
    explained_exceptional: "Explained exceptional event",
    source_or_scope_issue: "Source or scope issue",
    further_investigation: "Further investigation required",
    created: "Created",
    status_changed: "Status changed",
    disposition_changed: "Disposition changed",
    title_updated: "Title updated",
    summary_updated: "Summary updated",
    note_created: "Note added",
    note_updated: "Note edited",
    note_deleted: "Note deleted",
    archived: "Archived",
  };
  return labels[value] || String(value).replaceAll("_", " ");
}

export function splitPipe(value) {
  if (!value) return [];
  return String(value)
    .split("|")
    .map((s) => s.trim())
    .filter(Boolean);
}

export function metricLabel(key) {
  return METRIC_MAP[key]?.label || String(key || "").replaceAll("_", " ");
}

export const SUPPORTED_REVIEW_BUDGETS = ["5", "10", "20", "50"];

/**
 * Safely validates a review-budget query parameter from the URL.
 * Returns "" for empty or unsupported values so invalid URLs cannot break the queue.
 */
export function parseBudgetParam(rawValue) {
  if (rawValue === null || rawValue === undefined) return "";
  const normalized = String(rawValue).trim();
  return SUPPORTED_REVIEW_BUDGETS.includes(normalized) ? normalized : "";
}
