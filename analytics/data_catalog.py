"""Immutable local inputs and their schema contracts."""
from dataclasses import dataclass
from pathlib import Path

from .config import project_root


@dataclass(frozen=True)
class Dataset:
    path: str
    version: str
    parent: str
    basis: str
    use: str
    limitations: str
    required: tuple[str, ...]
    company: str = "symbol"


KEY = ("symbol", "basis", "fy_end_year")
CORE = ("sales_growth", "net_margin", "asset_growth", "ocf_assets", "accruals")
FEATURES = CORE + ("ROA", "ROE", "current_ratio", "ocf_margin", "cash_conversion",
    "receivables_growth", "inventory_growth", "receivable_days", "fcf_margin", "tr_gap",
    "stock_gap", "days_change", "asset_turnover", "equity_assets", "nwc_assets",
    "ocf_closing_cl", "pbt_margin", "finance_cost_sales", "capex_sales", "inventory_assets",
    "receivables_assets")
MONEY = ("revenue_from_operations", "profit_for_year", "total_assets", "cfo",
         "trade_receivables", "inventories", "total_equity", "total_current_assets",
         "total_current_liabilities", "capex", "finance_costs", "profit_before_tax")
P = "feasibility/"
RAW = "data/raw/Phddata/downloads/"
CATALOG = {
    "statements": Dataset(RAW+"fin_core_wide.csv.gz", "upstream 51a6909", "raw issuer JSON",
        "standalone/consolidated", "normalized statements", "as-extracted; units and maturity may be wrong",
        KEY+("fy", "period_type", "pages")+MONEY),
    "tidy": Dataset(RAW+"fin_tidy.csv.gz", "upstream 51a6909", "raw issuer JSON",
        "standalone/consolidated", "financial values", "as printed or normalized; scale flags",
        KEY+("field", "value_crore_or_as_printed", "flagged_scale_outlier")),
    "field_quality": Dataset(P+"phase_0a1/field_quality.csv.gz", "0A.1", "statements",
        "standalone/consolidated", "field-level normalized values and flags",
        "provisional eligibility; uncertain units and future repairs", KEY+("fy", "field", "raw", "value",
        "missing", "eligible", "verified", "corrected", "unit", "future", "suspected", "higher")),
    "original_matrix": Dataset(P+"phase_0b/matrix.csv", "0B original", "0A.1", "standalone",
        "five-feature amounts and observations", "historical research control", KEY+("id",)+CORE+("profit_for_year",)),
    "pat_matrix": Dataset(P+"phase_0b/B5_PAT_v1.csv", "PAT_v1", "original_matrix", "standalone",
        "corrected PAT amounts", "ITC corrections; scope still under review", KEY+("id",)+CORE+("profit_for_year","phase0b_pat_change")),
    "f0": Dataset(P+"phase_0c2/datasets/F0.csv", "F0", "original_matrix", "standalone",
        "archived five-feature controls", "historical research", KEY+("id",)+CORE),
    "f1": Dataset(P+"phase_0c2/datasets/F1.csv", "F1", "pat_matrix", "standalone",
        "provisional core observations", "apply eligibility mask", KEY+("id",)+CORE),
    "extended": Dataset(P+"phase_0c2/datasets/extended.csv", "0C.2", "pat_matrix", "standalone",
        "26 research ratios", "specialized features need evidence gates", KEY+("id",)+FEATURES),
    "extended_c3": Dataset(P+"phase_0c3/datasets/extended_C3_TR_v1.csv", "C3_TR_v1", "extended",
        "standalone", "latest extended ratios", "Astra overrides held outside approved working-capital view",
        KEY+("id","TR_override")+FEATURES),
    "eligibility": Dataset(P+"phase_0c3/datasets/feature_eligibility.csv", "0C.3", "extended_c3",
        "standalone", "per-feature eligibility", "provisional; no independent audit", ("id",)+FEATURES, ""),
    "ledger_a1": Dataset(P+"phase_0a1/corrections_all.csv", "0A.1", "statements",
        "standalone", "archived corrections", "edition-specific source values",
        KEY+("field","dataset","reported_crore","reason","url","page")),
    "ledger_c3": Dataset(P+"phase_0c3/results/correction_ledger.csv", "C3_TR_v1", "field_quality",
        "standalone", "Astra correction ledger", "hold corrected cases pending review",
        ("id","symbol","fy","basis","field","original_crore","normalized_crore","key","page")),
    "evidence_a1": Dataset(P+"phase_0a1/evidence_manifest.csv", "0A.1", "issuer documents",
        "mixed", "source manifest", "local archives", ("artifact","sha256","source"), ""),
    "pat_evidence": Dataset(P+"phase_0b/targeted_followup.csv", "0B", "issuer documents", "standalone",
        "targeted PAT repair evidence", "some indexed filing extracts only", ("id","field","result","url","page"), ""),
    "evidence_b": Dataset(P+"phase_0b/evidence_manifest.csv", "0B", "issuer documents",
        "standalone", "source manifest", "prior targeted checks", ("key","url"), ""),
    "evidence_c3": Dataset(P+"phase_0c3/results/evidence_manifest.csv", "0C.3", "issuer documents",
        "standalone", "source manifest", "some online-only evidence", ("key","symbol","url","sha256")),
    "comparisons_c3": Dataset(P+"phase_0c3/results/financial_cell_comparisons.csv", "0C.3", "evidence_c3",
        "standalone", "targeted cell checks", "selected cases only", ("id","symbol","fy","field","key","result")),
    "cases_a1": Dataset(P+"phase_0a1/anomaly_case_investigations.csv", "0A.1", "ledger_a1",
        "standalone", "historical case evidence", "prior source verification, edition differences",
        ("symbol","end","basis","metric","raw_num","raw_den","source_num","source_den","classification","url")),
}


def dataset_path(name, root=None):
    path = project_root(root) / CATALOG[name].path
    if not path.is_file():
        raise FileNotFoundError(f"{name}: {path}")
    return path


def load_dataset(db, name, root=None):
    path = dataset_path(name, root)
    relation = db.read_csv(str(path), header=True, sample_size=-1)
    missing = set(CATALOG[name].required) - set(relation.columns)
    if missing:
        raise ValueError(f"{name}: missing columns {sorted(missing)}")
    types = dict(zip(relation.columns, map(str, relation.types)))
    if "fy_end_year" in CATALOG[name].required and types["fy_end_year"] not in {"BIGINT", "INTEGER", "SMALLINT"}:
        raise ValueError(f"{name}: expected integer fy_end_year")
    if name == "eligibility" and any(types[field] != "BOOLEAN" for field in FEATURES):
        raise ValueError(f"{name}: expected boolean feature eligibility")
    relation.create(name)
