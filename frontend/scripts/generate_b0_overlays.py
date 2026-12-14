"""Generate verified WGS84 MapLibre PNG overlays, 8-connected LOS hotspot polygons,
and sampled area statistics directly from MOD-09 B0 GeoTIFFs (EPSG:32643) without
modifying any pipeline outputs or quality_gate.yaml.

Reprojection & Quantisation Policy:
- Source CRS: EPSG:32643 (UTM Zone 43N, 38.7115 m posting, NoData = NaN / 0).
- Reprojection: rasterio.warp.reproject -> EPSG:4326 using Resampling.nearest to preserve
  exact pixel measurements and avoid bilinear smoothing across NoData boundaries.
- Hotspot Polygons: Exact quality_gate.yaml threshold (|v| > 11.4707 mm/yr = 3 * sigma_stable),
  masked by quality_mask > 0, separated into negative LOS (moving away) and positive LOS
  (moving toward), grouped via 8-connectivity (3x3 neighborhood), filtered to >= 25 valid pixels.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from PIL import Image
from rasterio.features import shapes
from rasterio.warp import Resampling, calculate_default_transform, reproject, transform_geom
from scipy import ndimage

GEOTIFF_DIR = Path("/home/yashmish/dhara_ph07_sweeps/mod09_ph07_bundle/geotiffs")
TS_H5 = Path("/home/yashmish/dhara_ph04_b0/deformation/geo/geo_timeseries_ramp_demErr.h5")
FRONTEND_ROOT = Path("/mnt/d/Dhara--Drishti/frontend")
RASTERS_OUT = FRONTEND_ROOT / "public" / "rasters"
PUBLIC_DATA_OUT = FRONTEND_ROOT / "public" / "data"
VERIFIED_DATA_OUT = FRONTEND_ROOT / "src" / "data" / "verified"

RELEASE_BASE_URL = (
    "https://github.com/YashMishra9/Dhara--Drishti/releases/download/ph04-b0-delhi-v1"
)
SIGMA_STABLE_MMYR = 3.823559901393629
HOTSPOT_THRESHOLD_MMYR = 11.4707
MIN_CLUSTER_PIXELS = 25

VELOCITY_BINS: list[dict[str, Any]] = [
    {
        "id": "neg_severe",
        "label": "< -30.0 mm/yr",
        "plainLabel": "Fast negative LOS (away >= 30 mm/yr)",
        "min": None,
        "max": -30.0,
        "rgba": [185, 28, 28, 232],
        "hex": "#b91c1c",
    },
    {
        "id": "neg_hotspot",
        "label": "-30.0 to -11.47 mm/yr",
        "plainLabel": "Strong negative LOS (> 3x noise floor)",
        "min": -30.0,
        "max": -HOTSPOT_THRESHOLD_MMYR,
        "rgba": [226, 91, 75, 224],
        "hex": "#e25b4b",
    },
    {
        "id": "neg_moderate",
        "label": "-11.47 to -3.82 mm/yr",
        "plainLabel": "Moderate negative LOS shift (1-3x noise)",
        "min": -HOTSPOT_THRESHOLD_MMYR,
        "max": -SIGMA_STABLE_MMYR,
        "rgba": [245, 158, 11, 206],
        "hex": "#f59e0b",
    },
    {
        "id": "noise_floor",
        "label": "-3.82 to +3.82 mm/yr",
        "plainLabel": "Within noise floor (+/-3.82 mm/yr)",
        "min": -SIGMA_STABLE_MMYR,
        "max": SIGMA_STABLE_MMYR,
        "rgba": [148, 163, 184, 145],
        "hex": "#94a3b8",
        "isNoiseFloor": True,
    },
    {
        "id": "pos_moderate",
        "label": "+3.82 to +11.47 mm/yr",
        "plainLabel": "Moderate positive LOS shift (toward satellite)",
        "min": SIGMA_STABLE_MMYR,
        "max": HOTSPOT_THRESHOLD_MMYR,
        "rgba": [45, 212, 191, 190],
        "hex": "#2dd4bf",
    },
    {
        "id": "pos_hotspot",
        "label": "+11.47 to +20.0 mm/yr",
        "plainLabel": "Strong positive LOS (> 3x noise floor)",
        "min": HOTSPOT_THRESHOLD_MMYR,
        "max": 20.0,
        "rgba": [14, 165, 233, 218],
        "hex": "#0ea5e9",
    },
    {
        "id": "pos_high",
        "label": "> +20.0 mm/yr",
        "plainLabel": "Fast positive LOS (toward >= 20 mm/yr)",
        "min": 20.0,
        "max": None,
        "rgba": [3, 105, 161, 228],
        "hex": "#0369a1",
    },
]

STD_BINS: list[dict[str, Any]] = [
    {
        "id": "std_low",
        "label": "< 1.20 mm/yr",
        "plainLabel": "Lower uncertainty (< 1.2 mm/yr)",
        "min": 0.0,
        "max": 1.2,
        "rgba": [20, 184, 166, 200],
        "hex": "#14b8a6",
    },
    {
        "id": "std_good",
        "label": "1.20 – 1.60 mm/yr",
        "plainLabel": "Moderate-low uncertainty",
        "min": 1.2,
        "max": 1.6,
        "rgba": [163, 230, 53, 205],
        "hex": "#a3e635",
    },
    {
        "id": "std_mid",
        "label": "1.60 – 2.20 mm/yr",
        "plainLabel": "Typical uncertainty (~median 1.63)",
        "min": 1.6,
        "max": 2.2,
        "rgba": [250, 204, 21, 215],
        "hex": "#facc15",
    },
    {
        "id": "std_elevated",
        "label": "2.20 – 3.82 mm/yr",
        "plainLabel": "Higher uncertainty",
        "min": 2.2,
        "max": SIGMA_STABLE_MMYR,
        "rgba": [249, 115, 22, 225],
        "hex": "#f97316",
    },
    {
        "id": "std_high",
        "label": "≥ 3.82 mm/yr",
        "plainLabel": "High uncertainty (≥ 1× noise floor)",
        "min": SIGMA_STABLE_MMYR,
        "max": None,
        "rgba": [220, 38, 38, 235],
        "hex": "#dc2626",
    },
]


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _reproject_nearest(src_path: Path, dst_crs: str = "EPSG:4326") -> tuple[np.ndarray, Any, Any]:
    with rasterio.open(src_path) as src:
        arr = src.read(1)
        transform, width, height = calculate_default_transform(
            src.crs, dst_crs, src.width, src.height, *src.bounds
        )
        dst_dtype = np.float32 if np.issubdtype(arr.dtype, np.floating) else np.uint8
        fill = np.nan if dst_dtype == np.float32 else 0
        dst = np.full((height, width), fill, dtype=dst_dtype)
        reproject(
            source=arr.astype(dst_dtype, copy=False),
            destination=dst,
            src_transform=src.transform,
            src_crs=src.crs,
            src_nodata=src.nodata,
            dst_transform=transform,
            dst_crs=dst_crs,
            dst_nodata=fill,
            resampling=Resampling.nearest,
        )
        bounds = rasterio.transform.array_bounds(height, width, transform)
        return dst, transform, bounds


def _render_velocity_rgba(vel: np.ndarray, valid: np.ndarray) -> Image.Image:
    h, w = vel.shape
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    masks = [
        valid & (vel < -30.0),
        valid & (vel >= -30.0) & (vel < -HOTSPOT_THRESHOLD_MMYR),
        valid & (vel >= -HOTSPOT_THRESHOLD_MMYR) & (vel < -SIGMA_STABLE_MMYR),
        valid & (vel >= -SIGMA_STABLE_MMYR) & (vel <= SIGMA_STABLE_MMYR),
        valid & (vel > SIGMA_STABLE_MMYR) & (vel <= HOTSPOT_THRESHOLD_MMYR),
        valid & (vel > HOTSPOT_THRESHOLD_MMYR) & (vel <= 20.0),
        valid & (vel > 20.0),
    ]
    for bin_def, m in zip(VELOCITY_BINS, masks, strict=True):
        rgba[m] = bin_def["rgba"]
    return Image.fromarray(rgba, mode="RGBA")


def _render_uncertainty_rgba(std: np.ndarray, valid: np.ndarray) -> Image.Image:
    h, w = std.shape
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    masks = [
        valid & (std < 1.2),
        valid & (std >= 1.2) & (std < 1.6),
        valid & (std >= 1.6) & (std < 2.2),
        valid & (std >= 2.2) & (std < SIGMA_STABLE_MMYR),
        valid & (std >= SIGMA_STABLE_MMYR),
    ]
    for bin_def, m in zip(STD_BINS, masks, strict=True):
        rgba[m] = bin_def["rgba"]
    return Image.fromarray(rgba, mode="RGBA")


def _render_tcoh_rgba(tcoh: np.ndarray, valid: np.ndarray) -> Image.Image:
    h, w = tcoh.shape
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    # viridis-like gradient across [0.70, 1.00]
    t = np.clip((tcoh - 0.70) / 0.30, 0.0, 1.0)
    t_stops = np.array([0.0, 0.33, 0.66, 1.0])
    r = np.interp(t, t_stops, [68, 49, 53, 253])
    g = np.interp(t, t_stops, [1, 104, 183, 231])
    b = np.interp(t, t_stops, [84, 142, 121, 37])
    rgba[valid, 0] = np.clip(r[valid], 0, 255).astype(np.uint8)
    rgba[valid, 1] = np.clip(g[valid], 0, 255).astype(np.uint8)
    rgba[valid, 2] = np.clip(b[valid], 0, 255).astype(np.uint8)
    rgba[valid, 3] = 215
    return Image.fromarray(rgba, mode="RGBA")


def _render_mask_rgba(valid: np.ndarray) -> Image.Image:
    h, w = valid.shape
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[valid] = [110, 212, 145, 165]
    return Image.fromarray(rgba, mode="RGBA")


def _extract_hotspots_geojson(
    vel_utm: np.ndarray,
    std_utm: np.ndarray,
    tcoh_utm: np.ndarray,
    valid_utm: np.ndarray,
    src_transform: Any,
    src_crs: Any,
) -> dict[str, Any]:
    px_area_km2 = abs(float(src_transform.a * src_transform.e)) / 1e6
    structure = np.ones((3, 3), dtype=int)  # Explicit 8-connectivity
    features: list[dict[str, Any]] = []

    classes = [
        ("subsidence_los", "Negative LOS Hotspot (< -11.47 mm/yr)", valid_utm & (vel_utm < -HOTSPOT_THRESHOLD_MMYR)),
        ("uplift_los", "Positive LOS Hotspot (> +11.47 mm/yr)", valid_utm & (vel_utm > HOTSPOT_THRESHOLD_MMYR)),
    ]

    for cls_id, cls_label, cls_mask in classes:
        lbl_arr, n_comp = ndimage.label(cls_mask, structure=structure)
        counts = np.bincount(lbl_arr.ravel())
        kept_ids = [int(i) for i in range(1, n_comp + 1) if counts[i] >= MIN_CLUSTER_PIXELS]
        kept_ids.sort(key=lambda i: int(counts[i]), reverse=True)

        geom_by_id: dict[int, list[dict[str, Any]]] = {cid: [] for cid in kept_ids}
        kept_mask = np.isin(lbl_arr, kept_ids)
        for geom, val in shapes(lbl_arr.astype(np.int32), mask=kept_mask, transform=src_transform, connectivity=8):
            cid = int(val)
            if cid in geom_by_id:
                geom_wgs = transform_geom(src_crs, "EPSG:4326", geom, precision=6)
                geom_by_id[cid].append(geom_wgs)

        prefix = "NEG" if cls_id == "subsidence_los" else "POS"
        for rank, cid in enumerate(kept_ids, start=1):
            cmask = lbl_arr == cid
            v_vals = vel_utm[cmask]
            s_vals = std_utm[cmask]
            t_vals = tcoh_utm[cmask]
            n_px = int(counts[cid])
            ys, xs = np.nonzero(cmask)
            cx_utm, cy_utm = rasterio.transform.xy(src_transform, float(np.mean(ys)), float(np.mean(xs)))
            centroid_wgs = transform_geom(
                src_crs, "EPSG:4326", {"type": "Point", "coordinates": [cx_utm, cy_utm]}, precision=5
            )
            lon_c, lat_c = centroid_wgs["coordinates"]

            polys = [g["coordinates"] for g in geom_by_id[cid] if g["type"] == "Polygon"]
            if not polys:
                continue
            geometry = (
                {"type": "Polygon", "coordinates": polys[0]}
                if len(polys) == 1
                else {"type": "MultiPolygon", "coordinates": polys}
            )
            peak_val = float(v_vals[int(np.argmax(np.abs(v_vals)))])
            features.append(
                {
                    "type": "Feature",
                    "geometry": geometry,
                    "properties": {
                        "hotspot_id": f"{prefix}-{rank:02d}",
                        "class": cls_id,
                        "class_label": cls_label,
                        "pixel_count": n_px,
                        "area_km2": round(n_px * px_area_km2, 4),
                        "mean_vel_mmyr": round(float(np.mean(v_vals)), 2),
                        "median_vel_mmyr": round(float(np.median(v_vals)), 2),
                        "peak_vel_mmyr": round(peak_val, 2),
                        "min_vel_mmyr": round(float(np.min(v_vals)), 2),
                        "max_vel_mmyr": round(float(np.max(v_vals)), 2),
                        "median_std_mmyr": round(float(np.median(s_vals[np.isfinite(s_vals)])), 2),
                        "median_tcoh": round(float(np.median(t_vals[np.isfinite(t_vals)])), 3),
                        "centroid_lat": round(float(lat_c), 5),
                        "centroid_lon": round(float(lon_c), 5),
                    },
                }
            )

    return {
        "type": "FeatureCollection",
        "metadata": {
            "source_geotiff": "velocity_los_mmyr.tif",
            "crs": "EPSG:4326",
            "threshold_mmyr": HOTSPOT_THRESHOLD_MMYR,
            "threshold_basis": "3 * sigma_stable (3.8236 mm/yr) from configs/gates/quality_gate.yaml",
            "connectivity_rule": "8-connected (3x3 pixel neighborhood on native 38.71m EPSG:32643 grid)",
            "min_cluster_pixels": MIN_CLUSTER_PIXELS,
            "min_cluster_area_km2": round(MIN_CLUSTER_PIXELS * px_area_km2, 4),
            "caveat": "LOS displacement hotspot polygons derived from single-track Path 27 ascending velocity; not directly equivalent to vertical ground motion.",
        },
        "features": features,
    }


def main() -> int:
    RASTERS_OUT.mkdir(parents=True, exist_ok=True)
    PUBLIC_DATA_OUT.mkdir(parents=True, exist_ok=True)
    VERIFIED_DATA_OUT.mkdir(parents=True, exist_ok=True)

    vel_p = GEOTIFF_DIR / "velocity_los_mmyr.tif"
    std_p = GEOTIFF_DIR / "velocity_std_mmyr.tif"
    tcoh_p = GEOTIFF_DIR / "temporal_coherence.tif"
    qm_p = GEOTIFF_DIR / "quality_mask.tif"
    manifest = json.loads((GEOTIFF_DIR / "map_manifest.json").read_text(encoding="utf-8"))

    # Read native UTM arrays once for hotspot extraction & stats
    with rasterio.open(vel_p) as sv, rasterio.open(std_p) as ss, rasterio.open(tcoh_p) as st, rasterio.open(qm_p) as sq:
        vel_utm = sv.read(1)
        std_utm = ss.read(1)
        tcoh_utm = st.read(1)
        qm_utm = sq.read(1)
        valid_utm = (qm_utm > 0) & np.isfinite(vel_utm)
        hotspots_geojson = _extract_hotspots_geojson(
            vel_utm, std_utm, tcoh_utm, valid_utm, sv.transform, sv.crs
        )

    # Reproject all four MOD-09 layers to WGS84 via nearest-neighbor resampling
    vel_wgs, _, vel_bounds = _reproject_nearest(vel_p)
    std_wgs, _, _ = _reproject_nearest(std_p)
    tcoh_wgs, _, _ = _reproject_nearest(tcoh_p)
    qm_wgs, _, _ = _reproject_nearest(qm_p)
    valid_wgs = (qm_wgs > 0) & np.isfinite(vel_wgs)

    _render_velocity_rgba(vel_wgs, valid_wgs).save(RASTERS_OUT / "delhi_b0_velocity_los_wgs84.png", optimize=True)
    _render_uncertainty_rgba(std_wgs, valid_wgs & np.isfinite(std_wgs)).save(
        RASTERS_OUT / "delhi_b0_uncertainty_wgs84.png", optimize=True
    )
    _render_tcoh_rgba(tcoh_wgs, valid_wgs & np.isfinite(tcoh_wgs)).save(
        RASTERS_OUT / "delhi_b0_temporal_coh_wgs84.png", optimize=True
    )
    _render_mask_rgba(valid_wgs).save(RASTERS_OUT / "delhi_b0_valid_mask_wgs84.png", optimize=True)

    (PUBLIC_DATA_OUT / "delhi_b0_hotspots.geojson").write_text(
        json.dumps(hotspots_geojson, separators=(",", ":")) + "\n", encoding="utf-8"
    )

    left, bottom, right, top = [float(x) for x in vel_bounds]
    vm = vel_utm[valid_utm]
    sm = std_utm[valid_utm & np.isfinite(std_utm)]
    tm = tcoh_utm[valid_utm & np.isfinite(tcoh_utm)]

    bin_counts = [
        int((valid_utm & (vel_utm < -30.0)).sum()),
        int((valid_utm & (vel_utm >= -30.0) & (vel_utm < -HOTSPOT_THRESHOLD_MMYR)).sum()),
        int((valid_utm & (vel_utm >= -HOTSPOT_THRESHOLD_MMYR) & (vel_utm < -SIGMA_STABLE_MMYR)).sum()),
        int((valid_utm & (vel_utm >= -SIGMA_STABLE_MMYR) & (vel_utm <= SIGMA_STABLE_MMYR)).sum()),
        int((valid_utm & (vel_utm > SIGMA_STABLE_MMYR) & (vel_utm <= HOTSPOT_THRESHOLD_MMYR)).sum()),
        int((valid_utm & (vel_utm > HOTSPOT_THRESHOLD_MMYR) & (vel_utm <= 20.0)).sum()),
        int((valid_utm & (vel_utm > 20.0)).sum()),
    ]
    std_counts = [
        int((valid_utm & (std_utm < 1.2)).sum()),
        int((valid_utm & (std_utm >= 1.2) & (std_utm < 1.6)).sum()),
        int((valid_utm & (std_utm >= 1.6) & (std_utm < 2.2)).sum()),
        int((valid_utm & (std_utm >= 2.2) & (std_utm < SIGMA_STABLE_MMYR)).sum()),
        int((valid_utm & (std_utm >= SIGMA_STABLE_MMYR)).sum()),
    ]

    meta_out = {
        "run_id": manifest["run_id"],
        "city_id": "delhi_ncr",
        "experiment_id": "B0",
        "epoch_start": manifest["epoch_start"],
        "epoch_end": manifest["epoch_end"],
        "epoch_count": manifest["epoch_count"],
        "geometry": "LOS (Path 27 Ascending / Track 27)",
        "units": "mm/yr",
        "phase_sign_convention": manifest["phase_sign_convention"],
        "source_crs_epsg": 32643,
        "posting_m": round(float(manifest["transform"][0]), 4),
        "source_shape": manifest["shape"],
        "reference_latlon": manifest["reference_latlon"],
        "validation_grade": manifest["validation_grade"],
        "validation_disclaimer": manifest["validation_disclaimer"],
        "sigma_stable_mmyr": round(SIGMA_STABLE_MMYR, 4),
        "hotspot_rule": {
            "threshold_mmyr": HOTSPOT_THRESHOLD_MMYR,
            "threshold_basis": "3 * sigma_stable (quality_gate.yaml)",
            "connectivity": "8-connected (3x3 pixel neighborhood on native UTM grid)",
            "min_cluster_pixels": MIN_CLUSTER_PIXELS,
            "min_cluster_area_km2": hotspots_geojson["metadata"]["min_cluster_area_km2"],
            "subsidence_cluster_count": sum(
                1 for f in hotspots_geojson["features"] if f["properties"]["class"] == "subsidence_los"
            ),
            "uplift_cluster_count": sum(
                1 for f in hotspots_geojson["features"] if f["properties"]["class"] == "uplift_los"
            ),
        },
        "reprojection_method": {
            "target_crs": "EPSG:4326",
            "resampling": "nearest",
            "quantisation_note": "7 discrete LOS velocity classes centered on the ±3.824 mm/yr noise floor; nearest-neighbor resampling preserves exact source bin values without interpolating NoData edges.",
        },
        "wgs84_bounds": [left, bottom, right, top],
        "wgs84_coordinates_quad": [[left, top], [right, top], [right, bottom], [left, bottom]],
        "wgs84_shape": list(vel_wgs.shape),
        "summary_stats": {
            "valid_pixel_count": int(valid_utm.sum()),
            "total_pixel_count": int(vel_utm.size),
            "coverage_pct": round(100.0 * float(valid_utm.sum()) / float(vel_utm.size), 2),
            "velocity_min_mmyr": round(float(np.min(vm)), 2),
            "velocity_p5_mmyr": round(float(np.percentile(vm, 5)), 2),
            "velocity_median_mmyr": round(float(np.median(vm)), 2),
            "velocity_p95_mmyr": round(float(np.percentile(vm, 95)), 2),
            "velocity_max_mmyr": round(float(np.max(vm)), 2),
            "velocity_std_median_mmyr": round(float(np.median(sm)), 3),
            "velocity_std_p95_mmyr": round(float(np.percentile(sm, 95)), 3),
            "temporal_coherence_median": round(float(np.median(tm)), 4),
        },
        "velocity_bins": [
            {**{k: v for k, v in b.items() if k != "rgba"}, "pixelCount": c}
            for b, c in zip(VELOCITY_BINS, bin_counts, strict=True)
        ],
        "uncertainty_bins": [
            {**{k: v for k, v in b.items() if k != "rgba"}, "pixelCount": c}
            for b, c in zip(STD_BINS, std_counts, strict=True)
        ],
        "overlay_urls": {
            "velocity": "/rasters/delhi_b0_velocity_los_wgs84.png",
            "uncertainty": "/rasters/delhi_b0_uncertainty_wgs84.png",
            "temporalCoherence": "/rasters/delhi_b0_temporal_coh_wgs84.png",
            "validMask": "/rasters/delhi_b0_valid_mask_wgs84.png",
            "hotspotsGeojson": "/data/delhi_b0_hotspots.geojson",
        },
        "release_assets": [
            {
                "id": "velocity_geotiff",
                "filename": "velocity_los_mmyr.tif",
                "label": "LOS Displacement Velocity (mm/yr)",
                "crs": "EPSG:32643",
                "nodata": "NaN",
                "units": "mm/yr (Line-of-Sight)",
                "size_bytes": vel_p.stat().st_size,
                "sha256": _sha256(vel_p),
                "url": f"{RELEASE_BASE_URL}/velocity_los_mmyr.tif",
                "license": "Derived from ESA Copernicus Sentinel-1 (2021-2022) via ASF DAAC; open CC-BY-4.0 / MIT code",
            },
            {
                "id": "uncertainty_geotiff",
                "filename": "velocity_std_mmyr.tif",
                "label": "LOS Velocity Standard Error (mm/yr)",
                "crs": "EPSG:32643",
                "nodata": "NaN",
                "units": "mm/yr (1-sigma formal velocity uncertainty)",
                "size_bytes": std_p.stat().st_size,
                "sha256": _sha256(std_p),
                "url": f"{RELEASE_BASE_URL}/velocity_std_mmyr.tif",
                "license": "Derived from ESA Copernicus Sentinel-1 (2021-2022) via ASF DAAC; open CC-BY-4.0 / MIT code",
            },
            {
                "id": "temporal_coherence_geotiff",
                "filename": "temporal_coherence.tif",
                "label": "Temporal Coherence [0, 1]",
                "crs": "EPSG:32643",
                "nodata": "NaN",
                "units": "dimensionless [0, 1]",
                "size_bytes": tcoh_p.stat().st_size,
                "sha256": _sha256(tcoh_p),
                "url": f"{RELEASE_BASE_URL}/temporal_coherence.tif",
                "license": "Derived from ESA Copernicus Sentinel-1 (2021-2022) via ASF DAAC; open CC-BY-4.0 / MIT code",
            },
            {
                "id": "quality_mask_geotiff",
                "filename": "quality_mask.tif",
                "label": "Valid Pixel Quality Mask (temporal_coherence >= 0.70)",
                "crs": "EPSG:32643",
                "nodata": "0",
                "units": "binary {0, 1}",
                "size_bytes": qm_p.stat().st_size,
                "sha256": _sha256(qm_p),
                "url": f"{RELEASE_BASE_URL}/quality_mask.tif",
                "license": "Derived from ESA Copernicus Sentinel-1 (2021-2022) via ASF DAAC; open CC-BY-4.0 / MIT code",
            },
        ],
    }

    (VERIFIED_DATA_OUT / "delhi_b0_raster_meta.json").write_text(
        json.dumps(meta_out, indent=2) + "\n", encoding="utf-8"
    )
    print(
        "Generated Phase 1 assets:",
        "valid_px=",
        meta_out["summary_stats"]["valid_pixel_count"],
        "hotspots=",
        len(hotspots_geojson["features"]),
        "wgs84_bounds=",
        meta_out["wgs84_bounds"],
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
