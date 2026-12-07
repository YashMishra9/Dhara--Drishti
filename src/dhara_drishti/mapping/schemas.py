"""Typed contracts, validation helpers, and telemetry adapters for MOD-09 (mapping).

Provides structural protocols and normalization helpers so MOD-09 interoperates
cleanly with MOD-01 (config), MOD-02 (telemetry), MOD-06 (DeformationProductManifest),
and MOD-08 (PairedEvaluationResult) while remaining unit-testable independently.
"""

from __future__ import annotations

import logging
import os
import tempfile
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterator, Literal, Mapping, Protocol, Sequence, runtime_checkable

import numpy as np

LOGGER = logging.getLogger("dhara_drishti.mapping")


def ensure_writable_mplconfigdir() -> Path:
    """Ensure Matplotlib uses a writable config/cache directory in restricted environments."""
    existing = os.environ.get("MPLCONFIGDIR")
    if existing:
        target = Path(existing)
        target.mkdir(parents=True, exist_ok=True)
        return target
    default_dir = Path.home() / ".matplotlib"
    try:
        default_dir.mkdir(parents=True, exist_ok=True)
        probe = default_dir / ".write_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return default_dir
    except OSError:
        fallback = Path(tempfile.gettempdir()) / "dhara_drishti_mpl"
        fallback.mkdir(parents=True, exist_ok=True)
        os.environ["MPLCONFIGDIR"] = str(fallback)
        return fallback

ValidationGrade = Literal["A", "B", "C", "UNGRADED"]

GRADE_DISCLAIMERS: dict[str, str] = {
    "A": (
        "Grade A (Direct Geodetic): Validated against time-overlapping LOS-projected GNSS "
        "or levelling alongside B0; note point-to-pixel footprint differences."
    ),
    "B": (
        "Grade B (Multi-Proxy Cross-Check): No direct GNSS truth confirmed; consistency "
        "reflects multi-geometry/external InSAR or hydrological cross-checks and B0."
    ),
    "C": (
        "Grade C (Baseline + Literature Sanity Only): No independent geodetic truth available; "
        "quality metrics reflect consistency with conventional baseline B0 and published "
        "InSAR studies, not absolute accuracy."
    ),
    "UNGRADED": (
        "Ungraded product: Independent geodetic evaluation has not been attached; do not "
        "interpret as absolute ground-truth accuracy."
    ),
}


class MappingError(RuntimeError):
    """Raised when MOD-09 input geometry, CRS, valid masks, or paired metrics are invalid."""


@runtime_checkable
class DeformationProductLike(Protocol):
    """Structural contract matching MOD-06's `DeformationProductManifest`."""

    run_id: str
    city_id: str
    experiment_id: str
    config_hash: str
    geometry: str
    units: str
    epoch_dates: tuple[date, ...] | Sequence[date]
    velocity_los_mmyr: np.ndarray
    velocity_std_mmyr: np.ndarray
    quality_mask: np.ndarray


@dataclass(frozen=True)
class MapBundlePaths:
    """Output artifact paths and GIS/provenance summary produced by MOD-09."""

    run_id: str
    city_id: str
    experiment_id: str
    config_hash: str
    out_dir: Path
    velocity_geotiff: Path
    velocity_std_geotiff: Path
    quality_mask_geotiff: Path
    manifest_json: Path
    crs_epsg: int
    geometry: str
    units: str
    validation_grade: str
    validation_disclaimer: str
    valid_pixel_count: int
    total_pixel_count: int
    coverage_pct: float
    retained_output_bytes: int
    retained_output_gb: float
    temporal_coherence_geotiff: Path | None = None
    figure_paths: dict[str, Path] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class NormalizedEvalRecord:
    """Normalized paired cost-quality record consumed by MOD-09 figure renderers."""

    experiment_id: str
    city_id: str
    cache_state: str
    compute_wall_sec: float
    download_time_sec: float
    peak_rss_gb: float
    peak_scratch_gb: float
    retained_output_gb: float
    rmse_mmyr: float
    bias_mmyr: float
    valid_pixel_retention_pct: float
    spatial_corr_block_pearson: float | None = None
    hotspot_f1: float | None = None
    delta_peak_hotspot_mmyr: float | None = None
    stable_area_std_mmyr: float | None = None
    gate_verdict: str = "BASELINE"
    validation_grade: str = "C"
    varied_lever_label: str = ""
    stage_wall_sec: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class CGWBWellObservation:
    """Single CGWB groundwater monitoring well point for optional X2 overlay."""

    station_id: str
    latitude: float
    longitude: float
    trend_mbgl_per_yr: float
    mean_depth_mbgl: float | None = None
    observation_span: str = ""
    source: str = "India-WRIS / CGWB"


@dataclass(frozen=True)
class OverlayResult:
    """Output summary for optional post-core X1 (NISAR) or X2 (CGWB) overlays."""

    overlay_type: Literal["X1_NISAR", "X2_CGWB"]
    out_dir: Path
    summary_json: Path
    figure_path: Path | None
    aligned_raster_path: Path | None = None
    matched_count: int = 0
    overlap_pct: float | None = None
    pearson_r: float | None = None
    spearman_rho: float | None = None
    caveat: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


def extract_field(obj: Any, name: str, default: Any = None) -> Any:
    """Read an attribute or mapping key cleanly from dataclasses, Pydantic models, or dicts."""
    if obj is None:
        return default
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def get_validation_disclaimer(grade: str | None) -> tuple[str, str]:
    """Normalize validation grade (`A`, `B`, `C`, `UNGRADED`) and return mandatory caveat."""
    normalized = str(grade or "UNGRADED").strip().upper()
    if normalized not in GRADE_DISCLAIMERS:
        raise MappingError(
            f"Unsupported validation_grade {grade!r}; expected one of {tuple(GRADE_DISCLAIMERS)}."
        )
    return normalized, GRADE_DISCLAIMERS[normalized]


def normalize_eval_record(record: Any) -> NormalizedEvalRecord:
    """Convert a MOD-08 `PairedEvaluationResult` (or dict/model) into `NormalizedEvalRecord`.

    Enforces the non-negotiable reporting rule: computational metrics MUST be accompanied
    by paired output-quality metrics (`rmse_mmyr`, `bias_mmyr`, `valid_pixel_retention_pct`).
    """
    exp_id = str(extract_field(record, "experiment_id", "") or "").strip()
    if not exp_id:
        raise MappingError("Evaluation record is missing required 'experiment_id'.")
    city_id = str(extract_field(record, "city_id", "unknown") or "unknown")
    cache_state = str(extract_field(record, "cache_state", "cold") or "cold")
    gate_verdict = str(extract_field(record, "gate_verdict", "UNKNOWN") or "UNKNOWN").upper()
    validation_grade = str(extract_field(record, "validation_grade", "C") or "C").upper()

    comp = extract_field(record, "cost", None)
    if comp is None:
        comp = extract_field(record, "computational_cost", None)
    qual = extract_field(record, "output_quality_vs_b0", None)
    indep = extract_field(record, "independent_checks", None)

    compute_wall_sec = extract_field(
        comp if comp is not None else record, "compute_wall_sec", None
    )
    if compute_wall_sec is None:
        raise MappingError(
            f"Evaluation record {exp_id!r} is missing computational cost 'compute_wall_sec'."
        )
    download_time_sec = float(
        extract_field(comp if comp is not None else record, "download_time_sec", 0.0) or 0.0
    )
    peak_rss_gb = float(
        extract_field(comp if comp is not None else record, "peak_rss_gb", 0.0) or 0.0
    )
    peak_scratch_gb = float(
        extract_field(comp if comp is not None else record, "peak_scratch_gb", 0.0) or 0.0
    )
    retained_output_gb = float(
        extract_field(comp if comp is not None else record, "retained_output_gb", 0.0) or 0.0
    )
    raw_stages = extract_field(comp if comp is not None else record, "stage_wall_sec", {}) or {}
    stage_wall_sec = {str(k): float(v) for k, v in dict(raw_stages).items()}

    q_src = qual if qual is not None else record
    rmse = extract_field(q_src, "rmse_mmyr", None)
    bias = extract_field(q_src, "bias_mmyr", None)
    retention = extract_field(q_src, "valid_pixel_retention_pct", None)

    run_status = str(extract_field(record, "status", "COMPLETED") or "COMPLETED").upper()
    is_baseline = bool(extract_field(record, "is_baseline", False)) or (
        exp_id.upper() == "B0" or gate_verdict == "BASELINE"
    )
    if rmse is None or bias is None or retention is None:
        if is_baseline:
            rmse = 0.0 if rmse is None else rmse
            bias = 0.0 if bias is None else bias
            retention = 100.0 if retention is None else retention
        elif run_status == "FAILED":
            rmse = float("nan") if rmse is None else rmse
            bias = float("nan") if bias is None else bias
            retention = 0.0 if retention is None else retention
        else:
            raise MappingError(
                f"Evaluation record {exp_id!r} violates paired cost-quality rule: "
                "must include 'rmse_mmyr', 'bias_mmyr', and 'valid_pixel_retention_pct'."
            )

    varied = extract_field(record, "varied_parameters", None)
    if isinstance(varied, Mapping) and varied:
        lever_label = ", ".join(f"{k}={v}" for k, v in varied.items())
    else:
        lever_label = str(extract_field(record, "varied_lever_label", "") or exp_id)

    corr = extract_field(q_src, "spatial_corr_block_pearson", None)
    hotspot_f1 = extract_field(q_src, "hotspot_f1", None)
    delta_peak = extract_field(q_src, "delta_peak_hotspot_mmyr", None)

    i_src = indep if indep is not None else record
    stable_std = extract_field(i_src, "stable_area_std_mmyr", None)

    return NormalizedEvalRecord(
        experiment_id=exp_id,
        city_id=city_id,
        cache_state=cache_state,
        compute_wall_sec=float(compute_wall_sec),
        download_time_sec=download_time_sec,
        peak_rss_gb=peak_rss_gb,
        peak_scratch_gb=peak_scratch_gb,
        retained_output_gb=retained_output_gb,
        rmse_mmyr=float(rmse),
        bias_mmyr=float(bias),
        valid_pixel_retention_pct=float(retention),
        spatial_corr_block_pearson=float(corr) if corr is not None else None,
        hotspot_f1=float(hotspot_f1) if hotspot_f1 is not None else None,
        delta_peak_hotspot_mmyr=float(delta_peak) if delta_peak is not None else None,
        stable_area_std_mmyr=float(stable_std) if stable_std is not None else None,
        gate_verdict=gate_verdict,
        validation_grade=validation_grade,
        varied_lever_label=lever_label,
        stage_wall_sec=stage_wall_sec,
    )


def format_iso_date(value: Any) -> str:
    """Format date/datetime/string safely as ISO-8601 date string."""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


@contextmanager
def mapping_stage_profiler(
    stage_name: str,
    work_dir: Path,
    ledger: Any = None,
    *,
    run_id: str = "",
    config_hash: str = "",
) -> Iterator[None]:
    """Use MOD-02 `profile_stage()` when available; otherwise log wall-clock duration."""
    try:
        from dhara_drishti.telemetry.profiler import profile_stage  # type: ignore
    except ImportError:
        start = time.perf_counter()
        LOGGER.info(
            "Starting mapping stage",
            extra={
                "module_id": "MOD-09",
                "stage": stage_name,
                "run_id": run_id,
                "config_hash": config_hash,
            },
        )
        try:
            yield
        finally:
            elapsed = time.perf_counter() - start
            LOGGER.info(
                "Completed mapping stage",
                extra={
                    "module_id": "MOD-09",
                    "stage": stage_name,
                    "run_id": run_id,
                    "config_hash": config_hash,
                    "wall_sec": round(elapsed, 4),
                },
            )
    else:
        if ledger is None:
            start = time.perf_counter()
            yield
            LOGGER.info("Completed %s in %.4fs", stage_name, time.perf_counter() - start)
        else:
            with profile_stage(stage_name, work_dir, ledger, module_id="MOD-09", kind="compute"):
                yield

