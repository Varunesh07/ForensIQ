"""Versioned input selection, source evidence and period-aligned financial cells."""
from dataclasses import dataclass
import numpy as np
import pandas as pd

from ..config import project_root
from ..profiling import open_database
from .registry import REQUIRED_FIELDS, S, P, A, C, R

KEY = ["symbol", "basis", "fy_end_year"]
CELL_KEY = KEY + ["field"]
RTOL = ATOL = 1e-9

# Additional archived dependencies specific to Phase 1B. They are deliberately
# separate from the Phase 1A catalog so its normal entry point stays unchanged.
FEATURE_INPUTS = {
    "prior_quality": "feasibility/phase_0a1/feature_quality.csv.gz",
    "verification_sample": "feasibility/phase_0b/verification_sample.csv",
    "case_cells": "feasibility/phase_0b/case_cells.csv",
    "base_checks": "feasibility/phase_0c1/results/feature_checks.csv",
    "base_cells": "feasibility/phase_0c1/results/input_cells.csv",
    "classification": "feasibility/phase_0c3/results/final_feature_classification.csv",
    "unsupported": "feasibility/phase_0c3/results/unsupported_features.csv",
    "working_capital": "feasibility/phase_0c3/results/working_capital_validation.csv",
    "sensitivity": "feasibility/phase_0c3/results/correction_sensitivity.csv",
    "universe": "feasibility/phase_0a1/expanded_universe.csv",
}


@dataclass
class Inputs:
    tables: dict[str, pd.DataFrame]
    counts: dict[str, int]


def validate_keys(frame, columns, label):
    missing = set(columns) - set(frame.columns)
    if missing:
        raise ValueError(f"{label}: missing key columns {sorted(missing)}")
    if frame[columns].isna().any().any() or frame.duplicated(columns).any():
        raise ValueError(f"{label}: null or duplicate keys {columns}")


def validate_observations(panel):
    validate_keys(panel, ["id"], "observations")
    validate_keys(panel, KEY, "company/year/basis observations")
    if not pd.api.types.is_integer_dtype(panel["fy_end_year"]):
        raise ValueError("Observation years must be integers")


def load_inputs(root=None) -> Inputs:
    """Use Phase 1A's immutable catalog and private root for the archived panel."""
    root = project_root(root)
    with open_database(root) as db:
        names = ("original_matrix", "pat_matrix", "f1", "extended", "extended_c3", "eligibility",
                 "ledger_a1", "ledger_c3", "pat_evidence", "comparisons_c3", "evidence_c3")
        tables = {name: db.sql(f"SELECT * FROM {name}").df() for name in names}
        field_list = ", ".join("'" + field + "'" for field in REQUIRED_FIELDS)
        tables["fields"] = db.sql(f"""
            WITH needed AS (
                SELECT symbol,basis,fy_end_year FROM pat_matrix
                UNION
                SELECT symbol,basis,fy_end_year-1 FROM pat_matrix
            )
            SELECT f.* FROM field_quality f JOIN needed n USING (symbol,basis,fy_end_year)
            WHERE field IN ({field_list})
        """).df()
        for name, relative in FEATURE_INPUTS.items():
            path = root / relative
            if not path.is_file():
                raise FileNotFoundError(f"{name}: restore the archived private input {path}")
            relation = db.read_csv(str(path), header=True, sample_size=-1)
            if name == "prior_quality":
                relation.create("phase1b_prior_quality")
                tables[name] = db.sql("""
                    SELECT p.id,q.feature,q.higher FROM phase1b_prior_quality q
                    JOIN pat_matrix p USING (symbol,basis,fy_end_year)
                """).df()
            else:
                tables[name] = relation.df()
        counts = {
            "statement_records": db.sql("SELECT count(*) FROM statements").fetchall()[0][0],
            "original_companies": db.sql("SELECT count(DISTINCT symbol) FROM statements").fetchall()[0][0],
            "financial_values": db.sql("SELECT count(*) FROM tidy").fetchall()[0][0],
            "field_quality_records": db.sql("SELECT count(*) FROM field_quality").fetchall()[0][0],
            "archived_extended_rows": len(tables["extended_c3"]),
            "archived_extended_companies": tables["extended_c3"].symbol.nunique(),
        }
    return Inputs(tables, counts)


def near(left, right):
    return bool(np.isclose(left, right, rtol=RTOL, atol=ATOL, equal_nan=False))


def select_correction(current, expected_original, corrected):
    """Idempotent version selection. Refuse an unexpected starting amount."""
    if not all(np.isfinite(v) for v in (current, expected_original, corrected)):
        raise ValueError("Correction requires finite current, original and corrected amounts")
    if near(current, corrected):
        return corrected, "already_applied"
    if not near(current, expected_original):
        raise ValueError("Correction value does not match its original edition")
    return corrected, "applied"


def original_source_checks(tables):
    """Original-edition standalone field checks, including explicitly lagged slots."""
    evidence = pd.concat([tables["verification_sample"], tables["case_cells"], tables["pat_evidence"]],
                         ignore_index=True)
    evidence = evidence.loc[evidence.basis.eq("standalone") & evidence.edition.eq("original")].copy()
    parsed = evidence.id.str.rsplit("_", n=1, expand=True)
    evidence["symbol"] = parsed[0]
    evidence["fy_end_year"] = parsed[1].astype(int) - evidence.field.isin(["prev_assets", "prev_sales"]).astype(int)
    evidence["field"] = evidence.field.replace({"prev_assets": A, "prev_sales": S})
    return evidence


def _event(key, correction_id, version, before, after, action, evidence_key, url, page, edition, reason):
    return dict(zip(CELL_KEY, key), correction_id=correction_id, version=version,
                original_value=before, corrected_value=after, action=action, evidence_key=evidence_key,
                evidence_url=url, evidence_page=page, source_edition=edition, reason=reason)


def _assign_event(cells, key, event, value):
    cells.loc[key, "selected_value"] = value
    for field in ("correction_id", "version", "action", "evidence_key", "evidence_url",
                  "evidence_page", "source_edition", "reason"):
        cells.loc[key, field] = event[field]


def _joined_panel(tables):
    panel = tables["pat_matrix"].sort_values("id").reset_index(drop=True).copy()
    validate_observations(panel)
    if not panel.basis.eq("standalone").all() or not panel.id.eq(panel.symbol + "_" + panel.fy_end_year.astype(str)).all():
        raise ValueError("Frozen snapshot must contain standalone symbol/year observation IDs")
    universe = tables["universe"][["symbol", "n", "Industry"]].rename(
        columns={"n": "company_name", "Industry": "source_industry"})
    validate_keys(universe, ["symbol"], "local issuer metadata")
    panel = panel.merge(universe, on="symbol", how="left", validate="many_to_one")
    if (panel.company_name.isna() | panel.industry.isna() | panel.industry.eq("")
            | panel.industry.ne(panel.source_industry)).any():
        raise ValueError("Complete local issuer metadata is required and must match the archived panel")
    return panel.drop(columns="source_industry").set_index("id", drop=False)


def prepare_base(tables):
    """Use normalized 0A.1 fields, validate inherited corrections, select PAT_v1 once."""
    panel = _joined_panel(tables)
    validate_observations(tables["original_matrix"])
    original = tables["original_matrix"].set_index("id")
    if set(original.index) != set(panel.index) or not original.reindex(panel.index)[KEY].eq(panel[KEY]).all().all():
        raise ValueError("Original and PAT_v1 observation keys disagree")
    original = original.reindex(panel.index)
    cells = tables["fields"].copy()
    validate_keys(cells, CELL_KEY, "selected financial source cells")
    cells = cells.rename(columns={"value": "phase0a1_value", "raw": "raw_value"})
    cells["selected_value"] = cells.phase0a1_value.astype(float)
    cells = cells.set_index(CELL_KEY).sort_index()
    for name in ("correction_id", "action", "evidence_key", "evidence_url", "source_edition", "reason"):
        cells[name] = ""
    cells["version"] = "0A.1"
    cells["evidence_page"] = ""
    events = []
    validate_keys(tables["ledger_a1"], CELL_KEY, "0A.1 correction ledger")
    ledger = tables["ledger_a1"].set_index(CELL_KEY)
    for key, row in cells[cells.corrected].iterrows():
        if key not in ledger.index:
            raise ValueError(f"Corrected 0A.1 cell without a ledger entry: {key}")
        entry = ledger.loc[key]
        if not near(row.raw_value, entry.dataset) or not near(row.phase0a1_value, entry.reported_crore):
            raise ValueError(f"0A.1 correction differs from the ledger: {key}")
        event = _event(key, "0A.1:" + ":".join(map(str, key)), "0A.1",
                       entry.dataset, entry.reported_crore, "inherited", entry.edition,
                       entry.url, str(entry.page), entry.vintage, entry.reason)
        _assign_event(cells, key, event, row.phase0a1_value)
        events.append(event)

    evidence = original_source_checks(tables)
    for name, row in panel.iterrows():
        old = original.loc[name]
        key_prefix = (row.symbol, row.basis, row.fy_end_year)
        for f in (S, P, A, C):
            if not near(cells.loc[(*key_prefix, f), "phase0a1_value"], old[f]):
                raise ValueError(f"{name}: historical normalized {f} differs from original matrix")
        for f, column in ((S, "prev_sales"), (A, "prev_assets")):
            prior_key = (row.symbol, row.basis, row.fy_end_year - 1, f)
            if not near(cells.loc[prior_key, "phase0a1_value"], row[column]):
                raise ValueError(f"{name}: prior {f} differs from PAT_v1")
        for f in (S, A, C):
            if not near(old[f], row[f]):
                raise ValueError(f"{name}: unexpected change in core input {f}")
        changed = not near(old[P], row[P])
        if changed != bool(row.phase0b_pat_change):
            raise ValueError(f"{name}: PAT_v1 change flag differs from its amounts")
        if not changed:
            continue
        key = (*key_prefix, P)
        candidates = evidence.loc[
            evidence.id.eq(name) & evidence.field.eq(P) & evidence.result.eq("mismatch")
            & evidence.unit.eq("crore")
        ]
        supported = candidates.loc[
            np.isclose(candidates.dataset_crore, old[P], rtol=RTOL, atol=ATOL)
            & np.isclose(candidates.printed, row[P], rtol=RTOL, atol=ATOL)
        ]
        if supported.empty:
            raise ValueError(f"{name}: PAT correction lacks matching own-edition evidence")
        entry = supported.iloc[0]
        selected, action = select_correction(cells.loc[key, "selected_value"], old[P], row[P])
        event = _event(key, f"PAT_v1:{name}:{P}", "PAT_v1", old[P], row[P], action,
                       entry.key, entry.url, str(entry.page), entry.edition,
                       "Source-supported total annual PAT extraction correction")
        _assign_event(cells, key, event, selected)
        events.append(event)

    # Retain evidence per edition, but use only the original-edition matches
    # that the Phase 0C.1 research admitted for its historical support flag.
    checks_by_cell = {k: g for k, g in evidence.groupby(CELL_KEY, sort=False)}
    cells["phase0b_checks"] = ""
    cells["phase0b_evidence_keys"] = ""
    cells["direct_supported"] = cells.verified.astype(bool) | cells.version.eq("PAT_v1")
    for key, group in checks_by_cell.items():
        if key not in cells.index:
            continue
        cells.loc[key, "phase0b_checks"] = "|".join(sorted(set(group.result.dropna())))
        cells.loc[key, "phase0b_evidence_keys"] = "|".join(sorted(set(group.key.dropna())))
        selected = cells.loc[key, "selected_value"]
        matched = group.result.eq("match") & np.isclose(group.dataset_crore, selected, rtol=RTOL, atol=ATOL)
        if matched.any():
            cells.loc[key, "direct_supported"] = True

    comparisons = tables["comparisons_c3"].rename(columns={"fy": "fy_end_year"})
    cells["c3_evidence_keys"] = ""
    cells["c3_evidence_results"] = ""
    for key, group in comparisons.groupby(CELL_KEY, sort=False):
        if key not in cells.index:
            continue
        cells.loc[key, "c3_evidence_keys"] = "|".join(sorted(set(group.key.dropna())))
        cells.loc[key, "c3_evidence_results"] = "|".join(sorted(set(group.result.dropna())))
    return panel, cells.reset_index(), pd.DataFrame(events)


def apply_receivables_corrections(cells, ledger, evidence_manifest):
    """Select only the approved C3 own-edition current-trade overrides."""
    validate_keys(cells, CELL_KEY, "C3 input cells")
    validate_keys(evidence_manifest, ["key"], "C3 evidence manifest")
    corrected = cells.set_index(CELL_KEY).copy()
    manifest = evidence_manifest.set_index("key")
    events = []
    validate_keys(ledger, ["symbol", "basis", "fy", "field"], "C3 correction ledger")
    for row in ledger.itertuples():
        if (row.version != "C3_TR_v1" or row.field != R or row.basis != "standalone"
                or row.edition != "own" or row.result != "confirmed extraction error"):
            raise ValueError("Unapproved C3 correction scope")
        key = (row.symbol, row.basis, row.fy, row.field)
        if key not in corrected.index or row.key not in manifest.index:
            raise ValueError("C3 correction is missing its target input or evidence")
        source = manifest.loc[row.key]
        if source.symbol != row.symbol or source.fiscal_year != row.fy or source.basis != row.basis:
            raise ValueError("C3 correction evidence has an incompatible fiscal edition or reporting basis")
        selected, action = select_correction(corrected.loc[key, "selected_value"],
                                               row.F1_or_0C1_crore, row.normalized_crore)
        event = _event(key, f"C3_TR_v1:{row.id}:{R}", "C3_TR_v1",
                       row.F1_or_0C1_crore, row.normalized_crore, action, row.key,
                       source.url, str(row.page), row.edition, row.explanation)
        _assign_event(corrected, key, event, selected)
        events.append(event)
    return corrected.reset_index(), pd.DataFrame(events)


def align_inputs(panel: pd.DataFrame, cells: pd.DataFrame) -> pd.DataFrame:
    """Exact current/prior fiscal keys, preserving input identity and reporting basis.

    A missing year or invalid fiscal label remains unavailable. Prior inputs need
    not be observations admitted to the current application panel.
    """
    validate_observations(panel)
    validate_keys(cells, CELL_KEY, "financial input cells")
    links = panel[["id", *KEY]].reset_index(drop=True)
    links = pd.concat([links.assign(offset=0, input_year=links.fy_end_year),
                       links.assign(offset=1, input_year=links.fy_end_year - 1)], ignore_index=True)
    links = links.merge(pd.DataFrame({"field": REQUIRED_FIELDS}), how="cross")
    source = cells.rename(columns={"fy_end_year": "input_year"})
    joined = links.merge(source, on=["symbol", "basis", "input_year", "field"], how="left",
                         validate="many_to_one", indicator="source_join")
    expected_fy = (joined.input_year - 1).astype(str) + "-" + joined.input_year.astype(str)
    joined["period_valid"] = joined.source_join.eq("both") & joined.fy.eq(expected_fy).fillna(False)
    joined["calculation_value"] = joined.selected_value.where(joined.period_valid)
    return joined.sort_values(["id", "offset", "field"]).reset_index(drop=True)


def amount_matrices(aligned, ids):
    matrices = []
    for offset in (0, 1):
        rows = aligned.loc[aligned.offset.eq(offset), ["id", "field", "calculation_value"]]
        matrices.append(rows.pivot(index="id", columns="field", values="calculation_value").reindex(ids))
    return tuple(matrices)
