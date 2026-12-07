"""LOS velocity estimation, formal slope uncertainty, and MOD-06 entrypoint.

Fits linear Line-of-Sight (LOS) deformation velocity (`mm/yr`) and formal fit
standard error (`mm/yr`) from epoch displacement time series, emits quality masks,
and optionally delegates to MintPy (`smallbaselineApp.py`) when configured.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
import json
import logging
from pathlib import Path
from typing import Any

import numpy as np

from dhara_drishti.deformation.closure import PhaseClosureReport, evaluate_phase_closure
from dhara_drishti.deformation.inversion import (
    SENTINEL1_C_BAND_WAVELENGTH_M,
    InversionError,
    invert_sbas_network,
)
from dhara_drishti.interferometry.unwrap import UnwrappedStackManifest, stage_profiler

LOGGER = logging.getLogger("dhara_drishti.deformation.velocity")

DAYS_PER_JULIAN_YEAR = 365.25


@dataclass(frozen=True)
class DeformationProductManifest:
    """Output deformation contract consumed by MOD-07, MOD-08, and MOD-09."""

    run_id: str
    city_id: str
    experiment_id: str
    config_hash: str
    geometry: str  # Always "LOS" unless explicit validated dual-track decomposition
    units: str     # "mm/yr"
    wavelength_m: float
    epoch_dates: tuple[date, ...]
    reference_rc: tuple[int, int]
    velocity_los_mmyr: np.ndarray
    velocity_std_mmyr: np.ndarray
    temporal_coherence: np.ndarray
    quality_mask: np.ndarray
    displacement_los_mm: np.ndarray
    crs_epsg: int | None = None
    transform: tuple[float, float, float, float, float, float] | None = None
    reference_latlon: tuple[float, float] | None = None
    closure_report: PhaseClosureReport | None = None
    product_dir: Path | None = None
    artifact_paths: dict[str, Path] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)


def estimate_los_velocity(
    displacement_los_mm: np.ndarray,
    epoch_dates: tuple[date, ...],
    valid_mask: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Estimate OLS linear LOS velocity (`mm/yr`) and formal slope standard error (`mm/yr`).

    Args:
        displacement_los_mm: Array of shape `(n_epochs, H, W)` in millimeters (`LOS`).
        epoch_dates: Chronologically matching sequence of `date` objects.
        valid_mask: Boolean mask of shape `(H, W)`.

    Returns:
        `(velocity_los_mmyr, velocity_std_mmyr)` float32 arrays with `NaN` outside `valid_mask`.
    """
    disp = np.asarray(displacement_los_mm, dtype=np.float64)
    if disp.ndim != 3 or disp.shape[0] != len(epoch_dates):
        raise InversionError(
            f"Expected (n_epochs={len(epoch_dates)}, H, W) displacements; got {disp.shape}."
        )
    if len(epoch_dates) < 2:
        raise InversionError("At least 2 epochs are required to estimate velocity.")

    t0 = epoch_dates[0]
    t_years = np.array([(d - t0).days / DAYS_PER_JULIAN_YEAR for d in epoch_dates], dtype=np.float64)
    if np.ptp(t_years) <= 0.0:
        raise InversionError("Epoch dates span zero temporal duration; cannot estimate velocity.")

    t_centered = t_years - np.mean(t_years)
    sxx = float(np.sum(t_centered * t_centered))

    mask = np.asarray(valid_mask, dtype=bool) & np.all(np.isfinite(disp), axis=0)
    _, height, width = disp.shape
    velocity = np.full((height, width), np.nan, dtype=np.float32)
    velocity_std = np.full((height, width), np.nan, dtype=np.float32)

    valid_idx = np.flatnonzero(mask.ravel())
    if valid_idx.size == 0:
        raise InversionError("No valid finite displacement pixels available for velocity fit.")

    y_valid = disp.reshape(len(epoch_dates), -1)[:, valid_idx]
    y_mean = np.mean(y_valid, axis=0, keepdims=True)
    y_centered = y_valid - y_mean

    slope = (t_centered @ y_centered) / sxx  # mm/yr
    velocity.ravel()[valid_idx] = slope.astype(np.float32)

    n_epochs = len(epoch_dates)
    if n_epochs >= 3:
        fitted = y_mean + t_centered[:, None] * slope[None, :]
        rss = np.sum((y_valid - fitted) ** 2, axis=0)
        dof = float(n_epochs - 2)
        se_slope = np.sqrt((rss / dof) / sxx)
        velocity_std.ravel()[valid_idx] = se_slope.astype(np.float32)

    return velocity, velocity_std


def estimate_los_velocity_with_seasonality(
    displacement_los_mm: np.ndarray,
    epoch_dates: tuple[date, ...],
    valid_mask: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Fit `d(t) = v*t + c + a*sin(2*pi*t) + b*cos(2*pi*t)` for seasonal aliasing diagnostics.

    Requires at least 5 epochs (`dof = n_epochs - 4 >= 1`) so trend and annual harmonic
    amplitudes are statistically identifiable. Returns `(velocity_mmyr, seasonal_amp_mm, std_mmyr)`.
    """
    if len(epoch_dates) < 5:
        raise InversionError(
            f"Seasonal harmonic fit requires >= 5 epochs; got {len(epoch_dates)}."
        )
    disp = np.asarray(displacement_los_mm, dtype=np.float64)
    if disp.ndim != 3 or disp.shape[0] != len(epoch_dates):
        raise InversionError(
            f"Expected (n_epochs={len(epoch_dates)}, H, W) displacements; got {disp.shape}."
        )

    t0 = epoch_dates[0]
    t_years = np.array([(d - t0).days / DAYS_PER_JULIAN_YEAR for d in epoch_dates], dtype=np.float64)
    design = np.column_stack(
        [
            t_years,
            np.ones_like(t_years),
            np.sin(2.0 * np.pi * t_years),
            np.cos(2.0 * np.pi * t_years),
        ]
    )
    if np.linalg.matrix_rank(design) < 4:
        raise InversionError("Epoch temporal sampling is degenerate for seasonal harmonic decomposition.")

    mask = np.asarray(valid_mask, dtype=bool) & np.all(np.isfinite(disp), axis=0)
    _, height, width = disp.shape
    vel = np.full((height, width), np.nan, dtype=np.float32)
    amp = np.full((height, width), np.nan, dtype=np.float32)
    vel_std = np.full((height, width), np.nan, dtype=np.float32)

    valid_idx = np.flatnonzero(mask.ravel())
    if valid_idx.size == 0:
        raise InversionError("No valid finite pixels for seasonal velocity estimation.")

    y_valid = disp.reshape(len(epoch_dates), -1)[:, valid_idx]
    pinv = np.linalg.pinv(design)
    beta = pinv @ y_valid  # (4, n_valid)
    resid = y_valid - design @ beta
    dof = float(len(epoch_dates) - 4)
    sigma2 = np.sum(resid * resid, axis=0) / dof
    cov00 = float(np.linalg.inv(design.T @ design)[0, 0])

    vel.ravel()[valid_idx] = beta[0].astype(np.float32)
    amp.ravel()[valid_idx] = np.hypot(beta[2], beta[3]).astype(np.float32)
    vel_std.ravel()[valid_idx] = np.sqrt(sigma2 * cov00).astype(np.float32)
    return vel, amp, vel_std


def _extract_attr(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def estimate_deformation(
    unwrapped: UnwrappedStackManifest,
    config: Any,
    work_dir: Path,
    ledger: Any = None,
) -> DeformationProductManifest:
    """Execute MOD-06 closure screening, SBAS inversion, and LOS velocity estimation.

    Always labels single-track velocities explicitly as Line-of-Sight (`geometry="LOS"`)
    and never masks unvalidated regions with zero-filled values.
    """
    work_path = Path(work_dir)
    work_path.mkdir(parents=True, exist_ok=True)

    run_id = str(_extract_attr(config, "run_id", "untracked_run"))
    city_cfg = _extract_attr(config, "city", config)
    pipeline_cfg = _extract_attr(config, "pipeline", config)

    city_id = str(_extract_attr(city_cfg, "city_id", _extract_attr(config, "city_id", "unknown_city")))
    experiment_id = str(_extract_attr(config, "experiment_id", _extract_attr(pipeline_cfg, "experiment_id", "B0")))
    config_hash = str(_extract_attr(config, "config_hash", ""))
    crs_epsg = unwrapped.crs_epsg if unwrapped.crs_epsg is not None else _extract_attr(
        city_cfg, "utm_epsg", _extract_attr(city_cfg, "crs_epsg", _extract_attr(config, "crs_epsg", None))
    )
    raw_transform = unwrapped.transform if unwrapped.transform is not None else _extract_attr(
        city_cfg, "transform", _extract_attr(config, "transform", None)
    )
    out_transform: tuple[float, float, float, float, float, float] | None = None
    if raw_transform is not None and len(raw_transform) >= 6:
        t = tuple(float(v) for v in raw_transform[:6])
        out_transform = (t[0], t[1], t[2], t[3], t[4], t[5])
    ref_rc = _extract_attr(city_cfg, "reference_rc", _extract_attr(config, "reference_rc", None))
    ref_latlon = _extract_attr(city_cfg, "reference_latlon", None)
    wavelength_m = float(_extract_attr(pipeline_cfg, "wavelength_m", SENTINEL1_C_BAND_WAVELENGTH_M))
    coherence_weights = bool(_extract_attr(pipeline_cfg, "coherence_weights", True))
    min_temp_coh = float(_extract_attr(pipeline_cfg, "min_temporal_coherence", 0.5))
    closure_tol = float(_extract_attr(pipeline_cfg, "triplet_tolerance_rad", 0.5))
    apply_closure_mask = bool(_extract_attr(pipeline_cfg, "mask_closure_failures", False))

    with stage_profiler("inversion_velocity", work_path, ledger, module_id="MOD-06", run_id=run_id, config_hash=config_hash):
        if unwrapped.unwrapped_phase_rad is None:
            raise InversionError(
                "External MintPy directory-only execution is not yet wired to disk loaders; "
                "stage unwrapped arrays or connect MintPy bridge in PH-04."
            )

        closure_report = evaluate_phase_closure(
            unwrapped_phase_rad=unwrapped.unwrapped_phase_rad,
            network=unwrapped.network,
            valid_mask=unwrapped.valid_mask,
            triplet_tolerance_rad=closure_tol,
        )

        inv_result = invert_sbas_network(
            unwrapped=unwrapped,
            reference_rc=tuple(ref_rc) if ref_rc is not None else None,
            wavelength_m=wavelength_m,
            coherence_weights=coherence_weights,
        )

        epoch_dates = tuple(ep.acquisition_date for ep in inv_result.epochs)
        vel_los, vel_std = estimate_los_velocity(
            displacement_los_mm=inv_result.displacement_los_mm,
            epoch_dates=epoch_dates,
            valid_mask=inv_result.valid_mask,
        )

        quality_mask = (
            inv_result.valid_mask
            & np.isfinite(vel_los)
            & (inv_result.temporal_coherence >= min_temp_coh)
        )
        if apply_closure_mask:
            quality_mask = quality_mask & (~closure_report.closure_failure_mask)

        if int(np.count_nonzero(quality_mask)) == 0:
            raise InversionError(
                f"Quality masking (min_temporal_coherence={min_temp_coh}) left 0 valid pixels."
            )

        vel_masked = np.where(quality_mask, vel_los, np.nan).astype(np.float32)
        std_masked = np.where(quality_mask, vel_std, np.nan).astype(np.float32)

        arrays_path = work_path / "deformation_products.npz"
        np.savez_compressed(
            arrays_path,
            velocity_los_mmyr=vel_masked,
            velocity_std_mmyr=std_masked,
            temporal_coherence=inv_result.temporal_coherence,
            quality_mask=quality_mask,
            displacement_los_mm=inv_result.displacement_los_mm,
        )

        summary_path = work_path / "reference_closure_summary.json"
        summary_payload = {
            "run_id": run_id,
            "city_id": city_id,
            "experiment_id": experiment_id,
            "config_hash": config_hash,
            "geometry": "LOS",
            "units": "mm/yr",
            "phase_sign_convention": "positive_los_toward_satellite_negative_subsidence",
            "reference_rc": list(inv_result.reference_rc),
            "reference_latlon": list(ref_latlon) if ref_latlon is not None else None,
            "crs_epsg": int(crs_epsg) if crs_epsg is not None else None,
            "transform": list(out_transform) if out_transform is not None else None,
            "valid_pixel_count": int(np.count_nonzero(quality_mask)),
            "median_velocity_std_mmyr": float(np.nanmedian(std_masked[quality_mask]))
            if np.any(np.isfinite(std_masked[quality_mask]))
            else None,
            "median_temporal_coherence": float(np.nanmedian(inv_result.temporal_coherence[quality_mask])),
            "closure": closure_report.summary_dict(),
        }
        summary_path.write_text(json.dumps(summary_payload, indent=2), encoding="utf-8")

        return DeformationProductManifest(
            run_id=run_id,
            city_id=city_id,
            experiment_id=experiment_id,
            config_hash=config_hash,
            geometry="LOS",
            units="mm/yr",
            wavelength_m=wavelength_m,
            epoch_dates=epoch_dates,
            reference_rc=inv_result.reference_rc,
            velocity_los_mmyr=vel_masked,
            velocity_std_mmyr=std_masked,
            temporal_coherence=inv_result.temporal_coherence,
            quality_mask=quality_mask,
            displacement_los_mm=inv_result.displacement_los_mm,
            crs_epsg=int(crs_epsg) if crs_epsg is not None else None,
            transform=out_transform,
            reference_latlon=(float(ref_latlon[0]), float(ref_latlon[1])) if ref_latlon is not None else None,
            closure_report=closure_report,
            product_dir=work_path,
            artifact_paths={"arrays_npz": arrays_path, "summary_json": summary_path},
            metadata=summary_payload,
        )
