"""Optional post-core geospatial overlays X1 (NISAR pattern check) and X2 (CGWB wells) (MOD-09)."""

from __future__ import annotations

import importlib.util
import json
import logging
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, Mapping, Sequence

import numpy as np

try:
    import rasterio
    from rasterio.warp import Resampling, reproject

    HAS_RASTERIO = True
except ImportError:  # pragma: no cover - optional in minimal CPU lock environment
    rasterio = None  # type: ignore[assignment]
    Resampling = None  # type: ignore[assignment]
    reproject = None  # type: ignore[assignment]
    HAS_RASTERIO = False

try:
    from pyproj import Transformer

    HAS_PYPROJ = True
except ImportError:  # pragma: no cover - optional in minimal CPU lock environment
    Transformer = None  # type: ignore[assignment]
    HAS_PYPROJ = False

from dhara_drishti.mapping.schemas import (
    CGWBWellObservation,
    MappingError,
    OverlayResult,
    ensure_writable_mplconfigdir,
    extract_field,
    mapping_stage_profiler,
)

LOGGER = logging.getLogger("dhara_drishti.mapping.overlays")
HAS_MATPLOTLIB = importlib.util.find_spec("matplotlib") is not None


def _load_plt():
    if not HAS_MATPLOTLIB:
        raise MappingError(
            "MOD-09 overlay plotting requires 'matplotlib'. Install matplotlib in your environment."
        )
    ensure_writable_mplconfigdir()
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import TwoSlopeNorm

    return plt, TwoSlopeNorm


def _require_overlay_deps() -> None:
    missing = [
        name
        for name, ok in (
            ("rasterio", HAS_RASTERIO),
            ("pyproj", HAS_PYPROJ),
            ("matplotlib", HAS_MATPLOTLIB),
        )
        if not ok
    ]
    if missing:
        raise MappingError(f"MOD-09 overlays require optional package(s): {', '.join(missing)}.")


X1_CAVEAT = (
    "X1 NISAR spatial pattern cross-check only (post-21 Oct 2026 L-band GUNW); "
    "does NOT represent multi-year subsidence velocity (DEC-05)."
)
X2_CAVEAT = (
    "X2 CGWB groundwater level overlay provides hydrological attribution context only; "
    "not standalone geodetic truth or hazard forecasting."
)


def _average_ranks(arr: np.ndarray) -> np.ndarray:
    """Compute tie-aware average ranks using pure NumPy."""
    order = np.argsort(arr, kind="mergesort")
    sorted_vals = arr[order]
    n = sorted_vals.size
    ranks_sorted = np.empty(n, dtype=np.float64)
    i = 0
    while i < n:
        j = i + 1
        while j < n and sorted_vals[j] == sorted_vals[i]:
            j += 1
        avg_rank = 0.5 * (i + j - 1) + 1.0
        ranks_sorted[i:j] = avg_rank
        i = j
    ranks = np.empty(n, dtype=np.float64)
    ranks[order] = ranks_sorted
    return ranks


def _pearson_1d(x: np.ndarray, y: np.ndarray) -> float | None:
    xc = x - np.mean(x)
    yc = y - np.mean(y)
    denom = float(np.sqrt(np.sum(xc * xc) * np.sum(yc * yc)))
    if denom <= 1e-12:
        return None
    val = float(np.sum(xc * yc) / denom)
    return val if np.isfinite(val) else None


def _safe_correlations(x: np.ndarray, y: np.ndarray) -> tuple[float | None, float | None]:
    x64 = np.asarray(x, dtype=np.float64)
    y64 = np.asarray(y, dtype=np.float64)
    if x64.size < 3 or y64.size < 3:
        return None, None
    if float(np.std(x64)) <= 1e-12 or float(np.std(y64)) <= 1e-12:
        return None, None
    r_val = _pearson_1d(x64, y64)
    rho_val = _pearson_1d(_average_ranks(x64), _average_ranks(y64))
    return r_val, rho_val


def _select_nisar_subdataset(subdatasets: Sequence[str]) -> str:
    """Pick the primary unwrapped phase / displacement subdataset from a NISAR GUNW container."""
    candidates = [str(s) for s in subdatasets if str(s).strip()]
    if not candidates:
        raise MappingError("NISAR container reported zero readable raster bands or subdatasets.")

    def _score(uri: str) -> tuple[int, int, int]:
        low = uri.lower()
        return (
            1 if ("unwrappedphase" in low or "velocity" in low or "displacement" in low) else 0,
            1 if "frequencya" in low else 0,
            1 if ("/hh/" in low or "/vv/" in low) else 0,
        )

    ranked = sorted(candidates, key=_score, reverse=True)
    if _score(ranked[0])[0] == 0:
        raise MappingError(
            "Could not identify a NISAR unwrapped phase or displacement subdataset; "
            f"available subdatasets: {candidates[:5]}"
        )
    return ranked[0]


def _to_netcdf_nisar_uri(hdf5_uri: str) -> str | None:
    """Convert GDAL `HDF5:<file>://<group>` URI into CF-aware `NETCDF:"<file>":/<group>`."""
    if not hdf5_uri.startswith("HDF5:") or "://" not in hdf5_uri:
        return None
    prefix, group_path = hdf5_uri.rsplit("://", 1)
    file_part = prefix[len("HDF5:") :].strip().strip('"')
    clean_group = "/" + group_path.lstrip("/")
    if not file_part or clean_group == "/":
        return None
    return f'NETCDF:"{file_part}":{clean_group}'


@contextmanager
def _open_nisar_dataset(nisar_raster_path: Path | str) -> Iterator[Any]:
    """Open either a GeoTIFF/GDAL URI or a multi-subdataset NISAR L2 GUNW HDF5 file."""
    raw_ref = str(nisar_raster_path)
    is_gdal_uri = raw_ref.startswith(("HDF5:", "NETCDF:"))
    if not is_gdal_uri:
        nisar_path = Path(nisar_raster_path)
        if not nisar_path.exists():
            raise MappingError(f"NISAR raster not found: {nisar_path}")
        open_target: Path | str = nisar_path
    else:
        open_target = raw_ref

    with rasterio.open(open_target) as src:
        if src.count >= 1:
            if src.crs is not None or not str(open_target).startswith("HDF5:"):
                yield src
                return
            nc_direct = _to_netcdf_nisar_uri(str(open_target))
            if nc_direct is None:
                yield src
                return
        else:
            nc_direct = None
            subdatasets = list(getattr(src, "subdatasets", ()) or ())

    if nc_direct is not None:
        with rasterio.open(nc_direct) as nc_src:
            yield nc_src
            return

    sub_uri = _select_nisar_subdataset(subdatasets)
    with rasterio.open(sub_uri) as sub_src:
        if sub_src.crs is not None or not sub_uri.startswith("HDF5:"):
            yield sub_src
            return
    nc_uri = _to_netcdf_nisar_uri(sub_uri)
    if nc_uri is not None:
        with rasterio.open(nc_uri) as nc_src:
            yield nc_src
            return
    with rasterio.open(sub_uri) as sub_src:
        yield sub_src


def overlay_nisar_spatial_check(
    insar_geotiff_path: Path,
    nisar_raster_path: Path | str,
    out_dir: Path,
    *,
    min_valid_overlap_pct: float = 10.0,
    resampling: Any = None,
    ledger: Any = None,
) -> OverlayResult:
    """Align an optional NISAR L-band GUNW raster onto the InSAR UTM grid and compare patterns (`X1`)."""
    _require_overlay_deps()
    if resampling is None:
        resampling = Resampling.bilinear
    insar_path = Path(insar_geotiff_path)
    if not insar_path.exists():
        raise MappingError(f"InSAR GeoTIFF not found: {insar_path}")

    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    with mapping_stage_profiler("mapping_overlay_x1_nisar", out_path, ledger):
        with rasterio.open(insar_path) as src_insar:
            if src_insar.crs is None:
                raise MappingError(f"InSAR GeoTIFF {insar_path} has no CRS.")
            insar_arr = src_insar.read(1).astype(np.float32)
            if src_insar.nodata is not None and not np.isnan(src_insar.nodata):
                insar_arr = np.where(insar_arr == src_insar.nodata, np.nan, insar_arr)
            dst_crs = src_insar.crs
            dst_transform = src_insar.transform
            dst_shape = insar_arr.shape

        nisar_aligned = np.full(dst_shape, np.nan, dtype=np.float32)
        with _open_nisar_dataset(nisar_raster_path) as src_nisar:
            if src_nisar.crs is None:
                raise MappingError(f"NISAR raster {nisar_raster_path} has no CRS.")
            src_arr = src_nisar.read(1).astype(np.float32)
            if src_nisar.nodata is not None and not np.isnan(src_nisar.nodata):
                src_arr = np.where(src_arr == src_nisar.nodata, np.nan, src_arr)

            reproject(
                source=src_arr,
                destination=nisar_aligned,
                src_transform=src_nisar.transform,
                src_crs=src_nisar.crs,
                src_nodata=float("nan"),
                dst_transform=dst_transform,
                dst_crs=dst_crs,
                dst_nodata=float("nan"),
                resampling=resampling,
            )

        insar_valid = np.isfinite(insar_arr)
        nisar_valid = np.isfinite(nisar_aligned)
        common_mask = insar_valid & nisar_valid
        insar_count = int(np.count_nonzero(insar_valid))
        common_count = int(np.count_nonzero(common_mask))
        if insar_count == 0 or common_count == 0:
            raise MappingError(
                "Zero overlapping valid finite pixels between Sentinel-1 InSAR and NISAR rasters."
            )

        overlap_pct = 100.0 * float(common_count) / float(insar_count)
        if overlap_pct < float(min_valid_overlap_pct):
            raise MappingError(
                f"NISAR valid spatial overlap {overlap_pct:.2f}% is below required "
                f"min_valid_overlap_pct={min_valid_overlap_pct:.2f}%."
            )

        pearson_r, spearman_rho = _safe_correlations(
            insar_arr[common_mask], nisar_aligned[common_mask]
        )

        aligned_tif = out_path / "x1_nisar_aligned.tif"
        with rasterio.open(
            aligned_tif,
            "w",
            driver="GTiff",
            height=dst_shape[0],
            width=dst_shape[1],
            count=1,
            dtype="float32",
            crs=dst_crs,
            transform=dst_transform,
            nodata=float("nan"),
            compress="deflate",
        ) as dst:
            dst.write(np.where(common_mask, nisar_aligned, np.nan).astype(np.float32), 1)
            dst.update_tags(
                OVERLAY="X1_NISAR",
                RESAMPLING=resampling.name,
                CAVEAT=X1_CAVEAT,
            )

        fig_path = out_path / "x1_nisar_crosscheck.png"
        plt, TwoSlopeNorm = _load_plt()
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.6), constrained_layout=True)
        cmap = plt.get_cmap("RdBu").with_extremes(bad="#e5e7eb")

        vmax1 = max(float(np.nanpercentile(np.abs(insar_arr[common_mask]), 98)), 1.0)
        im1 = ax1.imshow(
            np.where(common_mask, insar_arr, np.nan),
            cmap=cmap,
            norm=TwoSlopeNorm(vmin=-vmax1, vcenter=0.0, vmax=vmax1),
            interpolation="nearest",
        )
        fig.colorbar(im1, ax=ax1, fraction=0.046, pad=0.04).set_label("Sentinel-1 LOS (mm/yr)")
        ax1.set_title("Sentinel-1 LOS Velocity (Common Mask)")

        vmax2 = max(float(np.nanpercentile(np.abs(nisar_aligned[common_mask]), 98)), 1e-3)
        im2 = ax2.imshow(
            np.where(common_mask, nisar_aligned, np.nan),
            cmap=cmap,
            norm=TwoSlopeNorm(vmin=-vmax2, vcenter=0.0, vmax=vmax2),
            interpolation="nearest",
        )
        fig.colorbar(im2, ax=ax2, fraction=0.046, pad=0.04).set_label("NISAR Aligned Signal")
        ax2.set_title(
            f"Aligned NISAR Pattern (r={pearson_r:.2f})"
            if pearson_r is not None
            else "Aligned NISAR Pattern"
        )

        fig.suptitle(
            "X1 Optional NISAR Spatial Pattern Cross-Check", fontsize=11.5, fontweight="bold"
        )
        fig.text(0.5, 0.005, X1_CAVEAT, ha="center", fontsize=7.5, color="#374151")
        fig.savefig(fig_path, dpi=180, bbox_inches="tight")
        plt.close(fig)

        summary_payload = {
            "overlay_type": "X1_NISAR",
            "insar_geotiff": str(insar_path),
            "nisar_raster": str(nisar_raster_path),
            "aligned_raster": str(aligned_tif),
            "crs": str(dst_crs),
            "resampling": resampling.name,
            "common_valid_pixels": common_count,
            "overlap_pct_of_insar": overlap_pct,
            "pearson_r": pearson_r,
            "spearman_rho": spearman_rho,
            "caveat": X1_CAVEAT,
        }
        summary_json = out_path / "x1_nisar_crosscheck.json"
        summary_json.write_text(json.dumps(summary_payload, indent=2), encoding="utf-8")

    return OverlayResult(
        overlay_type="X1_NISAR",
        out_dir=out_path,
        summary_json=summary_json,
        figure_path=fig_path,
        aligned_raster_path=aligned_tif,
        matched_count=common_count,
        overlap_pct=overlap_pct,
        pearson_r=pearson_r,
        spearman_rho=spearman_rho,
        caveat=X1_CAVEAT,
        metadata=summary_payload,
    )


def _normalize_well(item: CGWBWellObservation | Mapping[str, Any]) -> CGWBWellObservation:
    if isinstance(item, CGWBWellObservation):
        return item
    return CGWBWellObservation(
        station_id=str(extract_field(item, "station_id", "unknown")),
        latitude=float(extract_field(item, "latitude")),
        longitude=float(extract_field(item, "longitude")),
        trend_mbgl_per_yr=float(extract_field(item, "trend_mbgl_per_yr")),
        mean_depth_mbgl=(
            float(item["mean_depth_mbgl"]) if item.get("mean_depth_mbgl") is not None else None
        ),
        observation_span=str(extract_field(item, "observation_span", "")),
        source=str(extract_field(item, "source", "India-WRIS / CGWB")),
    )


def overlay_cgwb_groundwater(
    insar_geotiff_path: Path,
    wells: Sequence[CGWBWellObservation | Mapping[str, Any]],
    out_dir: Path,
    *,
    sample_radius_m: float = 500.0,
    ledger: Any = None,
) -> OverlayResult:
    """Project CGWB monitoring wells (`EPSG:4326`) onto InSAR UTM map for attribution (`X2`)."""
    _require_overlay_deps()
    insar_path = Path(insar_geotiff_path)
    if not insar_path.exists():
        raise MappingError(f"InSAR GeoTIFF not found: {insar_path}")
    if not wells:
        raise MappingError("Cannot run X2 CGWB overlay with an empty well list.")
    if sample_radius_m <= 0.0:
        raise MappingError(f"sample_radius_m must be positive; got {sample_radius_m}.")

    normalized_wells = [_normalize_well(w) for w in wells]
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    with mapping_stage_profiler("mapping_overlay_x2_cgwb", out_path, ledger):
        with rasterio.open(insar_path) as src:
            if src.crs is None or not src.crs.is_projected:
                raise MappingError(f"InSAR GeoTIFF {insar_path} must have a projected UTM CRS.")
            vel = src.read(1).astype(np.float32)
            if src.nodata is not None and not np.isnan(src.nodata):
                vel = np.where(vel == src.nodata, np.nan, vel)
            transform = src.transform
            crs = src.crs
            height, width = vel.shape
            px_res = max(abs(float(transform.a)), abs(float(transform.e)))

        transformer = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
        radius_px = max(1, int(np.ceil(sample_radius_m / max(px_res, 1e-6))))

        matched_records: list[dict[str, Any]] = []
        matched_rows: list[float] = []
        matched_cols: list[float] = []
        matched_vel: list[float] = []
        matched_gw: list[float] = []

        for well in normalized_wells:
            x_utm, y_utm = transformer.transform(well.longitude, well.latitude)
            col_f, row_f = (~transform) @ (x_utm, y_utm)
            row_i, col_i = int(round(row_f)), int(round(col_f))
            in_bounds = 0 <= row_i < height and 0 <= col_i < width

            local_median: float | None = None
            sample_count = 0
            if in_bounds:
                r0 = max(0, row_i - radius_px)
                r1 = min(height, row_i + radius_px + 1)
                c0 = max(0, col_i - radius_px)
                c1 = min(width, col_i + radius_px + 1)
                rr, cc = np.ogrid[r0:r1, c0:c1]
                # Exact metric distance check using pixel center coordinates.
                xs_patch = transform.c + (cc + 0.5) * transform.a
                ys_patch = transform.f + (rr + 0.5) * transform.e
                dist_m = np.hypot(xs_patch - x_utm, ys_patch - y_utm)
                patch = vel[r0:r1, c0:c1]
                valid_patch = patch[(dist_m <= sample_radius_m) & np.isfinite(patch)]
                sample_count = int(valid_patch.size)
                if sample_count > 0:
                    local_median = float(np.median(valid_patch))
                    matched_rows.append(float(row_f))
                    matched_cols.append(float(col_f))
                    matched_vel.append(local_median)
                    matched_gw.append(well.trend_mbgl_per_yr)

            matched_records.append(
                {
                    "station_id": well.station_id,
                    "latitude": well.latitude,
                    "longitude": well.longitude,
                    "utm_x": float(x_utm),
                    "utm_y": float(y_utm),
                    "row": row_i,
                    "col": col_i,
                    "in_bounds": in_bounds,
                    "valid_sample_pixels": sample_count,
                    "insar_los_median_mmyr": local_median,
                    "cgwb_trend_mbgl_per_yr": well.trend_mbgl_per_yr,
                    "observation_span": well.observation_span,
                }
            )

        if not matched_vel:
            raise MappingError("No CGWB wells fell on valid finite InSAR pixels inside map bounds.")

        pearson_r, spearman_rho = _safe_correlations(
            np.asarray(matched_gw, dtype=np.float64),
            np.asarray(matched_vel, dtype=np.float64),
        )

        fig_path = out_path / "x2_cgwb_overlay.png"
        plt, TwoSlopeNorm = _load_plt()
        fig, (ax_map, ax_scat) = plt.subplots(1, 2, figsize=(11.6, 4.7), constrained_layout=True)

        cmap = plt.get_cmap("RdBu").with_extremes(bad="#e5e7eb")
        valid_vel = vel[np.isfinite(vel)]
        vmax = max(float(np.nanpercentile(np.abs(valid_vel), 98)), 1.0)
        im = ax_map.imshow(
            vel,
            cmap=cmap,
            norm=TwoSlopeNorm(vmin=-vmax, vcenter=0.0, vmax=vmax),
            interpolation="nearest",
        )
        fig.colorbar(im, ax=ax_map, fraction=0.046, pad=0.04).set_label("InSAR LOS (mm/yr)")
        sc = ax_map.scatter(
            matched_cols,
            matched_rows,
            c=matched_gw,
            cmap="YlOrRd",
            edgecolors="#111111",
            s=85,
            zorder=5,
        )
        fig.colorbar(sc, ax=ax_map, fraction=0.046, pad=0.14).set_label(
            "CGWB Trend (mbgl/yr, + = deeper water)"
        )
        ax_map.set_title(f"CGWB Wells Overlaid on InSAR LOS Map (n={len(matched_vel)})")
        ax_map.set_xlabel("X px")
        ax_map.set_ylabel("Y px")

        ax_scat.scatter(matched_gw, matched_vel, c="#1d3557", edgecolors="#111111", s=70)
        ax_scat.axhline(0.0, color="#6c757d", linestyle=":", linewidth=1.0)
        ax_scat.axvline(0.0, color="#6c757d", linestyle=":", linewidth=1.0)
        ax_scat.set_xlabel("CGWB Groundwater Depth Trend (mbgl/yr)")
        ax_scat.set_ylabel("Local InSAR LOS Velocity (mm/yr)")
        corr_txt = (
            f"r={pearson_r:.2f}, rho={spearman_rho:.2f}"
            if pearson_r is not None
            else "n<3 or zero variance"
        )
        ax_scat.set_title(f"Groundwater Trend vs. LOS Rate ({corr_txt})")
        ax_scat.grid(True, linestyle=":", alpha=0.5)

        engine = fig.get_layout_engine()
        if engine is not None and hasattr(engine, "set"):
            engine.set(rect=(0.0, 0.06, 1.0, 0.94))
        fig.suptitle(
            "X2 Optional CGWB Groundwater Attribution Overlay", fontsize=11.5, fontweight="bold"
        )
        fig.text(0.5, 0.012, X2_CAVEAT, ha="center", fontsize=7.5, color="#374151")
        fig.savefig(fig_path, dpi=180, bbox_inches="tight", pad_inches=0.18)
        plt.close(fig)

        summary_payload = {
            "overlay_type": "X2_CGWB",
            "insar_geotiff": str(insar_path),
            "crs": str(crs),
            "sample_radius_m": float(sample_radius_m),
            "total_wells_input": len(normalized_wells),
            "matched_valid_wells": len(matched_vel),
            "pearson_r": pearson_r,
            "spearman_rho": spearman_rho,
            "wells": matched_records,
            "caveat": X2_CAVEAT,
        }
        summary_json = out_path / "x2_cgwb_overlay.json"
        summary_json.write_text(json.dumps(summary_payload, indent=2), encoding="utf-8")

    return OverlayResult(
        overlay_type="X2_CGWB",
        out_dir=out_path,
        summary_json=summary_json,
        figure_path=fig_path,
        matched_count=len(matched_vel),
        pearson_r=pearson_r,
        spearman_rho=spearman_rho,
        caveat=X2_CAVEAT,
        metadata=summary_payload,
    )
