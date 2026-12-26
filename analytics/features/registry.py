"""Approved financial definitions from the Phase 0C.3 feature dictionary."""
from dataclasses import dataclass

import pandas as pd

from ..data_catalog import CORE, FEATURES

S, P, A, C, E, CA, CL, R, I, K, T, F = (
    "revenue_from_operations", "profit_for_year", "total_assets", "cfo",
    "total_equity", "total_current_assets", "total_current_liabilities",
    "trade_receivables", "inventories", "capex", "profit_before_tax", "finance_costs",
)


@dataclass(frozen=True)
class Definition:
    label: str
    role: str
    formula: str
    current: tuple[str, ...]
    prior: tuple[str, ...] = ()
    units: str = "fraction"
    denominator: str = "positive"
    interpretation: str = ""


DEFINITIONS = {
    "sales_growth": Definition("Operating revenue growth", "core", "S/S0 - 1", (S,), (S,),
        interpretation="Change in annual operating sales relative to the previous year."),
    "net_margin": Definition("Net profit margin", "core", "P/S", (P, S),
        interpretation="Total annual profit after tax per rupee of operating sales."),
    "asset_growth": Definition("Asset growth", "core", "A/A0 - 1", (A,), (A,),
        interpretation="Change in closing total assets relative to the prior closing balance."),
    "ocf_assets": Definition("Operating cash flow yield", "core", "C/A", (C, A),
        interpretation="Operating cash generated relative to closing assets."),
    "accruals": Definition("Accruals ratio", "core", "(P-C)/avg(A)", (P, C, A), (A,),
        denominator="positive opening and closing assets; average assets",
        interpretation="Difference between total annual PAT and CFO relative to average assets."),
    "ROA": Definition("Return on assets", "descriptive", "P/avg(A)", (P, A), (A,),
        denominator="positive opening and closing assets; average assets",
        interpretation="Profit relative to average assets."),
    "ROE": Definition("Return on equity", "exploratory", "P/avg(E)", (P, E), (E,),
        denominator="positive opening and closing equity; average equity",
        interpretation="Profit relative to average equity, subject to attribution and scope."),
    "current_ratio": Definition("Current ratio", "descriptive", "CA/CL", (CA, CL), units="multiple",
        interpretation="Current assets relative to closing current liabilities."),
    "ocf_margin": Definition("Operating cash flow margin", "descriptive", "C/S", (C, S),
        interpretation="Operating cash generated per rupee of sales."),
    "cash_conversion": Definition("Cash conversion", "exploratory", "C/P", (C, P), units="multiple",
        denominator="positive annual PAT", interpretation="Operating cash relative to positive earnings."),
    "receivables_growth": Definition("Trade receivables growth", "specialized", "R/R0 - 1", (R,), (R,),
        interpretation="Change in current trade receivables across comparable dates."),
    "inventory_growth": Definition("Inventory growth", "specialized", "I/I0 - 1", (I,), (I,),
        interpretation="Change in closing inventory across comparable dates."),
    "receivable_days": Definition("Receivables days proxy", "exploratory", "365 R/S", (R, S), units="days",
        interpretation="Closing current trade balance relative to annual operating sales."),
    "fcf_margin": Definition("Free cash flow margin", "exploratory", "(C+K)/S", (C, K, S),
        interpretation="Operating cash flow plus signed nonpositive capital purchases per rupee of sales."),
    "tr_gap": Definition("Receivables growth gap", "specialized", "R/R0 - S/S0", (R, S), (R, S),
        denominator="positive prior receivables and prior sales",
        interpretation="Receivables growth in excess of operating-sales growth."),
    "stock_gap": Definition("Inventory growth gap", "specialized", "I/I0 - S/S0", (I, S), (I, S),
        denominator="positive prior inventory and prior sales",
        interpretation="Inventory growth in excess of operating-sales growth."),
    "days_change": Definition("Change in receivables days proxy", "exploratory", "365 (R/S - R0/S0)", (R, S), (R, S),
        units="days", denominator="positive current and prior sales",
        interpretation="Change in the closing trade-balance to sales proxy."),
    "asset_turnover": Definition("Asset turnover", "specialized", "S/avg(A)", (S, A), (A,), units="multiple",
        denominator="positive opening and closing assets; average assets",
        interpretation="Operating revenue relative to average assets; approved cash-model predictor."),
    "equity_assets": Definition("Equity to assets", "descriptive", "E/A", (E, A),
        interpretation="Closing equity share of total assets."),
    "nwc_assets": Definition("Net working capital to assets", "descriptive", "(CA-CL)/A", (CA, CL, A),
        interpretation="Current assets less current liabilities relative to closing assets."),
    "ocf_closing_cl": Definition("Operating cash flow to current liabilities", "exploratory", "C/CL", (C, CL),
        interpretation="Annual CFO relative to closing current liabilities."),
    "pbt_margin": Definition("Profit before tax margin", "descriptive", "T/S", (T, S),
        interpretation="Profit before tax relative to operating sales."),
    "finance_cost_sales": Definition("Finance costs to sales", "exploratory", "F/S", (F, S),
        interpretation="Nonnegative finance costs per rupee of operating sales."),
    "capex_sales": Definition("Capital purchases to sales", "exploratory", "-K/S", (K, S),
        interpretation="Magnitude of signed nonpositive capital purchases relative to sales."),
    "inventory_assets": Definition("Inventory to assets", "descriptive", "I/A", (I, A),
        interpretation="Closing inventory concentration in total assets."),
    "receivables_assets": Definition("Trade receivables to assets", "descriptive", "R/A", (R, A),
        interpretation="Closing current trade receivable concentration in total assets."),
}

# Phase 0C.1 added these nine formulas directly on higher-quality fields; the
# other calculations additionally inherit the Phase 0A.1 feature-level gate.
DIRECT_FIELD_FEATURES = frozenset({
    "asset_turnover", "equity_assets", "nwc_assets", "ocf_closing_cl", "pbt_margin",
    "finance_cost_sales", "capex_sales", "inventory_assets", "receivables_assets",
})

REQUIRED_FIELDS = tuple(sorted({f for d in DEFINITIONS.values() for f in d.current + d.prior}))

WORKING_CAPITAL = {
    "receivables_growth": "tr_gap", "tr_gap": "tr_gap",
    "inventory_growth": "stock_gap", "stock_gap": "stock_gap",
}
RECEIVABLES_HOLD = frozenset({
    "receivables_growth", "tr_gap", "receivable_days", "receivables_assets", "days_change",
})


def build_registry(final: pd.DataFrame, unsupported: pd.DataFrame) -> pd.DataFrame:
    """Enrich the implemented registry with the frozen classification and deferred reasons."""
    if set(DEFINITIONS) != set(FEATURES) or set(final.feature) != set(FEATURES):
        raise ValueError("Feature definition set differs from the approved 26 features")
    if final.feature.duplicated().any() or unsupported.feature.duplicated().any():
        raise ValueError("Duplicate feature classifications")
    if {k for k, d in DEFINITIONS.items() if d.role == "core"} != set(CORE):
        raise ValueError("Core roles differ from the approved screen")
    final = final.set_index("feature")
    rows = []
    for name in FEATURES:
        definition = DEFINITIONS[name]
        archived = final.loc[name]
        observed = (archived.role, archived.formula, tuple(archived.current.split()),
                    tuple(str(archived.prior).split()) if pd.notna(archived.prior) else ())
        expected = (definition.role, definition.formula, definition.current, definition.prior)
        if observed != expected:
            raise ValueError(f"{name}: definition differs from the final feature dictionary")
        rows.append({
            "feature": name, "label": definition.label, "role": definition.role,
            "formula": definition.formula, "interpretation": definition.interpretation,
            "current_fields": " ".join(definition.current), "prior_fields": " ".join(definition.prior),
            "units": definition.units, "source_amount_units": "INR crore",
            "denominator": definition.denominator, "small_base_policy": archived.denominator,
            "history": "immediately prior compatible fiscal year" if definition.prior else "current fiscal year",
            "missing_policy": archived.missing, "scope": archived.scope,
            "eligibility_requirements": archived.status, "source_restrictions": archived.limitation,
            "model_use": archived.model_use, "implemented": True,
        })
    if len(unsupported) != 7 or set(unsupported.feature) & set(DEFINITIONS):
        raise ValueError("Deferred feature contract differs from the final dictionary")
    for row in unsupported.itertuples():
        rows.append({
            "feature": row.feature, "label": row.feature.replace("_", " "), "role": "deferred",
            "formula": "", "interpretation": "", "current_fields": row.current_fields_checked,
            "prior_fields": "", "units": "", "source_amount_units": "INR crore",
            "denominator": "", "small_base_policy": "", "history": "",
            "missing_policy": "unavailable", "scope": "", "eligibility_requirements": row.decision,
            "source_restrictions": row.required_evidence, "model_use": row.reason, "implemented": False,
        })
    return pd.DataFrame(rows)
