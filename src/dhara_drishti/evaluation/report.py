"""MOD-08 paired cost-quality reporting, Pareto frontier, and cross-city transfer tables.

Implements EVALUATION_PROTOCOL.md Sections 1, 7, and 10 and DOC03 MOD-08 outputs:
- Enforces the non-negotiable invariant that computational savings are never serialized
  without paired output-quality metrics.
- Computes Pareto-optimal configurations in (compute_wall_sec, rmse_mmyr) space and
  selects the cheapest passing config (or reports 'No Passing Configuration Found').
- Exports `comparison_table.csv`, `gate_verdict.json`, `transfer_matrix.csv`, and
  per-run YAML records matching EVALUATION_PROTOCOL.md Section 10.3.
"""

from __future__ import annotations

import csv
import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import yaml

from dhara_drishti.evaluation.align import EvaluationContractError
from dhara_drishti.evaluation.gate import (
    GateConfig,
    PairedEvaluationResult,
    build_failed_run_record,
    evaluate_against_baseline,
    evaluate_baseline_reference,
)


@dataclass(frozen=True)
class ParetoSummary:
    """Pareto frontier over (compute_wall_sec, rmse_mmyr) and selected passing run."""

    pareto_experiment_ids: tuple[str, ...]
    dominated_experiment_ids: tuple[str, ...]
    selected_experiment_id: str | None
    selection_status: str


@dataclass(frozen=True)
class EvaluationReport:
    """Output contract passed from MOD-08 to MOD-09 (mapping) and reporting."""

    results: tuple[PairedEvaluationResult, ...]
    pareto: ParetoSummary
    comparison_table_path: Path
    gate_verdict_path: Path
    transfer_matrix_path: Path
    record_yaml_paths: dict[str, Path] = field(default_factory=dict)


def validate_paired_reporting(result: PairedEvaluationResult) -> None:
    """Enforce that COMPLETED evaluations never omit paired cost or quality fields."""
    if result.status == "FAILED":
        return
    if not math.isfinite(result.cost.compute_wall_sec) or result.cost.compute_wall_sec < 0.0:
        raise EvaluationContractError(
            f"Result '{result.experiment_id}' missing finite compute_wall_sec."
        )
    required_quality = {
        "valid_pixel_retention_pct": result.valid_pixel_retention_pct,
        "bias_mmyr": result.bias_mmyr,
        "rmse_mmyr": result.rmse_mmyr,
        "mae_mmyr": result.mae_mmyr,
        "stable_area_std_mmyr": result.stable_area_std_mmyr,
    }
    missing = [k for k, v in required_quality.items() if v is None or not math.isfinite(float(v))]
    if missing:
        raise EvaluationContractError(
            f"Result '{result.experiment_id}' cannot be serialized without paired quality "
            f"metrics; missing/non-finite: {missing}."
        )


def identify_pareto_frontier(results: Sequence[PairedEvaluationResult]) -> ParetoSummary:
    """Compute non-dominated Pareto set in (compute_wall_sec, rmse_mmyr) space."""
    completed_exp = [
        r
        for r in results
        if not r.is_baseline and r.status == "COMPLETED" and r.rmse_mmyr is not None
    ]
    if not completed_exp:
        return ParetoSummary(
            pareto_experiment_ids=(),
            dominated_experiment_ids=(),
            selected_experiment_id=None,
            selection_status="No Passing Configuration Found",
        )

    pareto: list[PairedEvaluationResult] = []
    dominated: list[PairedEvaluationResult] = []

    for cand in completed_exp:
        assert cand.rmse_mmyr is not None
        is_dominated = False
        for other in completed_exp:
            if other is cand:
                continue
            assert other.rmse_mmyr is not None
            no_worse = (
                other.cost.compute_wall_sec <= cand.cost.compute_wall_sec
                and other.rmse_mmyr <= cand.rmse_mmyr
            )
            strictly_better = (
                other.cost.compute_wall_sec < cand.cost.compute_wall_sec
                or other.rmse_mmyr < cand.rmse_mmyr
            )
            if no_worse and strictly_better:
                is_dominated = True
                break
        if is_dominated:
            dominated.append(cand)
        else:
            pareto.append(cand)

    pareto_sorted = sorted(pareto, key=lambda r: (r.cost.compute_wall_sec, r.rmse_mmyr or 0.0))
    passing_pareto = [r for r in pareto_sorted if r.gate_verdict == "PASS"]
    if passing_pareto:
        selected_id: str | None = passing_pareto[0].experiment_id
        status = f"Selected cheapest passing Pareto config: {selected_id}"
    else:
        selected_id = None
        status = "No Passing Configuration Found"

    return ParetoSummary(
        pareto_experiment_ids=tuple(r.experiment_id for r in pareto_sorted),
        dominated_experiment_ids=tuple(r.experiment_id for r in dominated),
        selected_experiment_id=selected_id,
        selection_status=status,
    )


def paired_result_to_yaml_dict(result: PairedEvaluationResult) -> dict[str, Any]:
    """Convert `PairedEvaluationResult` into EVALUATION_PROTOCOL.md Section 10.3 schema."""
    validate_paired_reporting(result)
    return {
        "experiment_id": result.experiment_id,
        "run_id": result.run_id,
        "city_id": result.city_id,
        "config_hash": result.config_hash,
        "baseline_ref_id": result.baseline_ref_id,
        "status": result.status,
        "validation_grade": result.validation_grade,
        "validation_caveat": result.grade_caveat,
        "cache_state": result.cache_state,
        "resampling_method": result.resampling_method,
        "block_spacing_m": result.block_spacing_m,
        "hardware_snapshot": result.cost.hardware_snapshot,
        "varied_parameters": result.varied_parameters,
        "held_constant": result.held_constant,
        "computational_cost": {
            "download_time_sec": result.cost.download_time_sec,
            "compute_wall_sec": result.cost.compute_wall_sec,
            "compute_time_delta_pct_vs_b0": result.compute_time_delta_pct,
            "stage_wall_sec": result.cost.stage_wall_sec,
            "peak_rss_gb": result.cost.peak_rss_gb,
            "peak_rss_delta_pct_vs_b0": result.peak_rss_delta_pct,
            "raw_download_gb": result.cost.raw_download_gb,
            "peak_scratch_gb": result.cost.peak_scratch_gb,
            "retained_output_gb": result.cost.retained_output_gb,
            "cloud_credits_or_cost": result.cost.cloud_credits_or_cost,
        },
        "output_quality_vs_b0": {
            "valid_pixel_retention_pct": result.valid_pixel_retention_pct,
            "mask_diff_pct": result.mask_diff_pct,
            "bias_mmyr": result.bias_mmyr,
            "rmse_mmyr": result.rmse_mmyr,
            "mae_mmyr": result.mae_mmyr,
            "spatial_corr_block_pearson": result.spatial_corr_block_pearson,
            "spatial_corr_block_spearman": result.spatial_corr_block_spearman,
            "n_effective_blocks": result.n_effective_blocks,
            "hotspot_precision": result.hotspot_precision,
            "hotspot_recall": result.hotspot_recall,
            "hotspot_f1": result.hotspot_f1,
            "delta_peak_hotspot_mmyr": result.delta_peak_hotspot_mmyr,
            "median_vel_std_mmyr": result.median_vel_std_mmyr,
            "median_temporal_coherence": result.median_temporal_coherence,
        },
        "independent_checks": {
            "stable_area_std_mmyr": result.stable_area_std_mmyr,
            "b1_hotspot_overlap_status": result.b1_hotspot_overlap_status,
            "asc_desc_consistency_r": result.asc_desc_consistency_r,
            "cgwb_correlation_note": result.cgwb_correlation_note,
            "gnss_rmse_mmyr": result.gnss_rmse_mmyr,
            "gnss_mae_mmyr": result.gnss_mae_mmyr,
        },
        "rule_results": result.rule_results,
        "failed_rules": list(result.failed_rules),
        "gate_verdict": result.gate_verdict,
        "notes": result.notes,
    }


def _fmt_opt(val: float | None, precision: int = 3) -> str:
    if val is None or not math.isfinite(val):
        return "N/A"
    return f"{val:.{precision}f}"


def _fmt_levers(varied: dict[str, Any]) -> str:
    if not varied:
        return "None (Baseline)"
    return "; ".join(f"{k}={v}" for k, v in sorted(varied.items()))


def write_comparison_table_csv(results: Sequence[PairedEvaluationResult], path: Path) -> Path:
    """Write EVALUATION_PROTOCOL.md Section 10.1 paired cost-quality comparison CSV."""
    path.parent.mkdir(parents=True, exist_ok=True)
    headers = [
        "Run ID",
        "City",
        "Varied Lever(s)",
        "Cache State",
        "Download Time (s)",
        "Compute Time (s)",
        "Compute Delta vs B0 (%)",
        "Peak RSS (GB)",
        "RSS Delta vs B0 (%)",
        "Peak Disk (GB)",
        "Coverage Retention (%)",
        "RMSE_B0 (mm/yr)",
        "Bias_B0 (mm/yr)",
        "Spatial r (Block)",
        "Hotspot F1",
        "Delta_Hotspot Peak (mm/yr)",
        "Stable Noise (mm/yr)",
        "Val. Grade",
        "Gate Verdict",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        for r in results:
            validate_paired_reporting(r)
            writer.writerow(
                [
                    r.experiment_id,
                    r.city_id,
                    _fmt_levers(r.varied_parameters),
                    r.cache_state,
                    _fmt_opt(r.cost.download_time_sec, 2),
                    _fmt_opt(r.cost.compute_wall_sec, 2),
                    _fmt_opt(r.compute_time_delta_pct, 2),
                    _fmt_opt(r.cost.peak_rss_gb, 3),
                    _fmt_opt(r.peak_rss_delta_pct, 2),
                    _fmt_opt(r.cost.peak_scratch_gb, 3),
                    _fmt_opt(r.valid_pixel_retention_pct, 2),
                    _fmt_opt(r.rmse_mmyr, 3),
                    _fmt_opt(r.bias_mmyr, 3),
                    _fmt_opt(r.spatial_corr_block_pearson, 4),
                    _fmt_opt(r.hotspot_f1, 4),
                    _fmt_opt(r.delta_peak_hotspot_mmyr, 3),
                    _fmt_opt(r.stable_area_std_mmyr, 3),
                    r.validation_grade,
                    r.gate_verdict,
                ]
            )
    return path


def write_transfer_matrix_csv(results: Sequence[PairedEvaluationResult], path: Path) -> Path:
    """Write per-city cross-city transferability CSV (never averages across cities)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    headers = [
        "city_id",
        "experiment_id",
        "baseline_ref_id",
        "varied_parameters",
        "cache_state",
        "compute_wall_sec",
        "compute_time_delta_pct",
        "peak_rss_gb",
        "valid_pixel_retention_pct",
        "rmse_mmyr",
        "bias_mmyr",
        "spatial_corr_block_pearson",
        "hotspot_f1",
        "delta_peak_hotspot_mmyr",
        "stable_area_std_mmyr",
        "b1_hotspot_overlap_status",
        "validation_grade",
        "gate_verdict",
        "failed_rules",
    ]
    sorted_rows = sorted(results, key=lambda r: (r.city_id, not r.is_baseline, r.experiment_id))
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        for r in sorted_rows:
            validate_paired_reporting(r)
            writer.writerow(
                [
                    r.city_id,
                    r.experiment_id,
                    r.baseline_ref_id,
                    _fmt_levers(r.varied_parameters),
                    r.cache_state,
                    _fmt_opt(r.cost.compute_wall_sec, 2),
                    _fmt_opt(r.compute_time_delta_pct, 2),
                    _fmt_opt(r.cost.peak_rss_gb, 3),
                    _fmt_opt(r.valid_pixel_retention_pct, 2),
                    _fmt_opt(r.rmse_mmyr, 3),
                    _fmt_opt(r.bias_mmyr, 3),
                    _fmt_opt(r.spatial_corr_block_pearson, 4),
                    _fmt_opt(r.hotspot_f1, 4),
                    _fmt_opt(r.delta_peak_hotspot_mmyr, 3),
                    _fmt_opt(r.stable_area_std_mmyr, 3),
                    r.b1_hotspot_overlap_status,
                    r.validation_grade,
                    r.gate_verdict,
                    ";".join(r.failed_rules),
                ]
            )
    return path


def export_evaluation_report(
    results: Sequence[PairedEvaluationResult],
    out_dir: Path | str,
    *,
    gate_config: GateConfig | None = None,
) -> EvaluationReport:
    """Validate and export all MOD-08 artifacts (`comparison_table.csv`, `gate_verdict.json`,
    `transfer_matrix.csv`, and YAML result records) into `out_dir`.
    """
    if not results:
        raise EvaluationContractError("Cannot export EvaluationReport from empty results list.")
    for r in results:
        validate_paired_reporting(r)

    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    records_dir = out_path / "evaluation_records"
    records_dir.mkdir(parents=True, exist_ok=True)

    pareto = identify_pareto_frontier(results)
    comp_csv = write_comparison_table_csv(results, out_path / "comparison_table.csv")
    transfer_csv = write_transfer_matrix_csv(results, out_path / "transfer_matrix.csv")

    yaml_paths: dict[str, Path] = {}
    verdict_entries: list[dict[str, Any]] = []
    for r in results:
        payload = paired_result_to_yaml_dict(r)
        verdict_entries.append(payload)
        safe_city = r.city_id or "unknown_city"
        rec_path = records_dir / f"{safe_city}_{r.experiment_id}.yaml"
        rec_path.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")
        yaml_paths[f"{safe_city}:{r.experiment_id}"] = rec_path

    gate_payload: dict[str, Any] = {
        "gate_config": {
            "status": gate_config.status if gate_config else "UNKNOWN",
            "min_coverage_pct": gate_config.min_coverage_pct if gate_config else None,
            "max_rmse_mmyr": gate_config.max_rmse_mmyr if gate_config else None,
            "max_abs_bias_mmyr": gate_config.max_abs_bias_mmyr if gate_config else None,
            "min_spatial_r": gate_config.min_spatial_r if gate_config else None,
            "min_hotspot_f1": gate_config.min_hotspot_f1 if gate_config else None,
            "block_spacing_m": gate_config.block_spacing_m if gate_config else None,
            "hotspot_threshold_mmyr": gate_config.hotspot_threshold_mmyr if gate_config else None,
        },
        "pareto": {
            "pareto_experiment_ids": list(pareto.pareto_experiment_ids),
            "dominated_experiment_ids": list(pareto.dominated_experiment_ids),
            "selected_experiment_id": pareto.selected_experiment_id,
            "selection_status": pareto.selection_status,
        },
        "runs": verdict_entries,
    }
    verdict_path = out_path / "gate_verdict.json"
    verdict_path.write_text(json.dumps(gate_payload, indent=2), encoding="utf-8")

    return EvaluationReport(
        results=tuple(results),
        pareto=pareto,
        comparison_table_path=comp_csv,
        gate_verdict_path=verdict_path,
        transfer_matrix_path=transfer_csv,
        record_yaml_paths=yaml_paths,
    )


def evaluate_sweep_batch(
    baseline: Any,
    candidates: Sequence[Any],
    gate: GateConfig,
    out_dir: Path | str,
    *,
    record_failed_candidates: bool = True,
    **check_kwargs: Any,
) -> EvaluationReport:
    """Evaluate baseline `B0` plus a sequence of candidate sweep runs and export MOD-08 report."""
    gate.validate_locked()
    b0_record = evaluate_baseline_reference(
        baseline,
        block_spacing_m=gate.block_spacing_m,
        stable_mask=check_kwargs.get("stable_mask_b0"),
        b1_zones=check_kwargs.get("b1_zones", ()),
        gnss_stations=check_kwargs.get("gnss_stations", ()),
        station_utm_xy=check_kwargs.get("station_utm_xy"),
        incidence_deg=float(check_kwargs.get("incidence_deg", 39.0)),
        heading_deg=float(check_kwargs.get("heading_deg", -13.0)),
        asc_or_desc_partner=check_kwargs.get("asc_or_desc_partner"),
        well_utm_xy=check_kwargs.get("well_utm_xy"),
        well_head_trend_mbgl_yr=check_kwargs.get("well_head_trend_mbgl_yr"),
        has_b2_check=bool(check_kwargs.get("has_b2_check", False)),
    )

    records: list[PairedEvaluationResult] = [b0_record]
    for cand in candidates:
        status = getattr(cand, "status", None) if not isinstance(cand, dict) else cand.get("status")
        manifest = (
            getattr(cand, "deformation_manifest", None)
            if not isinstance(cand, dict)
            else cand.get("deformation_manifest")
        )
        if record_failed_candidates and (status == "FAILED" or manifest is None):
            records.append(
                build_failed_run_record(baseline, cand, block_spacing_m=gate.block_spacing_m)
            )
            continue
        records.append(evaluate_against_baseline(baseline, cand, gate, **check_kwargs))

    return export_evaluation_report(records, out_dir, gate_config=gate)
