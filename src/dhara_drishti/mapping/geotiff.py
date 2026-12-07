"""Geocoded UTM GeoTIFF export with strict CRS, LOS/vertical, and NoData integrity (MOD-09)."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

try:
    import rasterio
    from affine import Affine
    from rasterio.transform import from_bounds

    HAS_RASTERIO = True
except ImportError:  # pragma: no cover - optional in minimal CPU lock environment
    Affine = None  # type: ignore[assignment]
    rasterio = None  # type: ignore[assignment]
    from_bounds = None  # type: ignore[assignment]
    HAS_RASTERIO = False

try:
    from pyproj import CRS, Transformer

    HAS_PYPROJ = True
except ImportError:  # pragma: no cover - optional in minimal CPU lock environment
    CRS = None  # type: ignore[assignment]
    Transformer = None  # type: ignore[assignment]
    HAS_PYPROJ = False

from dhara_drishti.mapping.schemas import (
    MapBundlePaths,
    MappingError,
    extract_field,
    format_iso_date,
    get_validation_disclaimer,
    mapping_stage_profiler,
)

LOGGER = logging.getLogger("dhara_drishti.mapping.geotiff")

BYTES_PER_GB = float(1024**3)


def _require_geo_deps() -> None:
    if not HAS_RASTERIO or not HAS_PYPROJ:
        missing = [
            name
            for name, ok in (("rasterio", HAS_RASTERIO), ("pyproj", HAS_PYPROJ))
            if not ok
        ]
        raise MappingError(
            f"MOD-09 GeoTIFF export requires optional geospatial package(s): {', '.join(missing)}. "
            "Install with `pip install -e .[geo]` or conda-forge."
        )


def _resolve_crs_epsg(product: Any, city: Any) -> int:
    _require_geo_deps()
    raw_epsg = (
        extract_field(product, "crs_epsg", None)
        or extract_field(city, "utm_epsg", None)
        or extract_field(city, "crs_epsg", None)
        or extract_field(extract_field(product, "metadata", {}), "crs_epsg", None)
    )
    if raw_epsg is None:
        raise MappingError(
            "Missing CRS EPSG code on both DeformationProductManifest and CityConfig."
        )
    try:
        epsg = int(raw_epsg)
        crs = CRS.from_epsg(epsg)
    except Exception as exc:
        raise MappingError(f"Invalid CRS EPSG {raw_epsg!r}: {exc}") from exc

    if not crs.is_projected:
        raise MappingError(
            f"EPSG:{epsg} ({crs.name}) is not a projected metric CRS; "
            "MOD-09 requires a projected UTM CRS."
        )
    return epsg


def _resolve_affine_transform(
    product: Any,
    city: Any,
    crs_epsg: int,
    width: int,
    height: int,
) -> Affine:
    raw_transform = extract_field(product, "transform", None) or extract_field(
        city, "transform", None
    )
    if raw_transform is not None:
        if isinstance(raw_transform, Affine):
            return raw_transform
        seq = tuple(float(v) for v in raw_transform)
        if len(seq) not in (6, 9):
            raise MappingError(
                f"Expected 6- or 9-element affine transform; got {len(seq)} elements."
            )
        return Affine(*seq[:6])

    bounds_utm = extract_field(product, "bounds_utm", None) or extract_field(
        city, "bounds_utm", None
    )
    if bounds_utm is not None:
        left, bottom, right, top = (float(v) for v in bounds_utm)
        if right <= left or top <= bottom:
            raise MappingError(f"Invalid UTM bounds {bounds_utm!r}.")
        return from_bounds(left, bottom, right, top, width, height)

    aoi_bounds = extract_field(city, "aoi_bounds", None) or extract_field(
        product, "aoi_bounds", None
    )
    if aoi_bounds is not None:
        if isinstance(aoi_bounds, dict):
            min_lon = float(aoi_bounds["min_lon"])
            min_lat = float(aoi_bounds["min_lat"])
            max_lon = float(aoi_bounds["max_lon"])
            max_lat = float(aoi_bounds["max_lat"])
        else:
            min_lon, min_lat, max_lon, max_lat = (float(v) for v in aoi_bounds)
        if max_lon <= min_lon or max_lat <= min_lat:
            raise MappingError(f"Invalid geographic aoi_bounds {aoi_bounds!r}.")
        transformer = Transformer.from_crs("EPSG:4326", f"EPSG:{crs_epsg}", always_xy=True)
        xs, ys = transformer.transform(
            [min_lon, max_lon, min_lon, max_lon],
            [min_lat, min_lat, max_lat, max_lat],
        )
        left, right = float(min(xs)), float(max(xs))
        bottom, top = float(min(ys)), float(max(ys))
        return from_bounds(left, bottom, right, top, width, height)

    raise MappingError(
        "Missing spatial transform: provide product.transform, bounds_utm, or city.aoi_bounds."
    )


def _validate_geometry_mode(product: Any) -> str:
    geometry = str(extract_field(product, "geometry", "LOS") or "LOS").strip().upper()
    metadata = extract_field(product, "metadata", {}) or {}
    if geometry == "LOS":
        return "LOS"
    if geometry == "VERTICAL":
        if bool(extract_field(metadata, "dual_track_decomposed", False)):
            return "VERTICAL"
        raise MappingError(
            "Refusing to label deformation product as 'VERTICAL' without explicit "
            "metadata['dual_track_decomposed']=True (DEC-11)."
        )
    raise MappingError(f"Unsupported deformation geometry mode {geometry!r}.")


def _write_single_band_geotiff(
    path: Path,
    array: np.ndarray,
    *,
    dtype: str,
    nodata: float | int | None,
    crs_epsg: int,
    transform: Affine,
    tags: dict[str, str],
    description: str,
) -> None:
    height, width = array.shape
    profile = {
        "driver": "GTiff",
        "height": height,
        "width": width,
        "count": 1,
        "dtype": dtype,
        "crs": CRS.from_epsg(crs_epsg),
        "transform": transform,
        "nodata": nodata,
        "compress": "deflate",
        "tiled": False,
    }
    with rasterio.open(path, "w", **profile) as dst:
        dst.write(array.astype(dtype), 1)
        dst.set_band_description(1, description)
        dst.update_tags(**tags)


def export_deformation_geotiffs(
    product: Any,
    out_dir: Path,
    city: Any = None,
    *,
    evaluation_grade: str = "C",
    ledger: Any = None,
    overwrite: bool = True,
    export_temporal_coherence: bool = True,
) -> MapBundlePaths:
    """Export masked UTM GeoTIFFs (`velocity_los_mmyr.tif`, `velocity_std_mmyr.tif`, `quality_mask.tif`).

    Preserves strict `NaN` NoData outside valid pixels, embeds explicit `LOS` vs `VERTICAL`,
    epoch span, config hash, and Validation Grade caveats in GeoTIFF tags and `map_manifest.json`.
    """
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    run_id = str(extract_field(product, "run_id", "unknown_run") or "unknown_run")
    city_id = str(
        extract_field(product, "city_id", None)
        or extract_field(city, "city_id", None)
        or "unknown_city"
    )
    experiment_id = str(extract_field(product, "experiment_id", "B0") or "B0")
    config_hash = str(extract_field(product, "config_hash", "") or "")
    units = str(extract_field(product, "units", "mm/yr") or "mm/yr")
    geometry = _validate_geometry_mode(product)
    grade, disclaimer = get_validation_disclaimer(evaluation_grade)

    vel_raw = extract_field(product, "velocity_los_mmyr", None)
    std_raw = extract_field(product, "velocity_std_mmyr", None)
    mask_raw = extract_field(product, "quality_mask", None)
    if vel_raw is None or std_raw is None or mask_raw is None:
        raise MappingError(
            "Product manifest must contain 'velocity_los_mmyr', 'velocity_std_mmyr', and 'quality_mask'."
        )

    vel = np.asarray(vel_raw, dtype=np.float32)
    vel_std = np.asarray(std_raw, dtype=np.float32)
    mask = np.asarray(mask_raw, dtype=bool)
    if vel.ndim != 2 or vel_std.shape != vel.shape or mask.shape != vel.shape:
        raise MappingError(
            f"Shape mismatch across product rasters: vel={vel.shape}, "
            f"std={vel_std.shape}, mask={mask.shape}."
        )

    height, width = vel.shape
    if height == 0 or width == 0:
        raise MappingError(f"Raster dimensions must be non-empty; got {vel.shape}.")

    valid_mask = mask & np.isfinite(vel)
    valid_count = int(np.count_nonzero(valid_mask))
    if valid_count == 0:
        raise MappingError("Quality mask contains 0 valid finite velocity pixels; refusing empty export.")

    temp_coh_raw = extract_field(product, "temporal_coherence", None)
    temp_coh: np.ndarray | None = None
    if export_temporal_coherence and temp_coh_raw is not None:
        temp_coh = np.asarray(temp_coh_raw, dtype=np.float32)
        if temp_coh.shape != vel.shape:
            raise MappingError(
                f"temporal_coherence shape {temp_coh.shape} does not match velocity shape {vel.shape}."
            )

    crs_epsg = _resolve_crs_epsg(product, city)
    transform = _resolve_affine_transform(product, city, crs_epsg, width, height)

    epoch_dates = tuple(extract_field(product, "epoch_dates", ()) or ())
    epoch_start = format_iso_date(epoch_dates[0]) if epoch_dates else ""
    epoch_end = format_iso_date(epoch_dates[-1]) if epoch_dates else ""

    ref_rc = extract_field(product, "reference_rc", None)
    ref_latlon = extract_field(product, "reference_latlon", None) or extract_field(
        city, "reference_latlon", None
    )
    prod_meta = extract_field(product, "metadata", {}) or {}
    sign_conv = str(
        extract_field(
            prod_meta,
            "phase_sign_convention",
            "positive_los_toward_satellite_negative_subsidence",
        )
    )

    vel_tif = out_path / "velocity_los_mmyr.tif"
    std_tif = out_path / "velocity_std_mmyr.tif"
    mask_tif = out_path / "quality_mask.tif"
    coh_tif = out_path / "temporal_coherence.tif"
    manifest_path = out_path / "map_manifest.json"

    if not overwrite:
        for target in (vel_tif, std_tif, mask_tif, manifest_path):
            if target.exists():
                raise MappingError(f"Target output {target} already exists and overwrite=False.")

    total_pixels = int(height * width)
    coverage_pct = float(100.0 * valid_count / total_pixels)
    created_utc = datetime.now(timezone.utc).isoformat()

    common_tags = {
        "AREA_OR_POINT": "Area",
        "PROJECT": "Dhara-Drishti",
        "RUN_ID": run_id,
        "CITY_ID": city_id,
        "EXPERIMENT_ID": experiment_id,
        "CONFIG_HASH": config_hash,
        "GEOMETRY_MODE": geometry,
        "UNITS": units,
        "PHASE_SIGN_CONVENTION": sign_conv,
        "CRS_EPSG": f"EPSG:{crs_epsg}",
        "EPOCH_START": epoch_start,
        "EPOCH_END": epoch_end,
        "EPOCH_COUNT": str(len(epoch_dates)),
        "REFERENCE_RC": json.dumps(list(ref_rc)) if ref_rc is not None else "null",
        "REFERENCE_LATLON": json.dumps(list(ref_latlon)) if ref_latlon is not None else "null",
        "VALID_PIXEL_COUNT": str(valid_count),
        "TOTAL_PIXEL_COUNT": str(total_pixels),
        "COVERAGE_PCT": f"{coverage_pct:.4f}",
        "VALIDATION_GRADE": grade,
        "VALIDATION_DISCLAIMER": disclaimer,
        "CREATED_UTC": created_utc,
    }

    vel_export = np.where(valid_mask, vel, np.nan).astype(np.float32)
    std_export = np.where(valid_mask & np.isfinite(vel_std), vel_std, np.nan).astype(np.float32)
    mask_export = np.where(valid_mask, 1, 0).astype(np.uint8)

    with mapping_stage_profiler(
        "mapping_geotiff_export", out_path, ledger, run_id=run_id, config_hash=config_hash
    ):
        _write_single_band_geotiff(
            vel_tif,
            vel_export,
            dtype="float32",
            nodata=float("nan"),
            crs_epsg=crs_epsg,
            transform=transform,
            tags={**common_tags, "LAYER": f"velocity_{geometry.lower()}_mmyr"},
            description=f"{geometry} deformation velocity ({units})",
        )
        _write_single_band_geotiff(
            std_tif,
            std_export,
            dtype="float32",
            nodata=float("nan"),
            crs_epsg=crs_epsg,
            transform=transform,
            tags={**common_tags, "LAYER": "velocity_std_mmyr"},
            description=f"{geometry} formal velocity standard error ({units})",
        )
        _write_single_band_geotiff(
            mask_tif,
            mask_export,
            dtype="uint8",
            nodata=255,
            crs_epsg=crs_epsg,
            transform=transform,
            tags={**common_tags, "LAYER": "quality_mask", "MASK_VALUES": "1=valid,0=masked"},
            description="Valid pixel quality mask (1=valid, 0=masked)",
        )

        exported_files = [vel_tif, std_tif, mask_tif]
        written_coh_tif: Path | None = None
        if temp_coh is not None:
            coh_export = np.where(valid_mask & np.isfinite(temp_coh), temp_coh, np.nan).astype(
                np.float32
            )
            _write_single_band_geotiff(
                coh_tif,
                coh_export,
                dtype="float32",
                nodata=float("nan"),
                crs_epsg=crs_epsg,
                transform=transform,
                tags={**common_tags, "LAYER": "temporal_coherence"},
                description="Temporal interferometric coherence (0..1)",
            )
            written_coh_tif = coh_tif
            exported_files.append(coh_tif)

        valid_vals = vel_export[valid_mask]
        valid_stds = std_export[valid_mask & np.isfinite(std_export)]
        summary_stats = {
            "velocity_min_mmyr": float(np.min(valid_vals)),
            "velocity_p5_mmyr": float(np.percentile(valid_vals, 5)),
            "velocity_median_mmyr": float(np.median(valid_vals)),
            "velocity_p95_mmyr": float(np.percentile(valid_vals, 95)),
            "velocity_max_mmyr": float(np.max(valid_vals)),
            "velocity_std_median_mmyr": float(np.median(valid_stds)) if valid_stds.size else None,
        }

        manifest_payload = {
            "run_id": run_id,
            "city_id": city_id,
            "experiment_id": experiment_id,
            "config_hash": config_hash,
            "geometry": geometry,
            "units": units,
            "phase_sign_convention": sign_conv,
            "crs_epsg": crs_epsg,
            "transform": list(transform)[:6],
            "shape": [height, width],
            "epoch_start": epoch_start,
            "epoch_end": epoch_end,
            "epoch_count": len(epoch_dates),
            "reference_rc": list(ref_rc) if ref_rc is not None else None,
            "reference_latlon": list(ref_latlon) if ref_latlon is not None else None,
            "valid_pixel_count": valid_count,
            "total_pixel_count": total_pixels,
            "coverage_pct": coverage_pct,
            "validation_grade": grade,
            "validation_disclaimer": disclaimer,
            "summary_stats": summary_stats,
            "artifacts": {
                "velocity_geotiff": str(vel_tif),
                "velocity_std_geotiff": str(std_tif),
                "quality_mask_geotiff": str(mask_tif),
                "temporal_coherence_geotiff": str(written_coh_tif) if written_coh_tif else None,
            },
            "created_utc": created_utc,
        }
        manifest_path.write_text(json.dumps(manifest_payload, indent=2), encoding="utf-8")
        exported_files.append(manifest_path)

        retained_bytes = sum(p.stat().st_size for p in exported_files if p.exists())
        retained_gb = retained_bytes / BYTES_PER_GB

    return MapBundlePaths(
        run_id=run_id,
        city_id=city_id,
        experiment_id=experiment_id,
        config_hash=config_hash,
        out_dir=out_path,
        velocity_geotiff=vel_tif,
        velocity_std_geotiff=std_tif,
        quality_mask_geotiff=mask_tif,
        manifest_json=manifest_path,
        crs_epsg=crs_epsg,
        geometry=geometry,
        units=units,
        validation_grade=grade,
        validation_disclaimer=disclaimer,
        valid_pixel_count=valid_count,
        total_pixel_count=total_pixels,
        coverage_pct=coverage_pct,
        retained_output_bytes=retained_bytes,
        retained_output_gb=retained_gb,
        temporal_coherence_geotiff=written_coh_tif,
        metadata=manifest_payload,
    )


def read_geotiff_with_tags(path: Path) -> tuple[np.ndarray, dict[str, str], dict[str, Any]]:
    """Read a single-band GeoTIFF array, metadata tags, and spatial profile."""
    _require_geo_deps()
    tif_path = Path(path)
    if not tif_path.exists():
        raise MappingError(f"GeoTIFF does not exist: {tif_path}")
    with rasterio.open(tif_path) as src:
        arr = src.read(1)
        tags = dict(src.tags())
        profile = dict(src.profile)
    return arr, tags, profile

