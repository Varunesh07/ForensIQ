"""Unified analytical pipeline orchestrator for ForensIQ India (Phases 1A–1D)."""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path
from typing import Any

from .config import project_root
from .explanations.pipeline import generate as run_1d
from .features.pipeline import generate as run_1b
from .models.pipeline import generate as run_1c2
from .profiling import profile as run_1a
from .statistics.pipeline import generate as run_1c1

STAGE_ORDER = ("1a", "1b", "1c1", "1c2", "1d")

STAGE_LABELS = {
    "1a": "Phase 1A — Data catalog and SQL profiling",
    "1b": "Phase 1B — Reusable financial features",
    "1c1": "Phase 1C.1 — Statistical anomaly scoring and historical context",
    "1c2": "Phase 1C.2 — Approved ML integration (IF + RidgePlus)",
    "1d": "Phase 1D — Financial explainability and evidence integration",
}


def _sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _parse_stages(spec: str) -> list[str]:
    text = spec.strip().lower()
    if text == "all":
        return list(STAGE_ORDER)
    requested = [s.strip() for s in text.split(",") if s.strip()]
    unknown = [s for s in requested if s not in STAGE_ORDER]
    if unknown:
        raise ValueError(f"Unknown stage(s): {unknown}. Valid stages: {', '.join(STAGE_ORDER)} or 'all'")
    # Always preserve canonical dependency order without duplicates
    return [s for s in STAGE_ORDER if s in requested]


def _check_summary(path: Path, stage_name: str) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"{stage_name}: missing validation summary {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("status") != "passed":
        raise ValueError(f"{stage_name}: validation status is '{data.get('status')}', expected 'passed'")
    return data


def _check_prerequisites(root: Path, stage: str) -> None:
    if stage == "1a":
        if not (root / "data" / "raw" / "Phddata" / "downloads" / "fin_core_wide.csv.gz").is_file():
            raise FileNotFoundError(f"1a: missing raw core-wide statements under {root}")
    elif stage == "1b":
        if not (root / "feasibility" / "phase_0b" / "B5_PAT_v1.csv").is_file():
            raise FileNotFoundError(f"1b: missing PAT_v1 matrix under {root}")
    elif stage == "1c1":
        _check_summary(root / "analytics" / "phase_1b" / "validation_summary.json", "1b")
    elif stage == "1c2":
        s1b = _check_summary(root / "analytics" / "phase_1b" / "validation_summary.json", "1b")
        s1c1 = _check_summary(root / "analytics" / "phase_1c1" / "validation_summary.json", "1c1")
        if s1c1.get("input_dataset_version") != s1b.get("dataset_version"):
            raise ValueError("1c2 prerequisite mismatch: Phase 1C.1 dataset version differs from Phase 1B")
    elif stage == "1d":
        s1b = _check_summary(root / "analytics" / "phase_1b" / "validation_summary.json", "1b")
        s1c1 = _check_summary(root / "analytics" / "phase_1c1" / "validation_summary.json", "1c1")
        s1c2 = _check_summary(root / "analytics" / "phase_1c2" / "validation_summary.json", "1c2")
        if s1c1.get("input_dataset_version") != s1b.get("dataset_version") or s1c2.get("dataset_version") != s1b.get("dataset_version"):
            raise ValueError("1d prerequisite mismatch: incompatible dataset versions across 1B/1C.1/1C.2")
        if s1c2.get("reference_id") != s1c1.get("reference_id"):
            raise ValueError("1d prerequisite mismatch: reference_id differs between 1C.1 and 1C.2")


def validate_existing(root: Path | None = None) -> dict[str, Any]:
    """Validate existing analytical outputs and fingerprints without retraining or rebuilding."""
    root = project_root(root)
    started = time.perf_counter()

    # Check Phase 1A CSV exports exist
    outputs_1a = root / "analytics" / "outputs"
    if not (outputs_1a / "data_catalog.csv").is_file():
        raise FileNotFoundError(f"1a: missing {outputs_1a / 'data_catalog.csv'}")

    s1b = _check_summary(root / "analytics" / "phase_1b" / "validation_summary.json", "1b")
    s1c1 = _check_summary(root / "analytics" / "phase_1c1" / "validation_summary.json", "1c1")
    s1c2 = _check_summary(root / "analytics" / "phase_1c2" / "validation_summary.json", "1c2")
    s1d = _check_summary(root / "analytics" / "phase_1d" / "validation_summary.json", "1d")

    dv = s1b["dataset_version"]
    if not (s1c1["input_dataset_version"] == dv and s1c2["dataset_version"] == dv and s1d["dataset_version"] == dv):
        raise ValueError("Dataset version mismatch across existing Phase 1B–1D outputs")
    if not (s1c1["reference_id"] == s1c2["reference_id"] == s1d["reference_id"]):
        raise ValueError("Reference ID mismatch across existing Phase 1C.1–1D outputs")

    # Verify Phase 1D output checksums against output_manifest.json
    manifest_path = root / "analytics" / "phase_1d" / "output_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for fname, meta in manifest["tables"].items():
        fp = root / "analytics" / "phase_1d" / fname
        if not fp.is_file():
            raise FileNotFoundError(f"1d: missing output file {fp}")
        if _sha256(fp) != meta["sha256"]:
            raise ValueError(f"1d: SHA-256 mismatch for {fname}")

    return {
        "mode": "validate_only",
        "status": "passed",
        "root": str(root),
        "dataset_version": dv,
        "reference_id": s1d["reference_id"],
        "scoring_version": s1d["scoring_version"],
        "model_version": s1d["model_version"],
        "explanation_rule_version": s1d["explanation_rule_version"],
        "verified_phase_1d_tables": len(manifest["tables"]),
        "runtime_seconds": round(time.perf_counter() - started, 3),
    }


def run_pipeline(root: Path | None = None, stages: str = "all") -> dict[str, Any]:
    """Run requested analytical stages in strict dependency order, stopping on failure."""
    root = project_root(root)
    selected = _parse_stages(stages)
    runners = {
        "1a": lambda: run_1a(root=root, output=root / "analytics" / "outputs"),
        "1b": lambda: run_1b(root=root, output=root / "analytics" / "phase_1b"),
        "1c1": lambda: run_1c1(root=root, output=root / "analytics" / "phase_1c1"),
        "1c2": lambda: run_1c2(root=root, output=root / "analytics" / "phase_1c2"),
        "1d": lambda: run_1d(root=root, output=root / "analytics" / "phase_1d"),
    }

    report: list[dict[str, Any]] = []
    overall_start = time.perf_counter()
    for stage in selected:
        t0 = time.perf_counter()
        _check_prerequisites(root, stage)
        out_dir = runners[stage]()
        elapsed = round(time.perf_counter() - t0, 3)
        entry = {
            "stage": stage,
            "label": STAGE_LABELS[stage],
            "status": "passed",
            "output": str(out_dir),
            "runtime_seconds": elapsed,
        }
        report.append(entry)
        print(f"[{stage}] PASSED ({elapsed:.2f}s) -> {out_dir}")

    return {
        "mode": "execute",
        "status": "passed",
        "root": str(root),
        "stages": report,
        "total_runtime_seconds": round(time.perf_counter() - overall_start, 3),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="Private authorized data root (defaults to .local-data/)")
    parser.add_argument(
        "--stages",
        default="all",
        help="Comma-separated stages to execute in dependency order (1a,1b,1c1,1c2,1d) or 'all'",
    )
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Validate existing analytical outputs and checksums without rebuilding or retraining",
    )
    args = parser.parse_args()
    result = validate_existing(args.root) if args.validate_only else run_pipeline(args.root, args.stages)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
