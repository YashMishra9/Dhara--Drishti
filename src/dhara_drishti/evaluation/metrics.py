"""MOD-08 quality metrics, spatial block thinning, and hotspot fidelity calculations.

Implements EVALUATION_PROTOCOL.md Sections 3.1 and 5.1:
- Computes Bias_B0, MAE_B0, RMSE_B0 strictly on finite pixels in M_common (never truth).
- Computes Pearson r and Spearman rho on spatially de-correlated block-averaged grids
  (never naive raw-pixel p-values).
- Evaluates fine-grid Delta_Hotspot (P5, P95, peak rate attenuation) and thresholded
  hotspot classification Precision / Recall / F1.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Any

import numpy as np
from scipy.stats import spearmanr

from dhara_drishti.evaluation.align import AlignedPairGrids, EvaluationContractError


@dataclass(frozen=True)
class BulkAgreementMetrics:
    """Pixel-wise agreement metrics relative to baseline B0 (not ground truth)."""

    n_common_pixels: int
    bias_mmyr: float
    mae_mmyr: float
    rmse_mmyr: float
    median_vel_std_mmyr: float | None
    b0_median_vel_std_mmyr: float | None
    median_temporal_coherence: float | None


@dataclass(frozen=True)
class SpatialBlockMetrics:
    """Spatially de-correlated block-averaged correlation and error statistics."""

    block_spacing_m: float
    n_effective_blocks: int
    pearson_r: float | None
    spearman_rho: float | None
    block_bias_mmyr: float | None
    block_rmse_mmyr: float | None
    status: str = "OK"


@dataclass(frozen=True)
class HotspotZoneMetrics:
    """Fine-grid peak gradient fidelity inside a documented or thresholded hotspot zone."""

    zone_name: str
    n_fine_pixels: int
    p5_b0_mmyr: float
    p5_exp_mmyr: float
    delta_p5_mmyr: float
    p95_b0_mmyr: float
    p95_exp_mmyr: float
    delta_p95_mmyr: float
    peak_b0_mmyr: float
    peak_exp_mmyr: float
    delta_peak_hotspot_mmyr: float


@dataclass(frozen=True)
class HotspotMetrics:
    """Combined fine-grid Delta_Hotspot and binary hotspot classification agreement."""

    threshold_mmyr: float
    precision: float | None
    recall: float | None
    f1: float | None
    tp: int
    fp: int
    fn: int
    delta_peak_hotspot_mmyr: float | None
    zone_metrics: tuple[HotspotZoneMetrics, ...] = field(default_factory=tuple)
    status: str = "OK"


def compute_bulk_metrics(aligned: AlignedPairGrids) -> BulkAgreementMetrics:
    """Compute Bias_B0, MAE_B0, RMSE_B0, and uncertainty summaries over `common_mask`."""
    mask = aligned.common_mask
    n_px = int(np.count_nonzero(mask))
    if n_px == 0:
        raise EvaluationContractError("Cannot compute bulk metrics with 0 common valid pixels.")

    b0_vals = aligned.b0_bulk[mask]
    exp_vals = aligned.exp_bulk[mask]
    diff = exp_vals - b0_vals

    bias = float(np.mean(diff))
    mae = float(np.mean(np.abs(diff)))
    rmse = float(np.sqrt(np.mean(diff * diff)))

    med_exp_std: float | None = None
    if aligned.exp_std_bulk is not None:
        valid_std = aligned.exp_std_bulk[mask]
        finite_std = valid_std[np.isfinite(valid_std)]
        if finite_std.size > 0:
            med_exp_std = float(np.median(finite_std))

    med_b0_std: float | None = None
    if aligned.b0_std_bulk is not None:
        valid_b0_std = aligned.b0_std_bulk[mask]
        finite_b0_std = valid_b0_std[np.isfinite(valid_b0_std)]
        if finite_b0_std.size > 0:
            med_b0_std = float(np.median(finite_b0_std))

    med_coh: float | None = None
    if aligned.exp_coherence_bulk is not None:
        valid_coh = aligned.exp_coherence_bulk[mask]
        finite_coh = valid_coh[np.isfinite(valid_coh)]
        if finite_coh.size > 0:
            med_coh = float(np.median(finite_coh))

    return BulkAgreementMetrics(
        n_common_pixels=n_px,
        bias_mmyr=bias,
        mae_mmyr=mae,
        rmse_mmyr=rmse,
        median_vel_std_mmyr=med_exp_std,
        b0_median_vel_std_mmyr=med_b0_std,
        median_temporal_coherence=med_coh,
    )


def compute_spatial_block_metrics(
    aligned: AlignedPairGrids,
    block_spacing_m: float = 500.0,
    min_block_valid_fraction: float = 0.5,
) -> SpatialBlockMetrics:
    """Compute Pearson r and Spearman rho on spatially thinned non-overlapping UTM blocks.

    Per EVALUATION_PROTOCOL.md Section 5.1, block spacing must exceed the spatial filter
    radius to mitigate spatial autocorrelation (`N_eff << N_pixels`). Never computes
    naive raw-pixel p-values.
    """
    if block_spacing_m <= 0.0:
        raise EvaluationContractError(f"block_spacing_m must be > 0; got {block_spacing_m}.")
    if not (0.0 < min_block_valid_fraction <= 1.0):
        raise EvaluationContractError(
            f"min_block_valid_fraction must be in (0, 1]; got {min_block_valid_fraction}."
        )

    px_x = abs(float(aligned.bulk_transform[0]))
    px_y = abs(float(aligned.bulk_transform[4]))
    block_cols = max(1, int(math.ceil(block_spacing_m / px_x)))
    block_rows = max(1, int(math.ceil(block_spacing_m / px_y)))
    effective_spacing_m = max(block_cols * px_x, block_rows * px_y)

    rows, cols = aligned.bulk_shape
    n_br = int(math.ceil(rows / block_rows))
    n_bc = int(math.ceil(cols / block_cols))
    nominal_px_per_block = block_rows * block_cols

    b0_means: list[float] = []
    exp_means: list[float] = []

    for br in range(n_br):
        r0 = br * block_rows
        r1 = min(rows, r0 + block_rows)
        for bc in range(n_bc):
            c0 = bc * block_cols
            c1 = min(cols, c0 + block_cols)
            sub_mask = aligned.common_mask[r0:r1, c0:c1]
            valid_count = int(np.count_nonzero(sub_mask))
            if valid_count == 0:
                continue
            if (valid_count / nominal_px_per_block) < min_block_valid_fraction - 1e-12:
                continue
            b0_means.append(float(np.mean(aligned.b0_bulk[r0:r1, c0:c1][sub_mask])))
            exp_means.append(float(np.mean(aligned.exp_bulk[r0:r1, c0:c1][sub_mask])))

    n_blocks = len(b0_means)
    if n_blocks < 3:
        return SpatialBlockMetrics(
            block_spacing_m=effective_spacing_m,
            n_effective_blocks=n_blocks,
            pearson_r=None,
            spearman_rho=None,
            block_bias_mmyr=None,
            block_rmse_mmyr=None,
            status=f"INSUFFICIENT_BLOCKS ({n_blocks} < 3)",
        )

    b0_arr = np.asarray(b0_means, dtype=np.float64)
    exp_arr = np.asarray(exp_means, dtype=np.float64)
    diff = exp_arr - b0_arr
    block_bias = float(np.mean(diff))
    block_rmse = float(np.sqrt(np.mean(diff * diff)))

    std_b0 = float(np.std(b0_arr))
    std_exp = float(np.std(exp_arr))
    if std_b0 <= 1e-12 or std_exp <= 1e-12:
        return SpatialBlockMetrics(
            block_spacing_m=effective_spacing_m,
            n_effective_blocks=n_blocks,
            pearson_r=None,
            spearman_rho=None,
            block_bias_mmyr=block_bias,
            block_rmse_mmyr=block_rmse,
            status="ZERO_VARIANCE_BLOCKS",
        )

    b0_centered = b0_arr - np.mean(b0_arr)
    exp_centered = exp_arr - np.mean(exp_arr)
    pearson_r = float(
        np.sum(b0_centered * exp_centered)
        / math.sqrt(float(np.sum(b0_centered**2)) * float(np.sum(exp_centered**2)))
    )
    pearson_r = max(-1.0, min(1.0, pearson_r))

    rho_res = spearmanr(b0_arr, exp_arr)
    spearman_val = float(rho_res.statistic)
    if not math.isfinite(spearman_val):
        spearman_out: float | None = None
    else:
        spearman_out = max(-1.0, min(1.0, spearman_val))

    return SpatialBlockMetrics(
        block_spacing_m=effective_spacing_m,
        n_effective_blocks=n_blocks,
        pearson_r=pearson_r,
        spearman_rho=spearman_out,
        block_bias_mmyr=block_bias,
        block_rmse_mmyr=block_rmse,
        status="OK",
    )


def _signed_peak_by_magnitude(values: np.ndarray) -> float:
    idx = int(np.argmax(np.abs(values)))
    return float(values[idx])


def compute_hotspot_metrics(
    aligned: AlignedPairGrids,
    *,
    hotspot_threshold_mmyr: float = 10.0,
    hotspot_masks_fine: dict[str, np.ndarray] | None = None,
) -> HotspotMetrics:
    """Compute fine-grid `Delta_Hotspot` peak attenuation and hotspot F1 classification.

    Args:
        aligned: `AlignedPairGrids` containing both bulk and fine-grid arrays.
        hotspot_threshold_mmyr: Magnitude threshold `T_sub` (`|v| > T_sub`) for binary
            hotspot detection (`mm/yr` LOS).
        hotspot_masks_fine: Optional dictionary mapping hotspot zone names to boolean
            masks on `B0`'s native fine grid. When omitted, `Delta_Hotspot` evaluates
            over pixels where `|B0_fine| > hotspot_threshold_mmyr` (if non-empty).
    """
    if hotspot_threshold_mmyr <= 0.0:
        raise EvaluationContractError(
            f"hotspot_threshold_mmyr must be > 0; got {hotspot_threshold_mmyr}."
        )

    # 1. Binary hotspot classification on the bulk common mask
    mask = aligned.common_mask
    b0_hot = np.abs(aligned.b0_bulk[mask]) > hotspot_threshold_mmyr
    exp_hot = np.abs(aligned.exp_bulk[mask]) > hotspot_threshold_mmyr

    tp = int(np.count_nonzero(b0_hot & exp_hot))
    fp = int(np.count_nonzero((~b0_hot) & exp_hot))
    fn = int(np.count_nonzero(b0_hot & (~exp_hot)))

    if (tp + fp + fn) == 0:
        precision: float | None = None
        recall: float | None = None
        f1: float | None = None
        cls_status = "NO_HOTSPOT_PIXELS_ABOVE_THRESHOLD"
    else:
        precision = float(tp / (tp + fp)) if (tp + fp) > 0 else 0.0
        recall = float(tp / (tp + fn)) if (tp + fn) > 0 else 0.0
        f1 = (
            float((2.0 * precision * recall) / (precision + recall))
            if (precision + recall) > 0.0
            else 0.0
        )
        cls_status = "OK"

    # 2. Un-coarsened fine-grid Delta_Hotspot peak gradient fidelity
    zones_to_eval: dict[str, np.ndarray] = {}
    if hotspot_masks_fine:
        for name, zmask in hotspot_masks_fine.items():
            z_arr = np.asarray(zmask, dtype=bool)
            if z_arr.shape != aligned.b0_fine.shape:
                raise EvaluationContractError(
                    f"Hotspot zone mask '{name}' shape {z_arr.shape} does not match "
                    f"B0 fine grid shape {aligned.b0_fine.shape}."
                )
            zones_to_eval[name] = z_arr & aligned.fine_common_mask
    else:
        auto_zone = aligned.fine_common_mask & (np.abs(aligned.b0_fine) > hotspot_threshold_mmyr)
        if np.any(auto_zone):
            zones_to_eval["threshold_hotspot_zone"] = auto_zone

    zone_results: list[HotspotZoneMetrics] = []
    for name, zmask in zones_to_eval.items():
        n_fine = int(np.count_nonzero(zmask))
        if n_fine == 0:
            continue
        b0_z = aligned.b0_fine[zmask]
        exp_z = aligned.exp_upsampled_fine[zmask]

        p5_b0 = float(np.percentile(b0_z, 5.0))
        p5_exp = float(np.percentile(exp_z, 5.0))
        p95_b0 = float(np.percentile(b0_z, 95.0))
        p95_exp = float(np.percentile(exp_z, 95.0))
        peak_b0 = _signed_peak_by_magnitude(b0_z)
        peak_exp = _signed_peak_by_magnitude(exp_z)
        # Positive when peak magnitude increases, negative when coarsening/filtering dilutes peak
        delta_peak_mag = abs(peak_exp) - abs(peak_b0)

        zone_results.append(
            HotspotZoneMetrics(
                zone_name=name,
                n_fine_pixels=n_fine,
                p5_b0_mmyr=p5_b0,
                p5_exp_mmyr=p5_exp,
                delta_p5_mmyr=p5_exp - p5_b0,
                p95_b0_mmyr=p95_b0,
                p95_exp_mmyr=p95_exp,
                delta_p95_mmyr=p95_exp - p95_b0,
                peak_b0_mmyr=peak_b0,
                peak_exp_mmyr=peak_exp,
                delta_peak_hotspot_mmyr=delta_peak_mag,
            )
        )

    overall_delta_peak: float | None = None
    if zone_results:
        # Report the worst-magnitude attenuation (or largest |delta|) across documented zones
        worst = min(zone_results, key=lambda z: z.delta_peak_hotspot_mmyr)
        overall_delta_peak = worst.delta_peak_hotspot_mmyr

    return HotspotMetrics(
        threshold_mmyr=float(hotspot_threshold_mmyr),
        precision=precision,
        recall=recall,
        f1=f1,
        tp=tp,
        fp=fp,
        fn=fn,
        delta_peak_hotspot_mmyr=overall_delta_peak,
        zone_metrics=tuple(zone_results),
        status=cls_status,
    )
