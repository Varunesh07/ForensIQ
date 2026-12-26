import assert from "node:assert/strict";
import test from "node:test";
import {
  MISSING_LABEL,
  formatCrore,
  formatFiscalYear,
  formatFractionPct,
  formatMetricValue,
  formatMultiple,
  formatPercentagePoints,
  formatScore,
  formatStatusLabel,
  parseBudgetParam,
  splitPipe,
} from "./format.js";

test("financial formatters preserve null and non-finite values as Unavailable", () => {
  for (const bad of [null, undefined, Number.NaN, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY]) {
    assert.equal(formatFractionPct(bad), MISSING_LABEL);
    assert.equal(formatPercentagePoints(bad), MISSING_LABEL);
    assert.equal(formatCrore(bad), MISSING_LABEL);
    assert.equal(formatMultiple(bad), MISSING_LABEL);
    assert.equal(formatScore(bad), MISSING_LABEL);
    assert.equal(formatFiscalYear(bad), MISSING_LABEL);
  }
});

test("ratio, percentage-point, multiple, crore, and zero formatting are exact", () => {
  assert.equal(formatFractionPct(0), "0.0%");
  assert.equal(formatFractionPct(0.1429), "14.3%");
  assert.equal(formatFractionPct(-0.2084), "-20.8%");
  assert.equal(formatPercentagePoints(-0.147), "-14.7 pp");
  assert.equal(formatPercentagePoints(0.0493), "+4.9 pp");
  assert.equal(formatMultiple(1.695), "1.70x");
  assert.equal(formatMetricValue("current_ratio", 2.5), "2.50x");
  assert.equal(formatMetricValue("sales_growth", 0.25), "25.0%");
  assert.equal(formatCrore(1234.5), "INR 1,234.50 cr");
  assert.equal(formatFiscalYear(2025), "FY2025");
});

test("status labels clearly distinguish pooled fallback and dataset-only provenance", () => {
  assert.equal(formatStatusLabel("pooled_fallback"), "Pooled fallback");
  assert.equal(formatStatusLabel("industry_supported"), "Industry supported");
  assert.equal(formatStatusLabel("original_dataset_extraction"), "Dataset extraction only");
  assert.equal(formatStatusLabel("no_source_document_linked"), "No document linked");
  assert.deepEqual(splitPipe("a|b||c"), ["a", "b", "c"]);
  assert.deepEqual(splitPipe(""), []);
});

test("workflow status, disposition, and activity labels map cleanly", () => {
  assert.equal(formatStatusLabel("in_review"), "In review");
  assert.equal(formatStatusLabel("explained_exceptional_event"), "Explained exceptional event");
  assert.equal(formatStatusLabel("data_quality_or_scope_issue"), "Data-quality or scope issue");
  assert.equal(formatStatusLabel("source_or_scope_issue"), "Source or scope issue");
  assert.equal(formatStatusLabel("note_updated"), "Note edited");
  assert.equal(formatStatusLabel("archived"), "Archived");
});

test("parseBudgetParam accepts only supported review budgets and falls back safely", () => {
  assert.equal(parseBudgetParam("5"), "5");
  assert.equal(parseBudgetParam("10"), "10");
  assert.equal(parseBudgetParam("20"), "20");
  assert.equal(parseBudgetParam("50"), "50");
  assert.equal(parseBudgetParam(" 5 "), "5");
  for (const invalid of [null, undefined, "", "0", "-5", "15", "999", "abc", "5;drop"]) {
    assert.equal(parseBudgetParam(invalid), "");
  }
});
