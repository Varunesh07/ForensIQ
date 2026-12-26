"""Source evidence linkage and authoritative historical case investigation integration."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from .rules import (
    EXPLANATION_RULE_VERSION,
    OUTCOME_STATUS_NORMALIZATION,
    clean_float,
    clean_int,
    split_tokens,
)


def _load_manifest_lookup(root: Path) -> dict[str, dict[str, Any]]:
    """Build a read-only document metadata lookup from existing immutable manifests."""
    docs: dict[str, dict[str, Any]] = {}

    # 1. Phase 0B manifest (broadest historical URL coverage)
    p_b = root / "feasibility" / "phase_0b" / "evidence_manifest.csv"
    if p_b.is_file():
        df_b = pd.read_csv(p_b)
        for r in df_b.to_dict(orient="records"):
            key = str(r.get("key", "")).strip()
            if not key or key.lower() == "nan":
                continue
            sha = "" if pd.isna(r.get("sha256")) else str(r.get("sha256"))
            mode = "" if pd.isna(r.get("mode")) else str(r.get("mode"))
            blocker = "" if pd.isna(r.get("blocker")) else str(r.get("blocker"))
            url = "" if pd.isna(r.get("url")) else str(r.get("url"))
            if sha:
                avail = "archived_pdf_sha256"
            elif mode:
                avail = "online_or_indexed_extract"
            elif blocker:
                avail = "unavailable_blocked"
            else:
                avail = "url_only_no_binary"
            docs[key] = {
                "document_id": key,
                "document_title": "",
                "issuer": "",
                "source_url": url,
                "document_pages": "",
                "source_unit_declared": "",
                "source_availability": avail,
                "manifest_phase": "phase_0b",
                "sha256": sha,
                "status_note": blocker or mode,
            }

    # 2. Phase 0C.3 manifest (richest metadata — overrides 0B entries with same key)
    p_c3 = root / "feasibility" / "phase_0c3" / "results" / "evidence_manifest.csv"
    if p_c3.is_file():
        df_c3 = pd.read_csv(p_c3)
        for r in df_c3.to_dict(orient="records"):
            key = str(r.get("key", "")).strip()
            if not key or key.lower() == "nan":
                continue
            status = "" if pd.isna(r.get("status")) else str(r.get("status"))
            sha = "" if pd.isna(r.get("sha256")) else str(r.get("sha256"))
            if "no binary" in status.lower() or (not sha and status):
                avail = "online_filing_read_no_binary"
            elif sha:
                avail = "local_pdf_archived"
            else:
                avail = "metadata_only"
            docs[key] = {
                "document_id": key,
                "document_title": "" if pd.isna(r.get("title")) else str(r.get("title")),
                "issuer": "" if pd.isna(r.get("issuer")) else str(r.get("issuer")),
                "source_url": "" if pd.isna(r.get("url")) else str(r.get("url")),
                "document_pages": "" if pd.isna(r.get("pages")) else str(r.get("pages")),
                "source_unit_declared": "" if pd.isna(r.get("unit")) else str(r.get("unit")),
                "source_availability": avail,
                "manifest_phase": "phase_0c3",
                "sha256": sha,
                "status_note": status,
            }
    return docs


def _verification_status(row: dict[str, Any], has_correction: bool, has_evidence: bool) -> str:
    if has_correction:
        return "source_supported_correction"
    if bool(row.get("verified", False)):
        return "independently_verified_field"
    if bool(row.get("direct_supported", False)):
        return "direct_supported_cell"
    if has_evidence:
        return "targeted_evidence_linked"
    return "original_dataset_extraction"


def build_evidence_links(
    root: Path,
    provenance: pd.DataFrame,
    dataset_version: str,
) -> pd.DataFrame:
    """Build deduplicated observation/input-field evidence links from Phase 1B provenance.

    Preserves original extracted value, corrected value (when present), selected calculation value,
    edition, units, and real manifest URLs/pages without fabricating any source reference.
    """
    docs = _load_manifest_lookup(root)
    corr_path = root / "analytics" / "phase_1b" / "correction_application.csv"
    corr_lookup: dict[str, dict[str, Any]] = {}
    if corr_path.is_file():
        for r in pd.read_csv(corr_path).to_dict(orient="records"):
            cid = str(r.get("correction_id", "")).strip()
            if cid:
                corr_lookup[cid] = r

    # Group provenance rows at (id, field, input_year) grain to avoid 6x duplication across features
    # while retaining the exact union of linked features, evidence keys, and corrections.
    used = provenance.loc[provenance["used_for_calculation"].fillna(False)].copy()
    if used.empty:
        return pd.DataFrame()

    # Precompute aggregated metadata per (id, field, input_year)
    grouped_rows: list[dict[str, Any]] = []
    # Sort deterministically for byte-identical output
    used = used.sort_values(["id", "field", "input_year", "feature"], kind="mergesort")
    for (obs_id, field, input_year), grp in used.groupby(["id", "field", "input_year"], sort=True):
        first = grp.iloc[0].to_dict()
        features = sorted({str(x) for x in grp["feature"].dropna() if str(x)})
        corr_ids = sorted(
            set(
                tok
                for col in ("correction_id", "latest_correction_id")
                for val in grp[col].dropna()
                for tok in split_tokens(val)
            )
        )
        ev_keys = sorted(
            set(
                tok
                for col in ("evidence_key", "latest_evidence_key", "phase0b_evidence_keys", "c3_evidence_keys")
                for val in grp[col].dropna()
                for tok in split_tokens(val)
            )
        )
        c3_results = sorted(
            set(tok for val in grp["c3_evidence_results"].dropna() for tok in split_tokens(val))
        )
        has_corr = bool(corr_ids) or bool(grp["corrected"].fillna(False).any())
        raw_val = clean_float(first.get("raw_value"))
        phase0a1_val = clean_float(first.get("phase0a1_value"))
        selected_val = clean_float(first.get("latest_selected_value"))
        if selected_val is None:
            selected_val = clean_float(first.get("selected_value"))
        calc_val = clean_float(first.get("latest_calculation_value"))
        if calc_val is None:
            calc_val = clean_float(first.get("calculation_value"))

        # Corrected value populated ONLY when an actual correction exists
        corrected_val = selected_val if has_corr else None

        primary_doc_key = ev_keys[0] if ev_keys else ""
        doc = docs.get(primary_doc_key, {}) if primary_doc_key else {}
        url = ""
        page_ref = ""
        edition = ""
        if corr_ids and corr_ids[0] in corr_lookup:
            c_rec = corr_lookup[corr_ids[0]]
            url = "" if pd.isna(c_rec.get("evidence_url")) else str(c_rec.get("evidence_url"))
            page_ref = "" if pd.isna(c_rec.get("evidence_page")) else str(c_rec.get("evidence_page"))
            edition = "" if pd.isna(c_rec.get("source_edition")) else str(c_rec.get("source_edition"))
        if not url:
            ev_url_raw = first.get("latest_evidence_url")
            if pd.notna(ev_url_raw) and str(ev_url_raw).strip():
                url = str(ev_url_raw).strip()
            else:
                url = doc.get("source_url", "")
        if not page_ref:
            pg_raw = first.get("latest_evidence_page")
            if pd.notna(pg_raw) and str(pg_raw).strip():
                page_ref = str(pg_raw).strip()
            else:
                page_ref = doc.get("document_pages", "")
        if not edition:
            ed_raw = first.get("latest_source_edition")
            edition = "" if pd.isna(ed_raw) else str(ed_raw).strip()

        has_evidence = bool(ev_keys) or bool(url)
        v_status = _verification_status(first, has_corr, has_evidence)
        if primary_doc_key and doc:
            avail = doc.get("source_availability", "metadata_only")
        elif url:
            avail = "url_linked_no_local_binary"
        else:
            avail = "no_source_document_linked"

        grouped_rows.append(
            {
                "evidence_link_id": f"ev_{obs_id}_{field}_{int(input_year)}",
                "id": str(obs_id),
                "symbol": str(first.get("symbol", "")),
                "fy_end_year": clean_int(first.get("fy_end_year")),
                "basis": str(first.get("basis", "")),
                "field": str(field),
                "input_year": int(input_year),
                "linked_features": "|".join(features),
                "document_id": primary_doc_key,
                "all_document_ids": "|".join(ev_keys),
                "document_title": doc.get("document_title", ""),
                "issuer": doc.get("issuer", ""),
                "source_edition": edition,
                "original_extracted_value": raw_val,
                "phase0a1_value": phase0a1_val,
                "corrected_value": corrected_val,
                "selected_calculation_value": calc_val,
                "financial_units": "INR crore",
                "source_unit_flag": "" if pd.isna(first.get("unit")) else str(first.get("unit")),
                "source_unit_declared": doc.get("source_unit_declared", ""),
                "correction_ids": "|".join(corr_ids),
                "correction_version": (
                    "" if pd.isna(first.get("latest_version")) else str(first.get("latest_version"))
                ),
                "correction_action": (
                    "" if pd.isna(first.get("latest_action")) else str(first.get("latest_action"))
                ),
                "source_url": url,
                "page_reference": page_ref,
                "source_availability_status": avail,
                "verification_status": v_status,
                "direct_supported": bool(grp["direct_supported"].fillna(False).any()),
                "field_verified": bool(grp["verified"].fillna(False).any()),
                "field_corrected": has_corr,
                "unverified_zero": bool(grp["unverified_zero"].fillna(False).any()),
                "missing_input": bool(grp["missing_input"].fillna(False).any()),
                "bad_field": bool(grp["bad_field"].fillna(False).any()),
                "c3_evidence_results": "|".join(c3_results),
                "c3_recalculated": bool(grp["c3_recalculated"].fillna(False).any()),
                "dataset_version": dataset_version,
                "explanation_rule_version": EXPLANATION_RULE_VERSION,
            }
        )

    return pd.DataFrame(grouped_rows)


def build_historical_case_investigations(
    root: Path,
    cases_c3: pd.DataFrame,
    integrated: pd.DataFrame,
    dataset_version: str,
) -> pd.DataFrame:
    """Create application-consumable records from authoritative historical research cases only.

    Sources:
    - Phase 1C.2 / 0C.3 historical_case_investigations.parquet (18 verified cases)
    - Phase 0A.1 anomaly_case_investigations.csv (7 prior cases)
    - Phase 0C.3 correction_ledger.csv (2 Astra Microwave receivables correction records)
    """
    docs = _load_manifest_lookup(root)
    int_status = integrated.set_index("id")["population_status"].to_dict()
    rows: list[dict[str, Any]] = []

    # 1. Phase 0C.3 real case investigations (18 records)
    for r in cases_c3.sort_values("id", kind="mergesort").to_dict(orient="records"):
        obs_id = str(r["id"])
        keys = split_tokens(r.get("source_keys"))
        real_keys = [k for k in keys if k.lower() != "unavailable"]
        primary_key = real_keys[0] if real_keys else ""
        doc = docs.get(primary_key, {})
        outcome = "" if pd.isna(r.get("outcome")) else str(r.get("outcome"))
        q1 = "" if pd.isna(r.get("question_1")) else str(r.get("question_1"))
        q2 = "" if pd.isna(r.get("question_2")) else str(r.get("question_2"))
        qs = [q for q in (q1, q2) if q]
        rows.append(
            {
                "case_id": f"case_0c3_{obs_id}",
                "id": obs_id,
                "symbol": str(r["symbol"]),
                "company_name": "" if pd.isna(r.get("company")) else str(r.get("company")),
                "fy_end_year": clean_int(r["fy_end_year"]),
                "basis": str(r["basis"]),
                "case_source_phase": "phase_0c3",
                "selection_reason": "" if pd.isna(r.get("reason")) else str(r.get("reason")),
                "context_label": "" if pd.isna(r.get("context")) else str(r.get("context")),
                "outcome_classification": outcome,
                "outcome_category": OUTCOME_STATUS_NORMALIZATION.get(outcome, "other"),
                "finding_summary": "" if pd.isna(r.get("interpretation")) else str(r.get("interpretation")),
                "limitations": "" if pd.isna(r.get("limitation")) else str(r.get("limitation")),
                "original_questions": " | ".join(qs),
                "source_document_keys": "|".join(real_keys),
                "source_url": doc.get("source_url", ""),
                "source_pages": "" if pd.isna(r.get("source_pages")) else str(r.get("source_pages")),
                "source_strength": "" if pd.isna(r.get("source_strength")) else str(r.get("source_strength")),
                "source_availability": doc.get("source_availability", "unavailable" if not real_keys else "metadata_only"),
                "review_state": "" if pd.isna(r.get("review_state")) else str(r.get("review_state")),
                "in_application_panel": obs_id in int_status,
                "application_population_status": int_status.get(obs_id, "outside_application_panel"),
                "automatic_new_investigation": False,
                "source_artifact": "" if pd.isna(r.get("source_artifact")) else str(r.get("source_artifact")),
                "dataset_version": dataset_version,
                "explanation_rule_version": EXPLANATION_RULE_VERSION,
            }
        )

    # 2. Phase 0A.1 anomaly case investigations (7 records)
    p_a1 = root / "feasibility" / "phase_0a1" / "anomaly_case_investigations.csv"
    if p_a1.is_file():
        df_a1 = pd.read_csv(p_a1)
        for r in df_a1.sort_values(["symbol", "end", "metric"], kind="mergesort").to_dict(orient="records"):
            symbol = str(r["symbol"])
            fy = clean_int(r["end"])
            obs_id = f"{symbol}_{fy}"
            outcome = "" if pd.isna(r.get("classification")) else str(r.get("classification"))
            rows.append(
                {
                    "case_id": f"case_0a1_{obs_id}",
                    "id": obs_id,
                    "symbol": symbol,
                    "company_name": "",
                    "fy_end_year": fy,
                    "basis": str(r["basis"]),
                    "case_source_phase": "phase_0a1",
                    "selection_reason": "" if pd.isna(r.get("metric")) else str(r.get("metric")),
                    "context_label": f"Phase 0A.1 {r.get('metric', '')}",
                    "outcome_classification": outcome,
                    "outcome_category": OUTCOME_STATUS_NORMALIZATION.get(outcome, "other"),
                    "finding_summary": "" if pd.isna(r.get("explanation")) else str(r.get("explanation")),
                    "limitations": (
                        "Historical Phase 0A.1 targeted investigation; raw/source figures reflect the archived "
                        "edition and unit check."
                    ),
                    "original_questions": "",
                    "source_document_keys": "",
                    "source_url": "" if pd.isna(r.get("url")) else str(r.get("url")),
                    "source_pages": "" if pd.isna(r.get("page")) else str(r.get("page")),
                    "source_strength": "archived_phase_0a1_source_check",
                    "source_availability": "url_from_phase_0a1_manifest",
                    "review_state": "archived_phase_0a1_case",
                    "in_application_panel": obs_id in int_status,
                    "application_population_status": int_status.get(obs_id, "outside_application_panel"),
                    "automatic_new_investigation": False,
                    "source_artifact": "feasibility/phase_0a1/anomaly_case_investigations.csv",
                    "dataset_version": dataset_version,
                    "explanation_rule_version": EXPLANATION_RULE_VERSION,
                }
            )

    # 3. Phase 0C.3 correction ledger records (Astra Microwave receivables corrections, held pending review)
    p_cl = root / "feasibility" / "phase_0c3" / "results" / "correction_ledger.csv"
    if p_cl.is_file():
        df_cl = pd.read_csv(p_cl)
        for r in df_cl.sort_values(["id", "field"], kind="mergesort").to_dict(orient="records"):
            obs_id = str(r["id"])
            key = "" if pd.isna(r.get("key")) else str(r.get("key"))
            doc = docs.get(key, {})
            orig = clean_float(r.get("original_crore"))
            norm = clean_float(r.get("normalized_crore"))
            rows.append(
                {
                    "case_id": f"case_c3_ledger_{obs_id}_{r.get('field', '')}",
                    "id": obs_id,
                    "symbol": str(r["symbol"]),
                    "company_name": doc.get("issuer", ""),
                    "fy_end_year": clean_int(r["fy"]),
                    "basis": str(r["basis"]),
                    "case_source_phase": "phase_0c3_correction_ledger",
                    "selection_reason": "C3_TR_v1 receivables correction (held outside trade-receivables screen)",
                    "context_label": f"Correction ledger {r.get('version', 'C3_TR_v1')}",
                    "outcome_classification": "Confirmed extraction or reporting inconsistency",
                    "outcome_category": "source_or_scope_issue",
                    "finding_summary": (
                        f"{r.get('field', '')}: original INR {orig:.4f} crore vs source-supported "
                        f"INR {norm:.4f} crore. {r.get('explanation', '')}"
                    ),
                    "limitations": (
                        "Corrected value remains held outside the approved trade-receivables growth/gap "
                        "screen pending independent review."
                    ),
                    "original_questions": "Has the current trade receivables maturity bucket and prior dash exclusion been independently signed off?",
                    "source_document_keys": key,
                    "source_url": doc.get("source_url", ""),
                    "source_pages": "" if pd.isna(r.get("page")) else str(r.get("page")),
                    "source_strength": "phase_0c3_correction_ledger",
                    "source_availability": doc.get("source_availability", "metadata_only"),
                    "review_state": "held_pending_independent_review",
                    "in_application_panel": obs_id in int_status,
                    "application_population_status": int_status.get(obs_id, "outside_application_panel"),
                    "automatic_new_investigation": False,
                    "source_artifact": "feasibility/phase_0c3/results/correction_ledger.csv",
                    "dataset_version": dataset_version,
                    "explanation_rule_version": EXPLANATION_RULE_VERSION,
                }
            )

    return pd.DataFrame(rows)
