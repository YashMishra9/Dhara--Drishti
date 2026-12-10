"""MOD-08 pre-registered quality-gate evaluator and paired cost-quality enforcement.

Implements EVALUATION_PROTOCOL.md Sections 2.5, 3, 6, and 9:
- Loads and validates `configs/gates/quality_gate.yaml` (`GateConfig`).
- Refuses to issue `PASS` verdicts when thresholds are `TO_BE_DEFINED_AFTER_BASELINE`.
- Enforces invariant checks (`city_id`, geometry, track, dates, reference point) and the
  non-negotiable rule that cost savings never appear without paired quality metrics.
- Evaluates the 5 pre-registered gate conditions (`coverage`, `rmse`, `bias`,
  `spatial_and_hotspot`, `independent_sanity`) and produces `PairedEvaluationResult`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Sequence

import numpy as np
import yaml

from dhara_drishti.evaluation.align import (
    AlignedPairGrids,
    EvaluationContractError,
    RasterGrid,
    align_baseline_and_candidate,
    grid_from_manifest,
)
from dhara_drishti.evaluation.checks import (
    BaselineSignalStats,
    GnssVelocityEstimate,
    IndependentChecksReport,
    PublishedHotspotZone,
    compute_stable_area_noise,
    run_independent_checks,
)
from dhara_drishti.evaluation.metrics import (
    BulkAgreementMetrics,
    HotspotMetrics,
    SpatialBlockMetrics,
    compute_bulk_metrics,
    compute_hotspot_metrics,
    compute_spatial_block_metrics,
)

UNSET_GATE_MARKER = "TO_BE_DEFINED_AFTER_BASELINE"


class GateConfigError(EvaluationContractError):
    """Raised when quality-gate configuration is missing, uncalibrated, or invalid."""


@dataclass(frozen=True)
class GateConfig:
    """Pre-registered numerical quality-gate thresholds (locked in PH-06)."""

    status: Literal["TO_BE_DEFINED_AFTER_BASELINE", "LOCKED"] = UNSET_GATE_MARKER
    min_coverage_pct: float | None = None
    max_rmse_mmyr: float | None = None
    max_abs_bias_mmyr: float | None = None
    min_spatial_r: float | None = None
    min_hotspot_f1: float | None = None
    max_stable_std_mmyr: float | None = None
    max_stable_std_ratio: float | None = 1.5
    require_b1_non_fail: bool = True
    block_spacing_m: float = 500.0
    hotspot_threshold_mmyr: float = 10.0
    min_valid_subpixel_fraction: float = 0.5
    notes: str = ""

    def validate_locked(self) -> None:
        """Ensure gate thresholds are locked and physically valid before evaluating sweeps."""
        if self.status != "LOCKED":
            raise GateConfigError(
                "Quality gate status is 'TO_BE_DEFINED_AFTER_BASELINE'; lock numerical "
                "thresholds in PH-06 before running gate evaluations."
            )
        required = {
            "min_coverage_pct": self.min_coverage_pct,
            "max_rmse_mmyr": self.max_rmse_mmyr,
            "max_abs_bias_mmyr": self.max_abs_bias_mmyr,
            "min_spatial_r": self.min_spatial_r,
            "min_hotspot_f1": self.min_hotspot_f1,
        }
        missing = [k for k, v in required.items() if v is None]
        if missing:
            raise GateConfigError(f"Locked GateConfig is missing threshold(s): {missing}.")
        assert self.min_coverage_pct is not None
        assert self.max_rmse_mmyr is not None
        assert self.max_abs_bias_mmyr is not None
        assert self.min_spatial_r is not None
        assert self.min_hotspot_f1 is not None

        if not (0.0 <= self.min_coverage_pct <= 100.0):
            raise GateConfigError(
                f"min_coverage_pct must be in [0, 100]; got {self.min_coverage_pct}."
            )
        if self.max_rmse_mmyr <= 0.0:
            raise GateConfigError(f"max_rmse_mmyr must be > 0; got {self.max_rmse_mmyr}.")
        if self.max_abs_bias_mmyr <= 0.0:
            raise GateConfigError(f"max_abs_bias_mmyr must be > 0; got {self.max_abs_bias_mmyr}.")
        if not (-1.0 <= self.min_spatial_r <= 1.0):
            raise GateConfigError(f"min_spatial_r must be in [-1, 1]; got {self.min_spatial_r}.")
        if not (0.0 <= self.min_hotspot_f1 <= 1.0):
            raise GateConfigError(f"min_hotspot_f1 must be in [0, 1]; got {self.min_hotspot_f1}.")
        if self.max_stable_std_mmyr is not None and self.max_stable_std_mmyr <= 0.0:
            raise GateConfigError(
                f"max_stable_std_mmyr must be > 0; got {self.max_stable_std_mmyr}."
            )
        if self.max_stable_std_ratio is not None and self.max_stable_std_ratio <= 0.0:
            raise GateConfigError(
                f"max_stable_std_ratio must be > 0; got {self.max_stable_std_ratio}."
            )
        if self.block_spacing_m <= 0.0 or self.hotspot_threshold_mmyr <= 0.0:
            raise GateConfigError("block_spacing_m and hotspot_threshold_mmyr must be > 0.")


def _parse_optional_float(val: Any) -> float | None:
    if (
        val is None
        or val == UNSET_GATE_MARKER
        or str(val).strip().upper() in ("TBD", "NONE", "NULL", "")
    ):
        return None
    return float(val)


def load_gate_config(path: Path | str) -> GateConfig:
    """Load `GateConfig` from a YAML file (`configs/gates/quality_gate.yaml`)."""
    gate_path = Path(path)
    if not gate_path.exists():
        raise GateConfigError(f"Gate config file not found: {gate_path}")
    raw = yaml.safe_load(gate_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise GateConfigError(
            f"Expected mapping in gate YAML {gate_path}; got {type(raw).__name__}."
        )

    status_raw = str(raw.get("status", UNSET_GATE_MARKER)).strip()
    status: Literal["TO_BE_DEFINED_AFTER_BASELINE", "LOCKED"] = (
        "LOCKED" if status_raw == "LOCKED" else UNSET_GATE_MARKER
    )
    cfg = GateConfig(
        status=status,
        min_coverage_pct=_parse_optional_float(raw.get("min_coverage_pct")),
        max_rmse_mmyr=_parse_optional_float(raw.get("max_rmse_mmyr")),
        max_abs_bias_mmyr=_parse_optional_float(raw.get("max_abs_bias_mmyr")),
        min_spatial_r=_parse_optional_float(raw.get("min_spatial_r")),
        min_hotspot_f1=_parse_optional_float(raw.get("min_hotspot_f1")),
        max_stable_std_mmyr=_parse_optional_float(raw.get("max_stable_std_mmyr")),
        max_stable_std_ratio=_parse_optional_float(raw.get("max_stable_std_ratio", 1.5)),
        require_b1_non_fail=bool(raw.get("require_b1_non_fail", True)),
        block_spacing_m=float(raw.get("block_spacing_m", 500.0)),
        hotspot_threshold_mmyr=float(raw.get("hotspot_threshold_mmyr", 10.0)),
        min_valid_subpixel_fraction=float(raw.get("min_valid_subpixel_fraction", 0.5)),
        notes=str(raw.get("notes", "")),
    )
    if cfg.status == "LOCKED":
        cfg.validate_locked()
    return cfg


def calibrate_gate_from_baseline(
    baseline_stats: BaselineSignalStats,
    *,
    min_coverage_pct: float = 85.0,
    rmse_sigma_multiplier: float = 1.75,
    bias_sigma_multiplier: float = 0.6,
    min_spatial_r: float = 0.90,
    min_hotspot_f1: float = 0.85,
    max_stable_std_ratio: float = 1.5,
    block_spacing_m: float = 500.0,
    hotspot_threshold_mmyr: float | None = None,
) -> GateConfig:
    """Anchor GateConfig thresholds to measured B0 stable-area noise floor (PH-06 procedure)."""
    sigma = baseline_stats.stable_area_std_mmyr
    if sigma <= 0.0:
        raise GateConfigError("Baseline stable_area_std_mmyr must be > 0 to calibrate gate.")
    t_sub = (
        hotspot_threshold_mmyr
        if hotspot_threshold_mmyr is not None
        else max(3.0 * sigma, 0.25 * abs(baseline_stats.p5_mmyr))
    )
    cfg = GateConfig(
        status="LOCKED",
        min_coverage_pct=min_coverage_pct,
        max_rmse_mmyr=rmse_sigma_multiplier * sigma,
        max_abs_bias_mmyr=bias_sigma_multiplier * sigma,
        min_spatial_r=min_spatial_r,
        min_hotspot_f1=min_hotspot_f1,
        max_stable_std_mmyr=max_stable_std_ratio * sigma,
        max_stable_std_ratio=max_stable_std_ratio,
        require_b1_non_fail=True,
        block_spacing_m=block_spacing_m,
        hotspot_threshold_mmyr=t_sub,
        notes=f"Calibrated in PH-06 from B0 sigma_stable={sigma:.3f} mm/yr.",
    )
    cfg.validate_locked()
    return cfg


@dataclass(frozen=True)
class CostSummary:
    """Normalized computational resource summary extracted from MOD-02 CostLedger."""

    download_time_sec: float
    compute_wall_sec: float
    stage_wall_sec: dict[str, float] = field(default_factory=dict)
    peak_rss_gb: float = 0.0
    raw_download_gb: float = 0.0
    peak_scratch_gb: float = 0.0
    retained_output_gb: float = 0.0
    cloud_credits_or_cost: float = 0.0
    hardware_snapshot: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PairedEvaluationResult:
    """Complete paired cost-plus-quality record for one run (B0 or EXP-*)."""

    run_id: str
    experiment_id: str
    city_id: str
    config_hash: str
    baseline_ref_id: str
    is_baseline: bool
    status: Literal["COMPLETED", "FAILED"]
    cache_state: str
    resampling_method: str
    block_spacing_m: float
    varied_parameters: dict[str, Any]
    held_constant: dict[str, Any]
    cost: CostSummary
    compute_time_delta_pct: float | None
    peak_rss_delta_pct: float | None
    valid_pixel_retention_pct: float | None
    mask_diff_pct: float | None
    bias_mmyr: float | None
    rmse_mmyr: float | None
    mae_mmyr: float | None
    spatial_corr_block_pearson: float | None
    spatial_corr_block_spearman: float | None
    n_effective_blocks: int | None
    hotspot_precision: float | None
    hotspot_recall: float | None
    hotspot_f1: float | None
    delta_peak_hotspot_mmyr: float | None
    median_vel_std_mmyr: float | None
    median_temporal_coherence: float | None
    stable_area_std_mmyr: float | None
    b1_hotspot_overlap_status: str
    asc_desc_consistency_r: float | None
    cgwb_correlation_note: str
    gnss_rmse_mmyr: float | None
    gnss_mae_mmyr: float | None
    validation_grade: Literal["A", "B", "C"]
    grade_caveat: str
    rule_results: dict[str, bool] = field(default_factory=dict)
    failed_rules: tuple[str, ...] = field(default_factory=tuple)
    gate_verdict: Literal["BASELINE", "PASS", "FAIL"] = "FAIL"
    notes: str = ""


def _get_field(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def extract_cost_summary(run_result: Any) -> CostSummary:
    """Extract MOD-02 cost telemetry from `ExperimentRunResult`, strictly separating download."""
    ledger = _get_field(run_result, "cost_ledger", None)
    if ledger is None:
        raise EvaluationContractError(
            f"Run '{_get_field(run_result, 'run_id', 'unknown')}' is missing `cost_ledger`; "
            "quality evaluation without paired cost telemetry violates protocol."
        )

    stage_map_raw = _get_field(ledger, "stage_wall_sec", None)
    stages_list = _get_field(ledger, "stages", None)
    stage_wall_sec: dict[str, float] = {}
    if isinstance(stage_map_raw, dict):
        stage_wall_sec = {str(k): float(v) for k, v in stage_map_raw.items()}
    elif isinstance(stages_list, (list, tuple)):
        for st in stages_list:
            sname = str(_get_field(st, "stage_name", "unknown"))
            swall = float(_get_field(st, "wall_sec", 0.0))
            stage_wall_sec[sname] = stage_wall_sec.get(sname, 0.0) + swall

    download_time = _get_field(ledger, "download_time_sec", None)
    if download_time is None:
        download_time = sum(
            v for k, v in stage_wall_sec.items() if "acq" in k.lower() or "download" in k.lower()
        )

    compute_wall = _get_field(ledger, "compute_wall_sec", None)
    if compute_wall is None:
        compute_wall = _get_field(ledger, "total_compute_wall_sec", None)
    if compute_wall is None and stage_wall_sec:
        compute_wall = sum(
            v
            for k, v in stage_wall_sec.items()
            if "acq" not in k.lower() and "download" not in k.lower()
        )
    if compute_wall is None:
        raise EvaluationContractError(
            f"Run '{_get_field(run_result, 'run_id', 'unknown')}' CostLedger lacks `compute_wall_sec`."
        )
    compute_wall_f = float(compute_wall)
    if compute_wall_f < 0.0 or not math.isfinite(compute_wall_f):
        raise EvaluationContractError(f"Invalid compute_wall_sec={compute_wall_f}.")

    peak_rss = float(_get_field(ledger, "peak_rss_gb", 0.0) or 0.0)
    raw_dl = float(_get_field(ledger, "raw_download_gb", 0.0) or 0.0)
    peak_scratch = float(_get_field(ledger, "peak_scratch_gb", 0.0) or 0.0)
    retained = float(_get_field(ledger, "retained_output_gb", 0.0) or 0.0)
    credits = float(_get_field(ledger, "cloud_credits_or_cost", 0.0) or 0.0)
    hw = dict(_get_field(ledger, "hardware_snapshot", {}) or {})

    return CostSummary(
        download_time_sec=float(download_time or 0.0),
        compute_wall_sec=compute_wall_f,
        stage_wall_sec=stage_wall_sec,
        peak_rss_gb=peak_rss,
        raw_download_gb=raw_dl,
        peak_scratch_gb=peak_scratch,
        retained_output_gb=retained,
        cloud_credits_or_cost=credits,
        hardware_snapshot=hw,
    )


def _check_run_completed(run_result: Any, role: str) -> Any:
    if run_result is None:
        raise EvaluationContractError(f"Missing {role} ExperimentRunResult.")
    status = str(_get_field(run_result, "status", ""))
    run_id = str(_get_field(run_result, "run_id", "unknown"))
    if status != "COMPLETED":
        raise EvaluationContractError(
            f"{role} run '{run_id}' has status='{status}' (expected 'COMPLETED')."
        )
    manifest = _get_field(run_result, "deformation_manifest", None)
    if manifest is None:
        raise EvaluationContractError(f"{role} run '{run_id}' is missing `deformation_manifest`.")
    return manifest


def _check_held_invariants(baseline: Any, candidate: Any) -> dict[str, Any]:
    """Verify baseline and candidate share city_id and held-constant study invariants."""
    b_city = str(_get_field(baseline, "city_id", ""))
    c_city = str(_get_field(candidate, "city_id", ""))
    if not b_city or b_city != c_city:
        raise EvaluationContractError(
            f"City mismatch between baseline ('{b_city}') and candidate ('{c_city}')."
        )

    b_held = dict(_get_field(baseline, "held_constant", {}) or {})
    c_held = dict(_get_field(candidate, "held_constant", {}) or {})
    for key in ("track", "relative_orbit", "direction", "date_range", "reference_point_latlon"):
        if key in b_held and key in c_held and b_held[key] != c_held[key]:
            raise EvaluationContractError(
                f"Held-constant invariant '{key}' differs between baseline ({b_held[key]}) "
                f"and candidate ({c_held[key]})."
            )
    return c_held or b_held


def evaluate_baseline_reference(
    baseline: Any,
    *,
    block_spacing_m: float = 500.0,
    stable_mask: np.ndarray | None = None,
    b1_zones: Sequence[PublishedHotspotZone] = (),
    gnss_stations: Sequence[GnssVelocityEstimate] = (),
    station_utm_xy: dict[str, tuple[float, float]] | None = None,
    incidence_deg: float = 39.0,
    heading_deg: float = -13.0,
    asc_or_desc_partner: RasterGrid | None = None,
    well_utm_xy: dict[str, tuple[float, float]] | None = None,
    well_head_trend_mbgl_yr: dict[str, float] | None = None,
    has_b2_check: bool = False,
) -> PairedEvaluationResult:
    """Package the baseline `B0` run as a reference `PairedEvaluationResult` (`verdict='BASELINE'`)."""
    b0_manifest = _check_run_completed(baseline, "baseline")
    b0_grid = grid_from_manifest(b0_manifest)
    cost = extract_cost_summary(baseline)

    checks = run_independent_checks(
        b0_grid,
        stable_mask=stable_mask,
        b1_zones=b1_zones,
        gnss_stations=gnss_stations,
        station_utm_xy=station_utm_xy,
        incidence_deg=incidence_deg,
        heading_deg=heading_deg,
        asc_or_desc_partner=asc_or_desc_partner,
        well_utm_xy=well_utm_xy,
        well_head_trend_mbgl_yr=well_head_trend_mbgl_yr,
        has_b2_check=has_b2_check,
    )

    med_std: float | None = None
    if b0_grid.std_err is not None:
        vals = b0_grid.std_err[b0_grid.effective_mask]
        finite_vals = vals[np.isfinite(vals)]
        if finite_vals.size > 0:
            med_std = float(np.median(finite_vals))

    med_coh: float | None = None
    if b0_grid.temporal_coherence is not None:
        cvals = b0_grid.temporal_coherence[b0_grid.effective_mask]
        finite_c = cvals[np.isfinite(cvals)]
        if finite_c.size > 0:
            med_coh = float(np.median(finite_c))

    exp_id = str(_get_field(baseline, "experiment_id", "B0"))
    return PairedEvaluationResult(
        run_id=str(_get_field(baseline, "run_id", exp_id)),
        experiment_id=exp_id,
        city_id=str(_get_field(baseline, "city_id", "")),
        config_hash=str(_get_field(baseline, "config_hash", "")),
        baseline_ref_id=exp_id,
        is_baseline=True,
        status="COMPLETED",
        cache_state=str(_get_field(baseline, "cache_state", "cold")),
        resampling_method="block_average",
        block_spacing_m=block_spacing_m,
        varied_parameters={},
        held_constant=dict(_get_field(baseline, "held_constant", {}) or {}),
        cost=cost,
        compute_time_delta_pct=0.0,
        peak_rss_delta_pct=0.0,
        valid_pixel_retention_pct=100.0,
        mask_diff_pct=0.0,
        bias_mmyr=0.0,
        rmse_mmyr=0.0,
        mae_mmyr=0.0,
        spatial_corr_block_pearson=1.0,
        spatial_corr_block_spearman=1.0,
        n_effective_blocks=None,
        hotspot_precision=1.0,
        hotspot_recall=1.0,
        hotspot_f1=1.0,
        delta_peak_hotspot_mmyr=0.0,
        median_vel_std_mmyr=med_std,
        median_temporal_coherence=med_coh,
        stable_area_std_mmyr=checks.stable_area.stable_area_std_mmyr,
        b1_hotspot_overlap_status=checks.b1_report.status,
        asc_desc_consistency_r=checks.asc_desc_result.asc_desc_consistency_r
        if checks.asc_desc_result
        else None,
        cgwb_correlation_note=checks.cgwb_result.cgwb_correlation_note
        if checks.cgwb_result
        else "N/A",
        gnss_rmse_mmyr=checks.gnss_result.gnss_rmse_mmyr if checks.gnss_result else None,
        gnss_mae_mmyr=checks.gnss_result.gnss_mae_mmyr if checks.gnss_result else None,
        validation_grade=checks.validation_grade,
        grade_caveat=checks.grade_caveat,
        rule_results={},
        failed_rules=(),
        gate_verdict="BASELINE",
        notes="Un-optimised baseline B0 reference.",
    )


def evaluate_against_baseline(
    baseline: Any,
    candidate: Any,
    gate: GateConfig,
    *,
    aoi_mask_b0: np.ndarray | None = None,
    stable_mask_cand: np.ndarray | None = None,
    stable_mask_b0: np.ndarray | None = None,
    hotspot_masks_fine: dict[str, np.ndarray] | None = None,
    b1_zones: Sequence[PublishedHotspotZone] = (),
    gnss_stations: Sequence[GnssVelocityEstimate] = (),
    station_utm_xy: dict[str, tuple[float, float]] | None = None,
    incidence_deg: float = 39.0,
    heading_deg: float = -13.0,
    asc_or_desc_partner: RasterGrid | None = None,
    well_utm_xy: dict[str, tuple[float, float]] | None = None,
    well_head_trend_mbgl_yr: dict[str, float] | None = None,
    has_b2_check: bool = False,
) -> PairedEvaluationResult:
    """Align candidate vs B0, compute paired cost-quality metrics, and evaluate frozen GateConfig."""
    gate.validate_locked()

    b0_manifest = _check_run_completed(baseline, "baseline")
    cand_manifest = _check_run_completed(candidate, "candidate")
    held_constant = _check_held_invariants(baseline, candidate)

    b0_cost = extract_cost_summary(baseline)
    cand_cost = extract_cost_summary(candidate)

    b0_grid = grid_from_manifest(b0_manifest)
    cand_grid = grid_from_manifest(cand_manifest)

    aligned: AlignedPairGrids = align_baseline_and_candidate(
        b0_grid,
        cand_grid,
        aoi_mask_b0=aoi_mask_b0,
        min_valid_fraction=gate.min_valid_subpixel_fraction,
    )

    bulk: BulkAgreementMetrics = compute_bulk_metrics(aligned)
    block: SpatialBlockMetrics = compute_spatial_block_metrics(
        aligned,
        block_spacing_m=gate.block_spacing_m,
        min_block_valid_fraction=gate.min_valid_subpixel_fraction,
    )
    hotspot: HotspotMetrics = compute_hotspot_metrics(
        aligned,
        hotspot_threshold_mmyr=gate.hotspot_threshold_mmyr,
        hotspot_masks_fine=hotspot_masks_fine,
    )

    b0_stable = compute_stable_area_noise(b0_grid.values, b0_grid.effective_mask, stable_mask_b0)
    cand_checks: IndependentChecksReport = run_independent_checks(
        cand_grid,
        stable_mask=stable_mask_cand,
        b1_zones=b1_zones,
        gnss_stations=gnss_stations,
        station_utm_xy=station_utm_xy,
        incidence_deg=incidence_deg,
        heading_deg=heading_deg,
        asc_or_desc_partner=asc_or_desc_partner,
        well_utm_xy=well_utm_xy,
        well_head_trend_mbgl_yr=well_head_trend_mbgl_yr,
        has_b2_check=has_b2_check,
    )

    # Evaluate the 5 pre-registered gate conditions (EVALUATION_PROTOCOL.md Section 9)
    assert gate.min_coverage_pct is not None
    assert gate.max_rmse_mmyr is not None
    assert gate.max_abs_bias_mmyr is not None
    assert gate.min_spatial_r is not None
    assert gate.min_hotspot_f1 is not None

    rule_coverage = aligned.valid_pixel_retention_pct >= gate.min_coverage_pct
    rule_rmse = bulk.rmse_mmyr <= gate.max_rmse_mmyr
    rule_bias = abs(bulk.bias_mmyr) <= gate.max_abs_bias_mmyr
    rule_spatial_r = block.pearson_r is not None and block.pearson_r >= gate.min_spatial_r
    rule_hotspot_f1 = hotspot.f1 is not None and hotspot.f1 >= gate.min_hotspot_f1
    rule_spatial_and_hotspot = rule_spatial_r and rule_hotspot_f1

    cand_stable_std = cand_checks.stable_area.stable_area_std_mmyr
    stable_ok = True
    if gate.max_stable_std_mmyr is not None:
        stable_ok = stable_ok and (cand_stable_std <= gate.max_stable_std_mmyr)
    if gate.max_stable_std_ratio is not None and b0_stable.stable_area_std_mmyr > 0.0:
        stable_ok = stable_ok and (
            cand_stable_std <= gate.max_stable_std_ratio * b0_stable.stable_area_std_mmyr
        )
    b1_ok = (not gate.require_b1_non_fail) or (cand_checks.b1_report.status != "FAIL")
    rule_sanity = stable_ok and b1_ok

    rule_results = {
        "coverage": rule_coverage,
        "rmse": rule_rmse,
        "bias": rule_bias,
        "spatial_and_hotspot": rule_spatial_and_hotspot,
        "independent_sanity": rule_sanity,
    }
    failed_rules = tuple(k for k, passed in rule_results.items() if not passed)
    verdict: Literal["PASS", "FAIL"] = "PASS" if not failed_rules else "FAIL"

    compute_delta_pct = (
        100.0 * (cand_cost.compute_wall_sec - b0_cost.compute_wall_sec) / b0_cost.compute_wall_sec
        if b0_cost.compute_wall_sec > 0.0
        else None
    )
    rss_delta_pct = (
        100.0 * (cand_cost.peak_rss_gb - b0_cost.peak_rss_gb) / b0_cost.peak_rss_gb
        if b0_cost.peak_rss_gb > 0.0
        else None
    )

    varied_params = dict(_get_field(candidate, "varied_parameters", {}) or {})
    notes_parts: list[str] = []
    if block.status != "OK":
        notes_parts.append(f"block_stats={block.status}")
    if hotspot.status != "OK":
        notes_parts.append(f"hotspot_cls={hotspot.status}")
    if failed_rules:
        notes_parts.append(f"failed_rules={','.join(failed_rules)}")

    return PairedEvaluationResult(
        run_id=str(_get_field(candidate, "run_id", _get_field(candidate, "experiment_id", "EXP"))),
        experiment_id=str(_get_field(candidate, "experiment_id", "EXP")),
        city_id=str(_get_field(candidate, "city_id", "")),
        config_hash=str(_get_field(candidate, "config_hash", "")),
        baseline_ref_id=str(_get_field(baseline, "experiment_id", "B0")),
        is_baseline=False,
        status="COMPLETED",
        cache_state=str(_get_field(candidate, "cache_state", "cold")),
        resampling_method=aligned.resampling_method,
        block_spacing_m=block.block_spacing_m,
        varied_parameters=varied_params,
        held_constant=held_constant,
        cost=cand_cost,
        compute_time_delta_pct=compute_delta_pct,
        peak_rss_delta_pct=rss_delta_pct,
        valid_pixel_retention_pct=aligned.valid_pixel_retention_pct,
        mask_diff_pct=aligned.mask_diff_pct,
        bias_mmyr=bulk.bias_mmyr,
        rmse_mmyr=bulk.rmse_mmyr,
        mae_mmyr=bulk.mae_mmyr,
        spatial_corr_block_pearson=block.pearson_r,
        spatial_corr_block_spearman=block.spearman_rho,
        n_effective_blocks=block.n_effective_blocks,
        hotspot_precision=hotspot.precision,
        hotspot_recall=hotspot.recall,
        hotspot_f1=hotspot.f1,
        delta_peak_hotspot_mmyr=hotspot.delta_peak_hotspot_mmyr,
        median_vel_std_mmyr=bulk.median_vel_std_mmyr,
        median_temporal_coherence=bulk.median_temporal_coherence,
        stable_area_std_mmyr=cand_stable_std,
        b1_hotspot_overlap_status=cand_checks.b1_report.status,
        asc_desc_consistency_r=cand_checks.asc_desc_result.asc_desc_consistency_r
        if cand_checks.asc_desc_result
        else None,
        cgwb_correlation_note=cand_checks.cgwb_result.cgwb_correlation_note
        if cand_checks.cgwb_result
        else "N/A",
        gnss_rmse_mmyr=cand_checks.gnss_result.gnss_rmse_mmyr if cand_checks.gnss_result else None,
        gnss_mae_mmyr=cand_checks.gnss_result.gnss_mae_mmyr if cand_checks.gnss_result else None,
        validation_grade=cand_checks.validation_grade,
        grade_caveat=cand_checks.grade_caveat,
        rule_results=rule_results,
        failed_rules=failed_rules,
        gate_verdict=verdict,
        notes="; ".join(notes_parts),
    )


def build_failed_run_record(
    baseline: Any, candidate: Any, *, block_spacing_m: float = 500.0
) -> PairedEvaluationResult:
    """Record a FAILED candidate run explicitly as `FAIL` without fabricating zero-filled metrics."""
    b0_id = str(_get_field(baseline, "experiment_id", "B0"))
    cand_id = str(_get_field(candidate, "experiment_id", "EXP"))
    run_id = str(_get_field(candidate, "run_id", cand_id))
    err_msg = str(_get_field(candidate, "error_message", "Run failed before deformation export."))
    failed_stage = _get_field(candidate, "failed_stage", None)
    try:
        cost = extract_cost_summary(candidate)
    except EvaluationContractError:
        cost = CostSummary(download_time_sec=0.0, compute_wall_sec=0.0)

    return PairedEvaluationResult(
        run_id=run_id,
        experiment_id=cand_id,
        city_id=str(_get_field(candidate, "city_id", _get_field(baseline, "city_id", ""))),
        config_hash=str(_get_field(candidate, "config_hash", "")),
        baseline_ref_id=b0_id,
        is_baseline=False,
        status="FAILED",
        cache_state=str(_get_field(candidate, "cache_state", "cold")),
        resampling_method="none",
        block_spacing_m=block_spacing_m,
        varied_parameters=dict(_get_field(candidate, "varied_parameters", {}) or {}),
        held_constant=dict(_get_field(candidate, "held_constant", {}) or {}),
        cost=cost,
        compute_time_delta_pct=None,
        peak_rss_delta_pct=None,
        valid_pixel_retention_pct=None,
        mask_diff_pct=None,
        bias_mmyr=None,
        rmse_mmyr=None,
        mae_mmyr=None,
        spatial_corr_block_pearson=None,
        spatial_corr_block_spearman=None,
        n_effective_blocks=None,
        hotspot_precision=None,
        hotspot_recall=None,
        hotspot_f1=None,
        delta_peak_hotspot_mmyr=None,
        median_vel_std_mmyr=None,
        median_temporal_coherence=None,
        stable_area_std_mmyr=None,
        b1_hotspot_overlap_status="FAIL",
        asc_desc_consistency_r=None,
        cgwb_correlation_note="N/A",
        gnss_rmse_mmyr=None,
        gnss_mae_mmyr=None,
        validation_grade="C",
        grade_caveat="Run FAILED; no valid deformation map produced.",
        rule_results={"run_completed": False},
        failed_rules=("run_completed",),
        gate_verdict="FAIL",
        notes=f"FAILED at stage={failed_stage}: {err_msg}",
    )
