"""Build a PROD-05 `release.json` (and optional supplements) from a MOD-09 GeoTIFF bundle.

Zero hardcoded city bounds, tracks, or local paths: consumes `map_manifest.json`,
`configs/cities/<city>.yaml`, exact epoch dates, and measured `sigma_stable_mmyr`
(from `run_ph05_baseline_eval.py`) to emit artifacts matching `frontend/scripts/city-release.mjs`
and `frontend/scripts/prepare-native.mjs`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
from scipy import ndimage

from dhara_drishti.config.loader import load_city_config

BAND_FILENAMES = (
    "velocity_los_mmyr.tif",
    "velocity_std_mmyr.tif",
    "temporal_coherence.tif",
    "quality_mask.tif",
)
BAND_METADATA: dict[str, dict[str, str]] = {
    "velocity_los_mmyr.tif": {
        "id": "velocity_geotiff",
        "label": "LOS Displacement Velocity (mm/yr)",
        "nodata": "NaN",
        "units": "mm/yr (Line-of-Sight)",
    },
    "velocity_std_mmyr.tif": {
        "id": "uncertainty_geotiff",
        "label": "LOS Velocity Standard Error (mm/yr)",
        "nodata": "NaN",
        "units": "mm/yr (1-sigma formal velocity uncertainty)",
    },
    "temporal_coherence.tif": {
        "id": "temporal_coherence_geotiff",
        "label": "Temporal Coherence [0, 1]",
        "nodata": "NaN",
        "units": "dimensionless [0, 1]",
    },
    "quality_mask.tif": {
        "id": "quality_mask_geotiff",
        "label": "Valid Pixel Quality Mask",
        "nodata": "255",
        "units": "binary {0, 1}",
    },
}
RELEASE_URL_PREFIX = "https://github.com/YashMishra9/Dhara--Drishti/releases/download"
MAX_SIDE_PX = 4096
MAX_TOTAL_PX = 12_000_000
MAX_POSTING_M = 120.0
MAX_ASSET_BYTES = 128 * 1024 * 1024
PHASE_SIGN_CONVENTION = "positive_los_toward_satellite_negative_subsidence"
DATASET_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,79}$")
RUN_ID_RE = re.compile(r"^[a-zA-Z0-9_-]+$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")


def sha256_file(path: Path) -> str:
    """Compute lowercase hex SHA-256 of a file without loading it all into RAM."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_iso_dates(dates_path: Path) -> list[str]:
    """Load strictly increasing ISO acquisition dates from a manifest JSON or list."""
    raw = json.loads(dates_path.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        values = raw
    elif isinstance(raw, dict) and isinstance(raw.get("epoch_dates"), list):
        values = raw["epoch_dates"]
    elif isinstance(raw, dict) and isinstance(raw.get("epochs"), list):
        values = [e["acquisition_date"] if isinstance(e, dict) else e for e in raw["epochs"]]
    elif isinstance(raw, dict) and isinstance(raw.get("dates"), list):
        values = raw["dates"]
    else:
        raise ValueError(
            f"Expected JSON list or dict with epoch_dates/epochs/dates in {dates_path}"
        )

    dates = [str(item) for item in values]
    validate_iso_dates(dates)
    return dates


def validate_iso_dates(dates: list[str]) -> None:
    """Validate strictly increasing ISO YYYY-MM-DD dates."""
    if len(dates) < 2:
        raise ValueError(f"Need at least 2 acquisition dates; got {len(dates)}")
    for idx, value in enumerate(dates):
        if not ISO_DATE_RE.match(value):
            raise ValueError(f"Invalid ISO date format: {value!r}")
        date.fromisoformat(value)
        if idx > 0 and dates[idx - 1] >= value:
            raise ValueError(
                f"Acquisition dates must be strictly increasing at index {idx}: {value}"
            )


def load_sigma_stable_from_ph05(eval_json_path: Path) -> float:
    """Read measured stable-area velocity std (mm/yr) from `ph05_baseline_eval.json`."""
    payload = json.loads(eval_json_path.read_text(encoding="utf-8"))
    stats = payload.get("baseline_signal_stats") if isinstance(payload, dict) else None
    raw_val = None
    if isinstance(stats, dict) and stats.get("stable_area_std_mmyr") is not None:
        raw_val = stats["stable_area_std_mmyr"]
    elif isinstance(payload, dict) and payload.get("sigma_stable_mmyr") is not None:
        raw_val = payload["sigma_stable_mmyr"]
    if raw_val is None:
        raise ValueError(f"No measured stable_area_std_mmyr found in {eval_json_path}")
    sigma = float(raw_val)
    if not math.isfinite(sigma) or sigma <= 0.0:
        raise ValueError(f"Invalid sigma_stable_mmyr={raw_val!r} in {eval_json_path}")
    return sigma


def build_velocity_bins(sigma_stable_mmyr: float, threshold_mmyr: float) -> list[dict[str, Any]]:
    """Build 7 contiguous LOS velocity legend bins anchored on +/-sigma and +/-threshold."""
    if not (math.isfinite(sigma_stable_mmyr) and sigma_stable_mmyr > 0.0):
        raise ValueError("sigma_stable_mmyr must be positive and finite")
    if not (math.isfinite(threshold_mmyr) and threshold_mmyr > sigma_stable_mmyr):
        raise ValueError("threshold_mmyr must exceed sigma_stable_mmyr")

    sigma = round(float(sigma_stable_mmyr), 4)
    thresh = round(float(threshold_mmyr), 4)
    neg_outer = round(min(-30.0, -(thresh + 10.0)), 4)
    pos_outer = round(max(20.0, thresh + 10.0), 4)

    return [
        {
            "id": "neg_severe",
            "label": f"< {neg_outer:.2f} mm/yr",
            "plainLabel": f"Fast negative LOS (away > {abs(neg_outer):.1f} mm/yr)",
            "min": None,
            "max": neg_outer,
            "hex": "#b91c1c",
        },
        {
            "id": "neg_hotspot",
            "label": f"{neg_outer:.2f} to -{thresh:.2f} mm/yr",
            "plainLabel": "Strong negative LOS (> hotspot threshold)",
            "min": neg_outer,
            "max": -thresh,
            "hex": "#e25b4b",
        },
        {
            "id": "neg_moderate",
            "label": f"-{thresh:.2f} to -{sigma:.2f} mm/yr",
            "plainLabel": "Moderate negative LOS shift (1-3x noise)",
            "min": -thresh,
            "max": -sigma,
            "hex": "#f59e0b",
        },
        {
            "id": "noise_floor",
            "label": f"-{sigma:.2f} to +{sigma:.2f} mm/yr",
            "plainLabel": f"Within noise floor (+/-{sigma:.2f} mm/yr)",
            "min": -sigma,
            "max": sigma,
            "hex": "#94a3b8",
            "isNoiseFloor": True,
        },
        {
            "id": "pos_moderate",
            "label": f"+{sigma:.2f} to +{thresh:.2f} mm/yr",
            "plainLabel": "Moderate positive LOS shift (toward satellite)",
            "min": sigma,
            "max": thresh,
            "hex": "#2dd4bf",
        },
        {
            "id": "pos_hotspot",
            "label": f"+{thresh:.2f} to +{pos_outer:.2f} mm/yr",
            "plainLabel": "Strong positive LOS (> hotspot threshold)",
            "min": thresh,
            "max": pos_outer,
            "hex": "#0ea5e9",
        },
        {
            "id": "pos_high",
            "label": f"> +{pos_outer:.2f} mm/yr",
            "plainLabel": f"Fast positive LOS (toward > {pos_outer:.1f} mm/yr)",
            "min": pos_outer,
            "max": None,
            "hex": "#0369a1",
        },
    ]


def build_uncertainty_bins(sigma_stable_mmyr: float) -> list[dict[str, Any]]:
    """Build 5 contiguous formal 1-sigma uncertainty bins scaled cleanly to sigma_stable."""
    if not (math.isfinite(sigma_stable_mmyr) and sigma_stable_mmyr > 0.0):
        raise ValueError("sigma_stable_mmyr must be positive and finite")
    sigma = round(float(sigma_stable_mmyr), 4)
    if sigma > 2.2:
        b1, b2, b3, b4 = 1.2, 1.6, 2.2, sigma
    else:
        b1 = round(sigma * 0.30, 4)
        b2 = round(sigma * 0.50, 4)
        b3 = round(sigma * 0.75, 4)
        b4 = sigma

    return [
        {
            "id": "std_low",
            "label": f"< {b1:.2f} mm/yr",
            "plainLabel": f"Lower uncertainty (< {b1:.2f} mm/yr)",
            "min": 0.0,
            "max": b1,
            "hex": "#14b8a6",
        },
        {
            "id": "std_good",
            "label": f"{b1:.2f} - {b2:.2f} mm/yr",
            "plainLabel": "Moderate-low uncertainty",
            "min": b1,
            "max": b2,
            "hex": "#a3e635",
        },
        {
            "id": "std_mid",
            "label": f"{b2:.2f} - {b3:.2f} mm/yr",
            "plainLabel": "Typical uncertainty",
            "min": b2,
            "max": b3,
            "hex": "#facc15",
        },
        {
            "id": "std_elevated",
            "label": f"{b3:.2f} - {b4:.2f} mm/yr",
            "plainLabel": "Higher uncertainty",
            "min": b3,
            "max": b4,
            "hex": "#f97316",
        },
        {
            "id": "std_high",
            "label": f">= {b4:.2f} mm/yr",
            "plainLabel": "High uncertainty (>= 1x noise floor)",
            "min": b4,
            "max": None,
            "hex": "#dc2626",
        },
    ]


def validate_release_payload(
    entry: dict[str, Any], *, aoi_bounds: tuple[float, float, float, float]
) -> None:
    """Validate release.json invariants matching frontend/scripts/city-release.mjs."""
    if entry.get("version") != 1:
        raise ValueError("release version must equal 1")
    meta = entry["meta"]
    city_id = meta["city_id"]
    dataset = entry["dataset"]
    if not DATASET_RE.match(dataset) or city_id not in dataset:
        raise ValueError(
            f"dataset tag {dataset!r} must be lowercase and contain city_id {city_id!r}"
        )
    if not RUN_ID_RE.match(meta["run_id"]):
        raise ValueError(f"Invalid run_id: {meta['run_id']!r}")
    if meta["experiment_id"] != "B0":
        raise ValueError(f"experiment_id must be 'B0'; got {meta['experiment_id']!r}")
    if meta["units"] != "mm/yr":
        raise ValueError(f"units must be 'mm/yr'; got {meta['units']!r}")
    if meta["phase_sign_convention"] != PHASE_SIGN_CONVENTION:
        raise ValueError(f"Unexpected phase_sign_convention: {meta['phase_sign_convention']!r}")

    direction = entry["direction"]
    if direction not in ("ascending", "descending"):
        raise ValueError(f"Invalid direction: {direction!r}")
    if "LOS" not in meta["geometry"] or direction not in meta["geometry"].lower():
        raise ValueError("meta.geometry must include 'LOS' and pass direction")
    if int(entry["track"]) <= 0 or int(entry["pair_count"]) <= 0 or int(entry["valid_pixels"]) <= 0:
        raise ValueError("track, pair_count, and valid_pixels must be positive integers")

    dates = entry["dates"]
    validate_iso_dates(dates)
    if len(dates) != meta["epoch_count"]:
        raise ValueError(f"dates length {len(dates)} != epoch_count {meta['epoch_count']}")
    if meta["epoch_start"] != dates[0] or meta["epoch_end"] != dates[-1]:
        raise ValueError("epoch_start/epoch_end must match first/last acquisition date")

    rows, cols = meta["source_shape"]
    if not (0 < rows <= MAX_SIDE_PX and 0 < cols <= MAX_SIDE_PX and rows * cols <= MAX_TOTAL_PX):
        raise ValueError(f"source_shape {meta['source_shape']} exceeds viewer limits")
    posting = float(meta["posting_m"])
    if not (0.0 < posting <= MAX_POSTING_M):
        raise ValueError(f"posting_m {posting} exceeds {MAX_POSTING_M} m limit")

    west, south, east, north = aoi_bounds
    ref_lat, ref_lon = meta["reference_latlon"]
    if not (west <= ref_lon <= east and south <= ref_lat <= north):
        raise ValueError(
            f"reference_latlon {meta['reference_latlon']} outside city AOI {aoi_bounds}"
        )

    hr = meta["hotspot_rule"]
    if not (1.0 <= float(hr["threshold_mmyr"]) <= 100.0):
        raise ValueError(f"hotspot threshold_mmyr {hr['threshold_mmyr']} outside [1, 100]")
    if int(hr["min_cluster_pixels"]) < 25:
        raise ValueError(f"min_cluster_pixels must be >= 25; got {hr['min_cluster_pixels']}")
    if not str(hr["connectivity"]).startswith("8-connected"):
        raise ValueError("hotspot_rule.connectivity must start with '8-connected'")

    for key, count in (("velocity_bins", 7), ("uncertainty_bins", 5)):
        bins = meta[key]
        if len(bins) != count:
            raise ValueError(f"{key} must have exactly {count} bins")
        if bins[0]["min"] != (None if count == 7 else 0):
            raise ValueError(f"{key}[0].min invalid")
        if bins[-1]["max"] is not None:
            raise ValueError(f"{key}[-1].max must be None")
        seen_hex: set[str] = set()
        for idx, item in enumerate(bins):
            hx = item["hex"].lower()
            if not HEX_COLOR_RE.match(hx) or hx in seen_hex:
                raise ValueError(f"Invalid or duplicate hex color in {key}: {hx!r}")
            seen_hex.add(hx)
            if idx < count - 1:
                nxt = bins[idx + 1]
                if item["max"] is None or item["max"] != nxt["min"]:
                    raise ValueError(f"Non-contiguous bins in {key} at index {idx}")
                if item["min"] is not None and item["max"] <= item["min"]:
                    raise ValueError(f"Non-increasing bin range in {key} at index {idx}")

    assets = meta["release_assets"]
    if tuple(a["filename"] for a in assets) != BAND_FILENAMES:
        raise ValueError(f"release_assets must be ordered {BAND_FILENAMES}")
    supplements = entry.get("supplements") or []
    supp_names = [s["filename"] for s in supplements]
    if len(set(supp_names)) != len(supp_names):
        raise ValueError("Duplicate supplement filenames")

    expected_crs = f"EPSG:{meta['source_crs_epsg']}"
    for asset in (*assets, *supplements):
        fname = asset["filename"]
        expected_url = f"{RELEASE_URL_PREFIX}/{dataset}/{fname}"
        if asset["url"] != expected_url:
            raise ValueError(f"Unexpected URL for {fname}: {asset['url']!r} != {expected_url!r}")
        if not SHA256_RE.match(asset["sha256"]):
            raise ValueError(f"Invalid sha256 for {fname}")
        if not (0 < int(asset["size_bytes"]) <= MAX_ASSET_BYTES):
            raise ValueError(f"size_bytes out of bounds for {fname}")
        if fname in BAND_FILENAMES and asset["crs"] != expected_crs:
            raise ValueError(f"Asset {fname} CRS {asset['crs']} != {expected_crs}")


def build_release_payload(
    *,
    manifest: dict[str, Any],
    city_id: str,
    aoi_bounds: tuple[float, float, float, float],
    utm_epsg: int,
    relative_orbit: int,
    direction: str,
    dataset: str,
    pair_count: int,
    dates: list[str],
    sigma_stable_mmyr: float,
    asset_entries: list[dict[str, Any]],
    supplements: list[dict[str, Any]] | None = None,
    hotspot_threshold_mmyr: float | None = None,
    min_cluster_pixels: int = 25,
) -> dict[str, Any]:
    """Assemble and validate a PROD-05 version-1 `release.json` payload."""
    if manifest.get("city_id") != city_id:
        raise ValueError(f"manifest city_id {manifest.get('city_id')!r} != config {city_id!r}")
    if manifest.get("geometry") != "LOS":
        raise ValueError(f"manifest geometry must be 'LOS'; got {manifest.get('geometry')!r}")
    if int(manifest["crs_epsg"]) != int(utm_epsg):
        raise ValueError(f"manifest crs_epsg {manifest['crs_epsg']} != config {utm_epsg}")

    threshold = (
        round(float(hotspot_threshold_mmyr), 4)
        if hotspot_threshold_mmyr is not None
        else round(3.0 * float(sigma_stable_mmyr), 4)
    )
    sigma_rounded = round(float(sigma_stable_mmyr), 6)
    transform = manifest["transform"]
    dx, b_term, _, d_term, dy, _ = (float(v) for v in transform[:6])
    if dx <= 0.0 or b_term != 0.0 or d_term != 0.0 or dy != -dx:
        raise ValueError(f"Expected north-up square pixel-is-area transform; got {transform}")

    entry: dict[str, Any] = {
        "version": 1,
        "dataset": dataset,
        "track": int(relative_orbit),
        "direction": direction,
        "pair_count": int(pair_count),
        "valid_pixels": int(manifest["valid_pixel_count"]),
        "dates": dates,
        "meta": {
            "city_id": city_id,
            "run_id": str(manifest["run_id"]),
            "experiment_id": str(manifest["experiment_id"]),
            "units": str(manifest["units"]),
            "phase_sign_convention": str(manifest["phase_sign_convention"]),
            "source_crs_epsg": int(manifest["crs_epsg"]),
            "source_shape": [int(manifest["shape"][0]), int(manifest["shape"][1])],
            "posting_m": round(dx, 6),
            "geometry": f"LOS (Path {int(relative_orbit)} {direction.title()} / Track {int(relative_orbit)})",
            "epoch_start": str(manifest["epoch_start"]),
            "epoch_end": str(manifest["epoch_end"]),
            "epoch_count": int(manifest["epoch_count"]),
            "reference_latlon": [float(v) for v in manifest["reference_latlon"]],
            "validation_grade": str(manifest["validation_grade"]),
            "validation_disclaimer": str(manifest["validation_disclaimer"]),
            "sigma_stable_mmyr": sigma_rounded,
            "hotspot_rule": {
                "threshold_mmyr": threshold,
                "threshold_basis": (
                    f"3 * sigma_stable ({sigma_stable_mmyr:.4f} mm/yr measured on {city_id} B0)"
                    if hotspot_threshold_mmyr is None
                    else f"Explicitly configured threshold ({threshold:.4f} mm/yr)"
                ),
                "connectivity": "8-connected (3x3 pixel neighborhood on native UTM grid)",
                "min_cluster_pixels": int(min_cluster_pixels),
            },
            "velocity_bins": build_velocity_bins(sigma_stable_mmyr, threshold),
            "uncertainty_bins": build_uncertainty_bins(sigma_stable_mmyr),
            "release_assets": asset_entries,
        },
        "supplements": list(supplements or []),
    }
    validate_release_payload(entry, aoi_bounds=aoi_bounds)
    return entry


def classify_series_trend(dates: list[str], series_mm: np.ndarray) -> str:
    """Classify cumulative displacement time-series shape without inventing forecasts."""
    finite = np.isfinite(series_mm)
    if int(np.count_nonzero(finite)) < 4:
        return "insufficient"
    days = np.array(
        [(date.fromisoformat(d) - date.fromisoformat(dates[0])).days for d in dates], dtype=float
    )
    yrs = days[finite] / 365.25
    vals = series_mm[finite].astype(float)
    span = float(yrs[-1] - yrs[0])
    if span <= 0.25:
        return "short_span"
    mid = float(yrs[0] + span * 0.5)
    early = yrs <= mid
    late = yrs >= mid
    if int(np.count_nonzero(early)) < 2 or int(np.count_nonzero(late)) < 2:
        return "persistent"
    s_all = float(np.polyfit(yrs, vals, 1)[0])
    s_early = float(np.polyfit(yrs[early], vals[early], 1)[0])
    s_late = float(np.polyfit(yrs[late], vals[late], 1)[0])
    if abs(s_all) < 3.8:
        return "stable"
    if (s_early < -3.0 and s_late > 3.0) or (s_early > 3.0 and s_late < -3.0):
        return "reversal"
    if abs(s_late) > 1.5 * abs(s_early) and s_late * s_all > 0:
        return "accelerating"
    return "persistent"


def extract_grid_history_cells(
    *,
    vel: np.ndarray,
    std: np.ndarray,
    tcoh: np.ndarray,
    valid: np.ndarray,
    ts_m: np.ndarray,
    dates: list[str],
    lon_centers: np.ndarray,
    lat_centers: np.ndarray,
    block_size_px: int,
    min_valid_px: int = 10,
) -> list[list[Any]]:
    """Aggregate valid native pixels and cumulative LOS displacement (m -> 0.1 mm ints) into grid cells."""
    if ts_m.shape[0] != len(dates):
        raise ValueError(f"ts_m epoch axis {ts_m.shape[0]} != len(dates) {len(dates)}")
    height, width = vel.shape
    cells: list[list[Any]] = []
    for r0 in range(0, height, block_size_px):
        r1 = min(height, r0 + block_size_px)
        for c0 in range(0, width, block_size_px):
            c1 = min(width, c0 + block_size_px)
            m_sub = valid[r0:r1, c0:c1]
            n_px = int(np.count_nonzero(m_sub))
            if n_px < min_valid_px:
                continue
            v_sub = vel[r0:r1, c0:c1][m_sub].astype(float)
            s_sub = std[r0:r1, c0:c1][m_sub].astype(float)
            t_sub = tcoh[r0:r1, c0:c1][m_sub].astype(float)
            s_fin = s_sub[np.isfinite(s_sub)]
            t_fin = t_sub[np.isfinite(t_sub)]
            if s_fin.size == 0 or t_fin.size == 0:
                continue

            ts_block = ts_m[:, r0:r1, c0:c1][:, m_sub] * 1000.0  # m -> mm
            series_mm = np.full(len(dates), np.nan, dtype=np.float64)
            for idx in range(len(dates)):
                vals_t = ts_block[idx]
                fin_t = vals_t[np.isfinite(vals_t)]
                if fin_t.size > 0:
                    series_mm[idx] = float(np.median(fin_t))
            series_tenths = [
                int(round(val * 10.0)) if np.isfinite(val) else None for val in series_mm
            ]
            if all(v is None for v in series_tenths):
                continue

            ys, xs = np.nonzero(m_sub)
            mean_r = int(min(height - 1, max(0, round(r0 + float(np.mean(ys))))))
            mean_c = int(min(width - 1, max(0, round(c0 + float(np.mean(xs))))))
            cells.append(
                [
                    round(float(lon_centers[mean_r, mean_c]), 6),
                    round(float(lat_centers[mean_r, mean_c]), 6),
                    n_px,
                    round(float(np.median(v_sub)), 2),
                    round(float(np.mean(v_sub)), 2),
                    round(float(np.percentile(v_sub, 10)), 2),
                    round(float(np.percentile(v_sub, 90)), 2),
                    round(float(np.min(v_sub)), 2),
                    round(float(np.max(v_sub)), 2),
                    round(float(np.median(s_fin)), 3),
                    round(float(np.median(t_fin)), 3),
                    classify_series_trend(dates, series_mm),
                    series_tenths,
                ]
            )
    return cells


def _extract_polygon_hotspots(
    *,
    vel: np.ndarray,
    std: np.ndarray,
    tcoh: np.ndarray,
    valid: np.ndarray,
    src_transform: Any,
    src_crs: Any,
    threshold_mmyr: float,
    min_cluster_pixels: int,
    wgs84_bounds: tuple[float, float, float, float],
) -> dict[str, Any]:
    """Extract strictly Polygon (no MultiPolygon, zero diagonal pinch kinks) hotspot features."""
    from rasterio.features import geometry_mask, shapes
    from rasterio.warp import transform_geom

    px_area_km2 = abs(float(src_transform.a * src_transform.e)) / 1e6
    west, south, east, north = wgs84_bounds
    struct_8 = np.ones((3, 3), dtype=int)
    features: list[dict[str, Any]] = []

    classes = (
        ("subsidence_los", "NEG", valid & (vel < -threshold_mmyr), -1.0),
        ("uplift_los", "POS", valid & (vel > threshold_mmyr), 1.0),
    )
    for cls_id, prefix, cls_mask, sign in classes:
        lbl_8, n_8 = ndimage.label(cls_mask, structure=struct_8)
        counts_8 = np.bincount(lbl_8.ravel())
        kept_8 = {int(i) for i in range(1, n_8 + 1) if counts_8[i] >= min_cluster_pixels}
        if not kept_8:
            continue
        # Label 4-connected rings inside kept 8-connected components so polygons stay simple (no bowtie kinks)
        kept_mask = np.isin(lbl_8, list(kept_8))
        raw_polys: list[tuple[int, dict[str, Any], np.ndarray]] = []
        for geom, _ in shapes(
            kept_mask.astype(np.uint8), mask=kept_mask, transform=src_transform, connectivity=4
        ):
            if geom.get("type") != "Polygon":
                continue
            pmask = (
                geometry_mask([geom], out_shape=vel.shape, transform=src_transform, invert=True)
                & kept_mask
            )
            n_px = int(np.count_nonzero(pmask))
            if n_px < min_cluster_pixels:
                continue
            peak = float(vel[pmask][int(np.argmax(np.abs(vel[pmask])))])
            if sign * peak <= threshold_mmyr:
                continue
            wgs_geom = transform_geom(src_crs, "EPSG:4326", geom, precision=8)
            if wgs_geom.get("type") != "Polygon":
                continue
            coords = [pt for ring in wgs_geom["coordinates"] for pt in ring]
            if not all(west <= pt[0] <= east and south <= pt[1] <= north for pt in coords):
                continue
            raw_polys.append((n_px, wgs_geom, pmask))

        raw_polys.sort(key=lambda item: item[0], reverse=True)
        for rank, (n_px, wgs_geom, pmask) in enumerate(raw_polys, start=1):
            v_vals = vel[pmask]
            s_vals = std[pmask]
            t_vals = tcoh[pmask]
            s_fin = s_vals[np.isfinite(s_vals)]
            t_fin = t_vals[np.isfinite(t_vals)]
            peak_val = float(v_vals[int(np.argmax(np.abs(v_vals)))])
            features.append(
                {
                    "type": "Feature",
                    "geometry": wgs_geom,
                    "properties": {
                        "hotspot_id": f"{prefix}-{rank:02d}",
                        "class": cls_id,
                        "pixel_count": n_px,
                        "area_km2": round(n_px * px_area_km2, 4),
                        "mean_vel_mmyr": round(float(np.mean(v_vals)), 4),
                        "median_vel_mmyr": round(float(np.median(v_vals)), 4),
                        "peak_vel_mmyr": round(peak_val, 4),
                        "median_std_mmyr": round(float(np.median(s_fin)), 3) if s_fin.size else 0.0,
                        "median_tcoh": round(float(np.median(t_fin)), 3) if t_fin.size else 0.0,
                    },
                }
            )
    return {"type": "FeatureCollection", "features": features}


def build_bundle_from_disk(
    *,
    map_manifest_path: Path,
    city_config_path: Path,
    out_dir: Path,
    dataset: str,
    pair_count: int,
    dates_path: Path,
    sigma_stable_mmyr: float,
    license_text: str | None = None,
    with_hotspots: bool = False,
    timeseries_h5_path: Path | None = None,
    grid_block_m: float = 700.0,
    hotspot_threshold_mmyr: float | None = None,
    min_cluster_pixels: int = 25,
) -> Path:
    """Validate MOD-09 GeoTIFFs on disk and emit `release.json` (+ optional supplements)."""
    import rasterio
    from pyproj import Transformer

    city = load_city_config(city_config_path)
    manifest = json.loads(map_manifest_path.read_text(encoding="utf-8"))
    dates = load_iso_dates(dates_path)
    tif_dir = map_manifest_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    arrays: dict[str, np.ndarray] = {}
    asset_entries: list[dict[str, Any]] = []
    ref_grid: tuple[Any, Any, int, int] | None = None
    year_span = f"{dates[0][:4]}-{dates[-1][:4]}"
    lic = license_text or (
        f"Derived from ESA Copernicus Sentinel-1 ({year_span}) via ASF DAAC; open CC-BY-4.0 / MIT code"
    )

    for fname in BAND_FILENAMES:
        tif_path = tif_dir / fname
        if not tif_path.is_file():
            raise FileNotFoundError(f"Missing MOD-09 raster: {tif_path}")
        with rasterio.open(tif_path) as src:
            if src.count != 1:
                raise ValueError(f"{fname} must be single-band; got {src.count}")
            expected_dtype = "uint8" if fname == "quality_mask.tif" else "float32"
            if src.dtypes[0] != expected_dtype:
                raise ValueError(f"{fname} must be {expected_dtype}; got {src.dtypes[0]}")
            if src.nodata is not None:
                if expected_dtype == "uint8" and int(src.nodata) != 255:
                    raise ValueError(f"{fname} nodata must be 255; got {src.nodata}")
                if expected_dtype == "float32" and not math.isnan(float(src.nodata)):
                    raise ValueError(f"{fname} nodata must be NaN; got {src.nodata}")
            area_or_point = src.tags().get("AREA_OR_POINT")
            if area_or_point is not None and area_or_point != "Area":
                raise ValueError(f"{fname} must be pixel-is-area (Area); got {area_or_point!r}")
            arr = src.read(1)
            if ref_grid is None:
                ref_grid = (src.transform, src.crs, src.height, src.width)
            else:
                if (src.transform, src.crs, src.height, src.width) != ref_grid:
                    raise ValueError(f"{fname} grid does not align with {BAND_FILENAMES[0]}")
            arrays[fname] = arr
        meta_info = BAND_METADATA[fname]
        asset_entries.append(
            {
                "id": meta_info["id"],
                "filename": fname,
                "label": meta_info["label"],
                "crs": f"EPSG:{city.utm_epsg}",
                "nodata": meta_info["nodata"],
                "units": meta_info["units"],
                "size_bytes": tif_path.stat().st_size,
                "sha256": sha256_file(tif_path),
                "url": f"{RELEASE_URL_PREFIX}/{dataset}/{fname}",
                "license": lic,
            }
        )

    assert ref_grid is not None
    transform, src_crs, height, width = ref_grid
    vel = arrays["velocity_los_mmyr.tif"]
    std = arrays["velocity_std_mmyr.tif"]
    tcoh = arrays["temporal_coherence.tif"]
    qmask = arrays["quality_mask.tif"]
    valid = (qmask == 1) & np.isfinite(vel)
    if int(np.count_nonzero(valid)) != int(manifest["valid_pixel_count"]):
        raise ValueError(
            f"quality_mask==1 finite count {int(np.count_nonzero(valid))} != "
            f"manifest valid_pixel_count {manifest['valid_pixel_count']}"
        )

    ref_lat, ref_lon = (float(v) for v in manifest["reference_latlon"])
    to_utm = Transformer.from_crs("EPSG:4326", f"EPSG:{city.utm_epsg}", always_xy=True)
    rx, ry = to_utm.transform(ref_lon, ref_lat)
    ref_col = int(math.floor((rx - transform.c) / transform.a))
    ref_row = int(math.floor((transform.f - ry) / abs(transform.e)))
    if not (0 <= ref_row < height and 0 <= ref_col < width and qmask[ref_row, ref_col] == 1):
        raise ValueError(
            f"reference_latlon [{ref_lat}, {ref_lon}] maps to ({ref_row}, {ref_col}) "
            "outside valid mask==1"
        )

    to_wgs = Transformer.from_crs(f"EPSG:{city.utm_epsg}", "EPSG:4326", always_xy=True)
    xs_c, ys_c = to_wgs.transform(
        [
            transform.c,
            transform.c + width * transform.a,
            transform.c + width * transform.a,
            transform.c,
        ],
        [
            transform.f,
            transform.f,
            transform.f + height * transform.e,
            transform.f + height * transform.e,
        ],
    )
    wgs84_bounds = (float(min(xs_c)), float(min(ys_c)), float(max(xs_c)), float(max(ys_c)))
    threshold = (
        round(float(hotspot_threshold_mmyr), 4)
        if hotspot_threshold_mmyr is not None
        else round(3.0 * float(sigma_stable_mmyr), 4)
    )

    supplements: list[dict[str, Any]] = []
    if with_hotspots:
        hotspots = _extract_polygon_hotspots(
            vel=vel,
            std=std,
            tcoh=tcoh,
            valid=valid,
            src_transform=transform,
            src_crs=src_crs,
            threshold_mmyr=threshold,
            min_cluster_pixels=min_cluster_pixels,
            wgs84_bounds=wgs84_bounds,
        )
        hotspots["city_id"] = city.city_id
        hotspots["run_id"] = str(manifest["run_id"])
        hotspots_path = out_dir / "hotspots.geojson"
        hotspots_path.write_text(
            json.dumps(hotspots, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n"
        )
        supplements.append(
            {
                "filename": "hotspots.geojson",
                "size_bytes": hotspots_path.stat().st_size,
                "sha256": sha256_file(hotspots_path),
                "url": f"{RELEASE_URL_PREFIX}/{dataset}/hotspots.geojson",
                "license": lic,
            }
        )

    if timeseries_h5_path is not None:
        import h5py
        from rasterio.warp import Resampling, reproject

        with h5py.File(timeseries_h5_path, "r") as h5:
            h5_dates = [
                f"{d[:4]}-{d[4:6]}-{d[6:8]}"
                for d in (
                    x.decode("utf-8") if isinstance(x, bytes) else str(x) for x in h5["date"][:]
                )
            ]
            if h5_dates != dates:
                raise ValueError("timeseries HDF5 dates do not match release acquisition dates")
            ts_geo = np.asarray(h5["timeseries"][:], dtype=np.float32)
            attrs = h5.attrs
            x_first = float(attrs["X_FIRST"])
            y_first = float(attrs["Y_FIRST"])
            x_step = float(attrs["X_STEP"])
            y_step = float(attrs["Y_STEP"])
            from rasterio.transform import Affine

            src_geo_tf = Affine(x_step, 0.0, x_first, 0.0, y_step, y_first)
            ts_utm = np.full((len(dates), height, width), np.nan, dtype=np.float32)
            for idx in range(len(dates)):
                reproject(
                    source=ts_geo[idx],
                    destination=ts_utm[idx],
                    src_transform=src_geo_tf,
                    src_crs="EPSG:4326",
                    dst_transform=transform,
                    dst_crs=src_crs,
                    dst_nodata=np.nan,
                    resampling=Resampling.nearest,
                )

        cols_idx = np.arange(width) + 0.5
        rows_idx = np.arange(height) + 0.5
        x_grid = transform.c + cols_idx[None, :] * transform.a
        y_grid = transform.f + rows_idx[:, None] * transform.e
        lon_centers, lat_centers = to_wgs.transform(
            np.broadcast_to(x_grid, (height, width)),
            np.broadcast_to(y_grid, (height, width)),
        )
        block_px = max(1, int(round(float(grid_block_m) / abs(float(transform.a)))))
        cells = extract_grid_history_cells(
            vel=vel,
            std=std,
            tcoh=tcoh,
            valid=valid,
            ts_m=ts_utm,
            dates=dates,
            lon_centers=lon_centers,
            lat_centers=lat_centers,
            block_size_px=block_px,
        )
        approx_m = round(block_px * abs(float(transform.a)), 2)
        grid_payload = {
            "city_id": city.city_id,
            "run_id": str(manifest["run_id"]),
            "dates": dates,
            "cell_size_approx_m": approx_m,
            "radius_hint_m": round(approx_m * 0.5, 2),
            "series_scale": 0.1,
            "cells": cells,
        }
        grid_path = out_dir / "grid.json"
        grid_path.write_text(
            json.dumps(grid_payload, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n"
        )
        supplements.append(
            {
                "filename": "grid.json",
                "size_bytes": grid_path.stat().st_size,
                "sha256": sha256_file(grid_path),
                "url": f"{RELEASE_URL_PREFIX}/{dataset}/grid.json",
                "license": lic,
            }
        )

    release = build_release_payload(
        manifest=manifest,
        city_id=city.city_id,
        aoi_bounds=tuple(float(v) for v in city.aoi_bounds),
        utm_epsg=city.utm_epsg,
        relative_orbit=city.relative_orbit,
        direction=city.direction,
        dataset=dataset,
        pair_count=pair_count,
        dates=dates,
        sigma_stable_mmyr=sigma_stable_mmyr,
        asset_entries=asset_entries,
        supplements=supplements,
        hotspot_threshold_mmyr=hotspot_threshold_mmyr,
        min_cluster_pixels=min_cluster_pixels,
    )
    release_path = out_dir / "release.json"
    release_path.write_text(json.dumps(release, indent=2) + "\n", encoding="utf-8", newline="\n")
    return release_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map-manifest", type=Path, required=True, help="MOD-09 map_manifest.json")
    parser.add_argument("--city-config", type=Path, required=True, help="City YAML configuration")
    parser.add_argument("--out-dir", type=Path, required=True, help="Output bundle directory")
    parser.add_argument("--dataset", required=True, help="Immutable lowercase GitHub release tag")
    parser.add_argument("--pair-count", type=int, required=True, help="SBAS pair count used in B0")
    parser.add_argument(
        "--dates-json", type=Path, required=True, help="Manifest JSON containing acquisition dates"
    )
    sigma_grp = parser.add_mutually_exclusive_group(required=True)
    sigma_grp.add_argument("--sigma-stable", type=float, help="Measured stable-area std (mm/yr)")
    sigma_grp.add_argument(
        "--ph05-eval-json",
        type=Path,
        help="Read measured sigma_stable from ph05_baseline_eval.json",
    )
    parser.add_argument("--license", default=None, help="Override asset license notice")
    parser.add_argument(
        "--with-hotspots", action="store_true", help="Export Polygon-only hotspots.geojson"
    )
    parser.add_argument(
        "--timeseries-h5",
        type=Path,
        default=None,
        help="Optional MintPy geocoded timeseries HDF5 for grid.json",
    )
    parser.add_argument("--grid-block-m", type=float, default=700.0)
    parser.add_argument("--hotspot-threshold", type=float, default=None)
    parser.add_argument("--min-cluster-pixels", type=int, default=25)
    args = parser.parse_args(argv)

    sigma = (
        load_sigma_stable_from_ph05(args.ph05_eval_json)
        if args.ph05_eval_json is not None
        else float(args.sigma_stable)
    )
    release_path = build_bundle_from_disk(
        map_manifest_path=args.map_manifest,
        city_config_path=args.city_config,
        out_dir=args.out_dir,
        dataset=args.dataset,
        pair_count=args.pair_count,
        dates_path=args.dates_json,
        sigma_stable_mmyr=sigma,
        license_text=args.license,
        with_hotspots=args.with_hotspots,
        timeseries_h5_path=args.timeseries_h5,
        grid_block_m=args.grid_block_m,
        hotspot_threshold_mmyr=args.hotspot_threshold,
        min_cluster_pixels=args.min_cluster_pixels,
    )
    print(f"Wrote PROD-05 release bundle metadata: {release_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
