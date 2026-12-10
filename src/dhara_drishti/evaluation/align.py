"""MOD-08 grid alignment, UTM projection, strict NoData masking, and dual-scale resampling.

Implements EVALUATION_PROTOCOL.md Section 4:
- Enforces explicit metric UTM CRS and affine grid alignment prior to any pixel math.
- Evaluates comparisons strictly over the intersection mask:
  M_common = M_B0 & M_EXP & finite(B0) & finite(EXP).
- Never zero-fills or interpolates across NoData prior to computing error metrics.
- Locks area/block-averaging (>= 50% valid fine sub-pixels per coarse cell) as the
  primary bulk-comparison coarsening operator, paired with fine-grid upsampling
  strictly for un-coarsened Delta_Hotspot peak attenuation checks.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

LOGGER = logging.getLogger("dhara_drishti.evaluation.align")

try:
    import rasterio
    from rasterio.transform import Affine
    from rasterio.warp import Resampling, reproject

    HAS_RASTERIO = True
except ImportError:  # pragma: no cover - optional in pure-numpy environments
    rasterio = None  # type: ignore[assignment]
    Affine = None  # type: ignore[assignment]
    Resampling = None  # type: ignore[assignment]
    reproject = None  # type: ignore[assignment]
    HAS_RASTERIO = False

try:
    from pyproj import CRS, Transformer

    HAS_PYPROJ = True
except ImportError:  # pragma: no cover - optional in pure-numpy environments
    CRS = None  # type: ignore[assignment]
    Transformer = None  # type: ignore[assignment]
    HAS_PYPROJ = False


class EvaluationContractError(ValueError):
    """Raised when evaluation inputs, CRS, masks, or cost-quality pairings violate contracts."""


@dataclass(frozen=True)
class RasterGrid:
    """In-memory georeferenced 2D raster grid with explicit CRS, affine transform, and mask."""

    values: np.ndarray
    valid_mask: np.ndarray
    crs_epsg: int
    transform: tuple[float, float, float, float, float, float]
    std_err: np.ndarray | None = None
    temporal_coherence: np.ndarray | None = None
    units: str = "mm/yr"
    geometry: str = "LOS"
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        arr = np.asarray(self.values, dtype=np.float64)
        mask = np.asarray(self.valid_mask, dtype=bool)
        if arr.ndim != 2:
            raise EvaluationContractError(f"Expected 2D raster values; got shape {arr.shape}.")
        if mask.shape != arr.shape:
            raise EvaluationContractError(
                f"valid_mask shape {mask.shape} does not match values shape {arr.shape}."
            )
        validate_utm_epsg(self.crs_epsg)
        validate_affine_transform(self.transform)
        if self.std_err is not None:
            std_arr = np.asarray(self.std_err, dtype=np.float64)
            if std_arr.shape != arr.shape:
                raise EvaluationContractError(
                    f"std_err shape {std_arr.shape} does not match values shape {arr.shape}."
                )
        if self.temporal_coherence is not None:
            coh_arr = np.asarray(self.temporal_coherence, dtype=np.float64)
            if coh_arr.shape != arr.shape:
                raise EvaluationContractError(
                    f"temporal_coherence shape {coh_arr.shape} does not match values shape {arr.shape}."
                )

    @property
    def shape(self) -> tuple[int, int]:
        return (int(self.values.shape[0]), int(self.values.shape[1]))

    @property
    def pixel_size_m(self) -> tuple[float, float]:
        """Return `(dx, dy)` positive pixel spacing in meters."""
        return (abs(float(self.transform[0])), abs(float(self.transform[4])))

    @property
    def effective_mask(self) -> np.ndarray:
        """Boolean mask of pixels that are both flagged valid and finite."""
        return np.asarray(self.valid_mask, dtype=bool) & np.isfinite(self.values)


@dataclass(frozen=True)
class AlignedPairGrids:
    """Aligned baseline and candidate grids ready for MOD-08 metric computation."""

    crs_epsg: int
    bulk_transform: tuple[float, float, float, float, float, float]
    bulk_shape: tuple[int, int]
    b0_bulk: np.ndarray
    exp_bulk: np.ndarray
    b0_std_bulk: np.ndarray | None
    exp_std_bulk: np.ndarray | None
    exp_coherence_bulk: np.ndarray | None
    b0_bulk_mask: np.ndarray
    exp_bulk_mask: np.ndarray
    common_mask: np.ndarray
    aoi_mask: np.ndarray
    resampling_method: str
    b0_native_res_m: float
    exp_native_res_m: float
    b0_fine: np.ndarray
    exp_upsampled_fine: np.ndarray
    fine_common_mask: np.ndarray
    fine_transform: tuple[float, float, float, float, float, float]
    b0_valid_count: int
    exp_valid_count: int
    common_valid_count: int
    aoi_pixel_count: int
    b0_coverage_pct: float
    exp_coverage_pct: float
    valid_pixel_retention_pct: float
    mask_diff_pct: float


def validate_utm_epsg(crs_epsg: int | None) -> int:
    """Validate that `crs_epsg` is a non-missing metric UTM (or projected metric) EPSG code."""
    if crs_epsg is None:
        raise EvaluationContractError(
            "Missing crs_epsg on deformation product; unreferenced grid evaluation is forbidden."
        )
    epsg = int(crs_epsg)
    is_wgs84_utm = (32601 <= epsg <= 32660) or (32701 <= epsg <= 32760)
    if is_wgs84_utm:
        return epsg
    if HAS_PYPROJ:
        crs = CRS.from_epsg(epsg)
        if not crs.is_projected:
            raise EvaluationContractError(
                f"EPSG:{epsg} is not a projected metric CRS; UTM CRS required per protocol."
            )
        return epsg
    raise EvaluationContractError(
        f"Unsupported or non-UTM EPSG:{epsg}. Expected WGS84 UTM (32601-32660 / 32701-32760)."
    )


def validate_affine_transform(
    transform: tuple[float, ...] | list[float] | None,
) -> tuple[float, float, float, float, float, float]:
    """Validate a 6-element north-up GDAL/rasterio affine tuple `(a, b, c, d, e, f)`."""
    if transform is None or len(transform) < 6:
        raise EvaluationContractError(
            "Missing 6-element affine transform `(a, b, c, d, e, f)`; "
            "unaligned array indexing is forbidden."
        )
    vals = tuple(float(v) for v in transform[:6])
    a, b, c, d, e, f = vals
    if not all(math.isfinite(v) for v in vals):
        raise EvaluationContractError(f"Affine transform contains non-finite values: {vals}")
    if a <= 0.0 or e >= 0.0:
        raise EvaluationContractError(
            f"Expected north-up metric affine with a > 0 and e < 0; got {vals}"
        )
    if abs(b) > 1e-9 or abs(d) > 1e-9:
        raise EvaluationContractError(
            f"Rotated affine transforms (b={b}, d={d}) are not supported without full warp."
        )
    return (a, b, c, d, e, f)


def _extract_attr(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def grid_from_manifest(manifest: Any) -> RasterGrid:
    """Build a validated `RasterGrid` from WS-B `DeformationProductManifest` or GeoTIFF artifacts."""
    geometry = str(_extract_attr(manifest, "geometry", "LOS"))
    units = str(_extract_attr(manifest, "units", "mm/yr"))
    if units != "mm/yr":
        raise EvaluationContractError(f"Expected velocity units 'mm/yr'; got '{units}'.")

    vel = _extract_attr(manifest, "velocity_los_mmyr", None)
    std = _extract_attr(manifest, "velocity_std_mmyr", None)
    coh = _extract_attr(manifest, "temporal_coherence", None)
    qmask = _extract_attr(manifest, "quality_mask", None)
    crs_epsg = _extract_attr(manifest, "crs_epsg", None)
    transform = _extract_attr(manifest, "transform", None)
    artifact_paths = _extract_attr(manifest, "artifact_paths", {}) or {}

    if vel is None or crs_epsg is None or transform is None:
        tif_path = None
        for key in ("velocity_los_mmyr_tif", "velocity_tif", "velocity_los_tif"):
            if key in artifact_paths and artifact_paths[key] is not None:
                tif_path = Path(artifact_paths[key])
                break
        if tif_path is not None and tif_path.exists() and HAS_RASTERIO:
            with rasterio.open(tif_path) as src:
                vel = src.read(1).astype(np.float64)
                if crs_epsg is None and src.crs is not None:
                    crs_epsg = src.crs.to_epsg()
                if transform is None:
                    transform = tuple(src.transform)[:6]
                if qmask is None:
                    nodata = src.nodata
                    if nodata is not None and not math.isnan(nodata):
                        qmask = np.isfinite(vel) & (vel != nodata)
                    else:
                        qmask = np.isfinite(vel)

    if vel is None:
        raise EvaluationContractError("DeformationProductManifest is missing velocity_los_mmyr.")

    vel_arr = np.asarray(vel, dtype=np.float64)
    if qmask is None:
        mask_arr = np.isfinite(vel_arr)
    else:
        mask_arr = np.asarray(qmask, dtype=bool) & np.isfinite(vel_arr)

    validated_epsg = validate_utm_epsg(crs_epsg)
    validated_transform = validate_affine_transform(transform)

    return RasterGrid(
        values=vel_arr,
        valid_mask=mask_arr,
        crs_epsg=validated_epsg,
        transform=validated_transform,
        std_err=np.asarray(std, dtype=np.float64) if std is not None else None,
        temporal_coherence=np.asarray(coh, dtype=np.float64) if coh is not None else None,
        units=units,
        geometry=geometry,
        metadata=dict(_extract_attr(manifest, "metadata", {}) or {}),
    )


def grid_bounds(
    shape: tuple[int, int],
    transform: tuple[float, float, float, float, float, float],
) -> tuple[float, float, float, float]:
    """Return `(xmin, ymin, xmax, ymax)` in map CRS units."""
    rows, cols = shape
    a, _, c, _, e, f = transform
    xmin = c
    xmax = c + cols * a
    ymax = f
    ymin = f + rows * e
    return (xmin, ymin, xmax, ymax)


def grids_match_exactly(
    shape_a: tuple[int, int],
    transform_a: tuple[float, float, float, float, float, float],
    epsg_a: int,
    shape_b: tuple[int, int],
    transform_b: tuple[float, float, float, float, float, float],
    epsg_b: int,
    tol: float = 1e-6,
) -> bool:
    """Check whether two grids share identical CRS, dimensions, pixel size, and origin."""
    if int(epsg_a) != int(epsg_b) or shape_a != shape_b:
        return False
    return all(abs(float(va) - float(vb)) <= tol for va, vb in zip(transform_a, transform_b))


def block_average_to_target(
    src_values: np.ndarray,
    src_mask: np.ndarray,
    src_transform: tuple[float, float, float, float, float, float],
    dst_shape: tuple[int, int],
    dst_transform: tuple[float, float, float, float, float, float],
    min_valid_fraction: float = 0.5,
) -> tuple[np.ndarray, np.ndarray]:
    """Area/block-average `src_values` onto a target grid requiring >= 50% valid sub-pixels.

    Every target cell aggregates all finite source pixels whose centers fall within the
    target pixel rectangle `[x0, x1) x (y1, y0]`. If the fraction of valid source sub-pixels
    falling in the cell is strictly below `min_valid_fraction`, or no source centers fall in
    the cell, the target cell is marked `NaN` (`valid=False`)—never zero-filled.
    """
    if not (0.0 < min_valid_fraction <= 1.0):
        raise EvaluationContractError(
            f"min_valid_fraction must be in (0, 1]; got {min_valid_fraction}."
        )
    src = np.asarray(src_values, dtype=np.float64)
    mask = np.asarray(src_mask, dtype=bool) & np.isfinite(src)
    src_rows, src_cols = src.shape
    dst_rows, dst_cols = dst_shape

    sa, _, sc, _, se, sf = validate_affine_transform(src_transform)
    da, _, dc, _, de, df = validate_affine_transform(dst_transform)

    # Compute source pixel centers in map coordinates
    src_x = sc + (np.arange(src_cols, dtype=np.float64) + 0.5) * sa
    src_y = sf + (np.arange(src_rows, dtype=np.float64) + 0.5) * se

    # Map source centers to destination pixel indices (floor along x, floor along -y)
    dst_col_idx = np.floor((src_x - dc) / da).astype(np.int64)
    dst_row_idx = np.floor((src_y - df) / de).astype(np.int64)  # de < 0 and src_y <= df

    # Estimate nominal number of source sub-pixels per destination cell along each axis
    expected_x = max(1.0, da / sa)
    expected_y = max(1.0, abs(de) / abs(se))
    nominal_subpixels = expected_x * expected_y

    out_vals = np.full((dst_rows, dst_cols), np.nan, dtype=np.float64)
    out_mask = np.zeros((dst_rows, dst_cols), dtype=bool)

    col_in_bounds = (dst_col_idx >= 0) & (dst_col_idx < dst_cols)
    row_in_bounds = (dst_row_idx >= 0) & (dst_row_idx < dst_rows)
    if not np.any(col_in_bounds) or not np.any(row_in_bounds):
        return out_vals, out_mask

    r_indices = np.flatnonzero(row_in_bounds)
    c_indices = np.flatnonzero(col_in_bounds)
    sub_src = src[np.ix_(r_indices, c_indices)]
    sub_mask = mask[np.ix_(r_indices, c_indices)]

    dr_grid = dst_row_idx[r_indices][:, None]
    dc_grid = dst_col_idx[c_indices][None, :]
    flat_dst = (dr_grid * dst_cols + dc_grid).ravel()
    flat_valid = sub_mask.ravel()
    flat_vals = np.where(flat_valid, sub_src.ravel(), 0.0)

    n_cells = dst_rows * dst_cols
    total_counts = np.bincount(flat_dst, minlength=n_cells).astype(np.float64)
    valid_counts = np.bincount(flat_dst, weights=flat_valid.astype(np.float64), minlength=n_cells)
    value_sums = np.bincount(flat_dst, weights=flat_vals, minlength=n_cells)

    # Use actual overlapping count when >= 1, scaled against nominal subpixel count on boundaries
    denom = np.maximum(total_counts, nominal_subpixels)
    with np.errstate(divide="ignore", invalid="ignore"):
        valid_fraction = np.where(denom > 0.0, valid_counts / denom, 0.0)
        means = np.where(valid_counts > 0.0, value_sums / valid_counts, np.nan)

    keep = (valid_counts > 0.0) & (valid_fraction >= min_valid_fraction - 1e-12)
    out_vals_flat = out_vals.ravel()
    out_mask_flat = out_mask.ravel()
    out_vals_flat[keep] = means[keep]
    out_mask_flat[keep] = True

    return out_vals, out_mask


def resample_nearest_to_target(
    src_values: np.ndarray,
    src_mask: np.ndarray,
    src_transform: tuple[float, float, float, float, float, float],
    dst_shape: tuple[int, int],
    dst_transform: tuple[float, float, float, float, float, float],
) -> tuple[np.ndarray, np.ndarray]:
    """Sample `src_values` at `dst` pixel centers via nearest-neighbor without NoData imputation."""
    src = np.asarray(src_values, dtype=np.float64)
    mask = np.asarray(src_mask, dtype=bool) & np.isfinite(src)
    src_rows, src_cols = src.shape
    dst_rows, dst_cols = dst_shape

    sa, _, sc, _, se, sf = validate_affine_transform(src_transform)
    da, _, dc, _, de, df = validate_affine_transform(dst_transform)

    dst_x = dc + (np.arange(dst_cols, dtype=np.float64) + 0.5) * da
    dst_y = df + (np.arange(dst_rows, dtype=np.float64) + 0.5) * de

    src_c = np.floor((dst_x - sc) / sa).astype(np.int64)
    src_r = np.floor((dst_y - sf) / se).astype(np.int64)

    valid_c = (src_c >= 0) & (src_c < src_cols)
    valid_r = (src_r >= 0) & (src_r < src_rows)

    out_vals = np.full((dst_rows, dst_cols), np.nan, dtype=np.float64)
    out_mask = np.zeros((dst_rows, dst_cols), dtype=bool)

    if not np.any(valid_c) or not np.any(valid_r):
        return out_vals, out_mask

    rr = np.flatnonzero(valid_r)
    cc = np.flatnonzero(valid_c)
    sampled_vals = src[np.ix_(src_r[rr], src_c[cc])]
    sampled_mask = mask[np.ix_(src_r[rr], src_c[cc])]

    out_vals[np.ix_(rr, cc)] = np.where(sampled_mask, sampled_vals, np.nan)
    out_mask[np.ix_(rr, cc)] = sampled_mask
    return out_vals, out_mask


def reproject_grid_to_utm(
    grid: RasterGrid,
    target_epsg: int,
    target_shape: tuple[int, int],
    target_transform: tuple[float, float, float, float, float, float],
    method: str = "average",
) -> RasterGrid:
    """Reproject a `RasterGrid` onto a target UTM grid, preferring `rasterio` across CRS."""
    validate_utm_epsg(target_epsg)
    validate_affine_transform(target_transform)

    if grids_match_exactly(
        grid.shape, grid.transform, grid.crs_epsg, target_shape, target_transform, target_epsg
    ):
        return grid

    if grid.crs_epsg == target_epsg:
        if method == "average":
            vals, mask = block_average_to_target(
                grid.values, grid.effective_mask, grid.transform, target_shape, target_transform
            )
            std_vals = (
                block_average_to_target(
                    grid.std_err,
                    grid.effective_mask,
                    grid.transform,
                    target_shape,
                    target_transform,
                )[0]
                if grid.std_err is not None
                else None
            )
            coh_vals = (
                block_average_to_target(
                    grid.temporal_coherence,
                    grid.effective_mask,
                    grid.transform,
                    target_shape,
                    target_transform,
                )[0]
                if grid.temporal_coherence is not None
                else None
            )
        elif method == "nearest":
            vals, mask = resample_nearest_to_target(
                grid.values, grid.effective_mask, grid.transform, target_shape, target_transform
            )
            std_vals = (
                resample_nearest_to_target(
                    grid.std_err,
                    grid.effective_mask,
                    grid.transform,
                    target_shape,
                    target_transform,
                )[0]
                if grid.std_err is not None
                else None
            )
            coh_vals = (
                resample_nearest_to_target(
                    grid.temporal_coherence,
                    grid.effective_mask,
                    grid.transform,
                    target_shape,
                    target_transform,
                )[0]
                if grid.temporal_coherence is not None
                else None
            )
        else:
            raise EvaluationContractError(f"Unsupported resampling method '{method}'.")

        return RasterGrid(
            values=vals,
            valid_mask=mask,
            crs_epsg=target_epsg,
            transform=target_transform,
            std_err=std_vals,
            temporal_coherence=coh_vals,
            units=grid.units,
            geometry=grid.geometry,
            metadata=grid.metadata,
        )

    if not HAS_RASTERIO:
        raise EvaluationContractError(
            f"Cross-CRS reprojection from EPSG:{grid.crs_epsg} to EPSG:{target_epsg} "
            "requires `rasterio` and `pyproj`."
        )

    resampling_enum = Resampling.average if method == "average" else Resampling.nearest
    src_vals = np.where(grid.effective_mask, grid.values, np.nan).astype(np.float64)
    dst_vals = np.full(target_shape, np.nan, dtype=np.float64)
    src_affine = Affine(*grid.transform)
    dst_affine = Affine(*target_transform)

    reproject(
        source=src_vals,
        destination=dst_vals,
        src_transform=src_affine,
        src_crs=f"EPSG:{grid.crs_epsg}",
        src_nodata=np.nan,
        dst_transform=dst_affine,
        dst_crs=f"EPSG:{target_epsg}",
        dst_nodata=np.nan,
        resampling=resampling_enum,
    )
    dst_mask = np.isfinite(dst_vals)
    dst_std = None
    if grid.std_err is not None:
        dst_std = np.full(target_shape, np.nan, dtype=np.float64)
        reproject(
            source=np.where(grid.effective_mask, grid.std_err, np.nan).astype(np.float64),
            destination=dst_std,
            src_transform=src_affine,
            src_crs=f"EPSG:{grid.crs_epsg}",
            src_nodata=np.nan,
            dst_transform=dst_affine,
            dst_crs=f"EPSG:{target_epsg}",
            dst_nodata=np.nan,
            resampling=resampling_enum,
        )
    dst_coh = None
    if grid.temporal_coherence is not None:
        dst_coh = np.full(target_shape, np.nan, dtype=np.float64)
        reproject(
            source=np.where(grid.effective_mask, grid.temporal_coherence, np.nan).astype(
                np.float64
            ),
            destination=dst_coh,
            src_transform=src_affine,
            src_crs=f"EPSG:{grid.crs_epsg}",
            src_nodata=np.nan,
            dst_transform=dst_affine,
            dst_crs=f"EPSG:{target_epsg}",
            dst_nodata=np.nan,
            resampling=resampling_enum,
        )

    return RasterGrid(
        values=dst_vals,
        valid_mask=dst_mask,
        crs_epsg=target_epsg,
        transform=target_transform,
        std_err=dst_std,
        temporal_coherence=dst_coh,
        units=grid.units,
        geometry=grid.geometry,
        metadata=grid.metadata,
    )


def align_baseline_and_candidate(
    baseline: RasterGrid,
    candidate: RasterGrid,
    *,
    aoi_mask_b0: np.ndarray | None = None,
    min_valid_fraction: float = 0.5,
) -> AlignedPairGrids:
    """Align baseline `B0` and candidate `EXP` grids under EVALUATION_PROTOCOL.md Section 4.

    Rules enforced:
    1. Both grids must share a valid metric UTM CRS (reprojected onto `B0` CRS if different).
    2. When `EXP` is coarser than `B0`, `B0` is block-averaged down onto `EXP`'s grid
       requiring >= 50% valid fine sub-pixels per coarse cell (`block_average`).
    3. `EXP` is also sampled onto `B0`'s fine grid (`nearest`) strictly for `Delta_Hotspot`
       peak attenuation checks without smoothing `B0`.
    4. `NoData` pixels are never imputed or zero-filled; all bulk metrics evaluate over the
       strict intersection mask `M_common = M_B0 & M_EXP & finite(B0) & finite(EXP)`.
    """
    if baseline.geometry != candidate.geometry:
        raise EvaluationContractError(
            f"Geometry mismatch: baseline is '{baseline.geometry}', candidate is '{candidate.geometry}'."
        )
    if baseline.units != candidate.units:
        raise EvaluationContractError(
            f"Units mismatch: baseline is '{baseline.units}', candidate is '{candidate.units}'."
        )

    target_epsg = baseline.crs_epsg
    b0_dx, b0_dy = baseline.pixel_size_m
    exp_dx, exp_dy = candidate.pixel_size_m
    b0_res = max(b0_dx, b0_dy)
    exp_res = max(exp_dx, exp_dy)

    # Reproject candidate to baseline CRS if UTM zones differ
    cand_in_b0_crs = (
        candidate
        if candidate.crs_epsg == target_epsg
        else reproject_grid_to_utm(
            candidate,
            target_epsg=target_epsg,
            target_shape=candidate.shape,
            target_transform=candidate.transform,
            method="nearest",
        )
    )

    if grids_match_exactly(
        baseline.shape,
        baseline.transform,
        target_epsg,
        cand_in_b0_crs.shape,
        cand_in_b0_crs.transform,
        cand_in_b0_crs.crs_epsg,
    ):
        bulk_transform = baseline.transform
        bulk_shape = baseline.shape
        b0_bulk = np.where(baseline.effective_mask, baseline.values, np.nan)
        b0_bulk_mask = baseline.effective_mask
        b0_std_bulk = (
            np.where(b0_bulk_mask, baseline.std_err, np.nan)
            if baseline.std_err is not None
            else None
        )
        exp_bulk = np.where(cand_in_b0_crs.effective_mask, cand_in_b0_crs.values, np.nan)
        exp_bulk_mask = cand_in_b0_crs.effective_mask
        exp_std_bulk = (
            np.where(exp_bulk_mask, cand_in_b0_crs.std_err, np.nan)
            if cand_in_b0_crs.std_err is not None
            else None
        )
        exp_coh_bulk = (
            np.where(exp_bulk_mask, cand_in_b0_crs.temporal_coherence, np.nan)
            if cand_in_b0_crs.temporal_coherence is not None
            else None
        )
        resampling_method = "exact_grid_match"
        exp_fine = exp_bulk
        exp_fine_mask = exp_bulk_mask
    elif exp_res >= b0_res * (1.0 - 1e-6):
        # Coarser or equal-res shifted candidate: coarsen B0 onto EXP grid via block-average
        bulk_transform = cand_in_b0_crs.transform
        bulk_shape = cand_in_b0_crs.shape
        b0_bulk, b0_bulk_mask = block_average_to_target(
            baseline.values,
            baseline.effective_mask,
            baseline.transform,
            bulk_shape,
            bulk_transform,
            min_valid_fraction=min_valid_fraction,
        )
        b0_std_bulk = (
            block_average_to_target(
                baseline.std_err,
                baseline.effective_mask,
                baseline.transform,
                bulk_shape,
                bulk_transform,
                min_valid_fraction=min_valid_fraction,
            )[0]
            if baseline.std_err is not None
            else None
        )
        exp_bulk = np.where(cand_in_b0_crs.effective_mask, cand_in_b0_crs.values, np.nan)
        exp_bulk_mask = cand_in_b0_crs.effective_mask
        exp_std_bulk = (
            np.where(exp_bulk_mask, cand_in_b0_crs.std_err, np.nan)
            if cand_in_b0_crs.std_err is not None
            else None
        )
        exp_coh_bulk = (
            np.where(exp_bulk_mask, cand_in_b0_crs.temporal_coherence, np.nan)
            if cand_in_b0_crs.temporal_coherence is not None
            else None
        )
        resampling_method = "block_average"

        # Fine-grid hotspot comparison: upsample EXP onto B0's native fine grid without blurring
        exp_fine, exp_fine_mask = resample_nearest_to_target(
            cand_in_b0_crs.values,
            cand_in_b0_crs.effective_mask,
            cand_in_b0_crs.transform,
            baseline.shape,
            baseline.transform,
        )
    else:
        # Candidate finer than B0: block-average candidate down onto B0 grid
        bulk_transform = baseline.transform
        bulk_shape = baseline.shape
        b0_bulk = np.where(baseline.effective_mask, baseline.values, np.nan)
        b0_bulk_mask = baseline.effective_mask
        b0_std_bulk = (
            np.where(b0_bulk_mask, baseline.std_err, np.nan)
            if baseline.std_err is not None
            else None
        )
        exp_bulk, exp_bulk_mask = block_average_to_target(
            cand_in_b0_crs.values,
            cand_in_b0_crs.effective_mask,
            cand_in_b0_crs.transform,
            bulk_shape,
            bulk_transform,
            min_valid_fraction=min_valid_fraction,
        )
        exp_std_bulk = (
            block_average_to_target(
                cand_in_b0_crs.std_err,
                cand_in_b0_crs.effective_mask,
                cand_in_b0_crs.transform,
                bulk_shape,
                bulk_transform,
                min_valid_fraction=min_valid_fraction,
            )[0]
            if cand_in_b0_crs.std_err is not None
            else None
        )
        exp_coh_bulk = (
            block_average_to_target(
                cand_in_b0_crs.temporal_coherence,
                cand_in_b0_crs.effective_mask,
                cand_in_b0_crs.transform,
                bulk_shape,
                bulk_transform,
                min_valid_fraction=min_valid_fraction,
            )[0]
            if cand_in_b0_crs.temporal_coherence is not None
            else None
        )
        resampling_method = "block_average"
        exp_fine = exp_bulk
        exp_fine_mask = exp_bulk_mask

    # AOI mask mapped onto the bulk grid
    if aoi_mask_b0 is not None:
        aoi_arr = np.asarray(aoi_mask_b0, dtype=bool)
        if aoi_arr.shape != baseline.shape:
            raise EvaluationContractError(
                f"aoi_mask_b0 shape {aoi_arr.shape} does not match baseline shape {baseline.shape}."
            )
        if bulk_shape == baseline.shape and bulk_transform == baseline.transform:
            aoi_bulk = aoi_arr
        else:
            _, aoi_bulk = block_average_to_target(
                aoi_arr.astype(np.float64),
                aoi_arr,
                baseline.transform,
                bulk_shape,
                bulk_transform,
                min_valid_fraction=min_valid_fraction,
            )
    else:
        aoi_bulk = np.ones(bulk_shape, dtype=bool)

    b0_bulk_eff = b0_bulk_mask & np.isfinite(b0_bulk) & aoi_bulk
    exp_bulk_eff = exp_bulk_mask & np.isfinite(exp_bulk) & aoi_bulk
    common_mask = b0_bulk_eff & exp_bulk_eff

    b0_count = int(np.count_nonzero(b0_bulk_eff))
    exp_count = int(np.count_nonzero(exp_bulk_eff))
    common_count = int(np.count_nonzero(common_mask))
    aoi_count = int(np.count_nonzero(aoi_bulk))

    if aoi_count == 0:
        raise EvaluationContractError("AOI mask contains 0 pixels on the evaluation grid.")
    if b0_count == 0:
        raise EvaluationContractError("Baseline B0 has 0 valid pixels inside the evaluation AOI.")
    if common_count == 0:
        raise EvaluationContractError(
            "Strict NoData intersection M_common = M_B0 & M_EXP contains 0 valid pixels."
        )

    retention_pct = 100.0 * (common_count / b0_count)
    sym_diff_count = int(np.count_nonzero(b0_bulk_eff ^ exp_bulk_eff))
    mask_diff_pct = 100.0 * (sym_diff_count / aoi_count)

    b0_fine = np.where(baseline.effective_mask, baseline.values, np.nan)
    fine_common = baseline.effective_mask & exp_fine_mask & np.isfinite(exp_fine)

    return AlignedPairGrids(
        crs_epsg=target_epsg,
        bulk_transform=bulk_transform,
        bulk_shape=bulk_shape,
        b0_bulk=np.where(common_mask, b0_bulk, np.nan),
        exp_bulk=np.where(common_mask, exp_bulk, np.nan),
        b0_std_bulk=np.where(common_mask, b0_std_bulk, np.nan) if b0_std_bulk is not None else None,
        exp_std_bulk=np.where(common_mask, exp_std_bulk, np.nan)
        if exp_std_bulk is not None
        else None,
        exp_coherence_bulk=np.where(common_mask, exp_coh_bulk, np.nan)
        if exp_coh_bulk is not None
        else None,
        b0_bulk_mask=b0_bulk_eff,
        exp_bulk_mask=exp_bulk_eff,
        common_mask=common_mask,
        aoi_mask=aoi_bulk,
        resampling_method=resampling_method,
        b0_native_res_m=b0_res,
        exp_native_res_m=exp_res,
        b0_fine=b0_fine,
        exp_upsampled_fine=np.where(fine_common, exp_fine, np.nan),
        fine_common_mask=fine_common,
        fine_transform=baseline.transform,
        b0_valid_count=b0_count,
        exp_valid_count=exp_count,
        common_valid_count=common_count,
        aoi_pixel_count=aoi_count,
        b0_coverage_pct=100.0 * (b0_count / aoi_count),
        exp_coverage_pct=100.0 * (exp_count / aoi_count),
        valid_pixel_retention_pct=retention_pct,
        mask_diff_pct=mask_diff_pct,
    )
