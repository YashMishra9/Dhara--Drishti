"""
Generate Phase 2 verified spatial summaries, 61-epoch time series, and
open-licensed Delhi NCR administrative boundaries & locality index.

Sources (read-only):
  - /home/yashmish/dhara_ph07_sweeps/mod09_ph07_bundle/geotiffs/*.tif (MOD-09 B0)
  - /home/yashmish/dhara_ph04_b0/deformation/geo/geo_velocity.tif
  - /home/yashmish/dhara_ph04_b0/deformation/geo/geo_timeseries_ramp_demErr.h5
  - frontend/public/data/delhi_b0_hotspots.geojson
  - scratch delhi_ncr_adm2.geojson (geoBoundaries IND ADM2, ODbL-1.0)
  - scratch datameet_delhi_wards.geojson (DataMeet Delhi Wards, CC-BY-SA-2.5-IN)

Does not alter any raw GeoTIFF/HDF5 outputs or running pipeline workspaces.
"""

from __future__ import annotations

import json
from pathlib import Path
import h5py
import numpy as np
import rasterio
from rasterio.features import geometry_mask, rasterize
from rasterio.warp import Resampling, reproject


WSL_MOD09 = Path("/home/yashmish/dhara_ph07_sweeps/mod09_ph07_bundle/geotiffs")
WSL_GEO = Path("/home/yashmish/dhara_ph04_b0/deformation/geo")

REPO_WIN = Path("/mnt/d/Dhara--Drishti")
OUT_DATA = REPO_WIN / "frontend" / "public" / "data"
SCRATCH_WIN = Path(
    "/mnt/c/Users/luffy/.gemini/antigravity/brain/f0a8b799-688c-41d3-9a52-caa070e7dcbb/scratch"
)

BBOX_DELHI_B0 = (76.58718, 28.26406, 77.62007, 28.79873)
SIGMA_STABLE = 3.8236


def round_coords(coords, ndigits: int = 5):
    if isinstance(coords[0], (int, float)):
        return [round(float(coords[0]), ndigits), round(float(coords[1]), ndigits)]
    return [round_coords(c, ndigits) for c in coords]


def geom_bbox(geom: dict) -> tuple[float, float, float, float]:
    xs: list[float] = []
    ys: list[float] = []

    def walk(c):
        if isinstance(c[0], (int, float)):
            xs.append(float(c[0]))
            ys.append(float(c[1]))
        else:
            for item in c:
                walk(item)

    walk(geom["coordinates"])
    return min(xs), min(ys), max(xs), max(ys)


def bboxes_intersect(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
    return a[2] >= b[0] and a[0] <= b[2] and a[3] >= b[1] and a[1] <= b[3]


def classify_trend(dates_yr: np.ndarray, series_mm: np.ndarray, vel_mmyr: float) -> dict:
    """Classify cumulative 61-epoch series purely from linear vs segmented slope."""
    if abs(vel_mmyr) < SIGMA_STABLE:
        return {
            "trend_class": "within_noise_floor",
            "slope_2021_mmyr": 0.0,
            "slope_2022_mmyr": 0.0,
            "r2_linear": 0.0,
        }
    t = dates_yr - dates_yr[0]
    slope_all, intercept_all = np.polyfit(t, series_mm, 1)
    pred = slope_all * t + intercept_all
    ss_res = float(np.sum((series_mm - pred) ** 2))
    ss_tot = float(np.sum((series_mm - np.mean(series_mm)) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 1e-6 else 0.0

    mid = dates_yr < 2022.0
    s21 = float(np.polyfit(t[mid], series_mm[mid], 1)[0]) if np.sum(mid) >= 5 else float(slope_all)
    s22 = float(np.polyfit(t[~mid], series_mm[~mid], 1)[0]) if np.sum(~mid) >= 5 else float(slope_all)

    if vel_mmyr < -SIGMA_STABLE:
        if r2 >= 0.65 and abs(s22) <= abs(s21) * 1.45 and s22 < -1.0:
            tclass = "persistent_subsiding"
        elif s22 < s21 - 5.0:
            tclass = "accelerating_away"
        else:
            tclass = "variable_away"
    else:
        if r2 >= 0.65 and s22 >= s21 * 0.55 and s22 > 1.0:
            tclass = "persistent_uplift"
        elif s22 > s21 + 5.0:
            tclass = "accelerating_toward"
        else:
            tclass = "variable_toward"

    return {
        "trend_class": tclass,
        "slope_2021_mmyr": round(s21, 2),
        "slope_2022_mmyr": round(s22, 2),
        "r2_linear": round(max(0.0, min(1.0, r2)), 3),
    }


def date_to_decimal_year(date_str: str) -> float:
    y = int(date_str[:4])
    m = int(date_str[4:6])
    d = int(date_str[6:8])
    days_before = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    doy = days_before[m - 1] + d - 1
    return y + doy / 365.25


def main() -> None:
    OUT_DATA.mkdir(parents=True, exist_ok=True)

    # 1. Load reference WGS84 grid matching geo_timeseries_ramp_demErr.h5
    with rasterio.open(WSL_GEO / "geo_velocity.tif") as ref_src:
        geo_transform = ref_src.transform
        geo_crs = ref_src.crs
        geo_h, geo_w = ref_src.height, ref_src.width

    def warp_to_geo(path: Path, is_mask: bool = False) -> np.ndarray:
        dst = np.full((geo_h, geo_w), np.nan, dtype=np.float32)
        with rasterio.open(path) as src:
            reproject(
                source=rasterio.band(src, 1),
                destination=dst,
                src_transform=src.transform,
                src_crs=src.crs,
                dst_transform=geo_transform,
                dst_crs=geo_crs,
                resampling=Resampling.nearest,
                dst_nodata=0 if is_mask else np.nan,
            )
        return dst

    print("Warping MOD-09 B0 rasters onto WGS84 H5 grid...")
    vel = warp_to_geo(WSL_MOD09 / "velocity_los_mmyr.tif")
    std = warp_to_geo(WSL_MOD09 / "velocity_std_mmyr.tif")
    tcoh = warp_to_geo(WSL_MOD09 / "temporal_coherence.tif")
    qmask = warp_to_geo(WSL_MOD09 / "quality_mask.tif", is_mask=True)
    valid = (qmask > 0.5) & np.isfinite(vel) & np.isfinite(std) & np.isfinite(tcoh)
    print(f"Valid Geo-grid pixels: {int(np.sum(valid)):,}")

    # 2. Load 61-epoch H5 cumulative timeseries (61, 1619, 2453) in meters -> mm
    print("Loading 61-epoch HDF5 time-series cube into memory...")
    with h5py.File(WSL_GEO / "geo_timeseries_ramp_demErr.h5", "r") as h5f:
        raw_dates = [
            d.decode("utf-8") if isinstance(d, bytes) else str(d) for d in h5f["date"][:]
        ]
        bperp = [round(float(b), 1) for b in h5f["bperp"][:]]
        ts_mm = h5f["timeseries"][:].astype(np.float32) * 1000.0
        ref_lat = float(h5f.attrs.get("REF_LAT", 28.61864281))
        ref_lon = float(h5f.attrs.get("REF_LON", 77.03276062))

    dates_iso = [f"{d[:4]}-{d[4:6]}-{d[6:8]}" for d in raw_dates]
    dates_yr = np.array([date_to_decimal_year(d) for d in raw_dates], dtype=np.float64)

    def summarize_mask(mask: np.ndarray, include_iqr: bool = False) -> dict | None:
        m = mask & valid
        n_px = int(np.sum(m))
        if n_px < 10:
            return None
        v_vals = vel[m]
        s_vals = std[m]
        t_vals = tcoh[m]
        series = ts_mm[:, m]
        mean_ts = np.nanmean(series, axis=1)
        med_v = float(np.median(v_vals))
        mean_v = float(np.mean(v_vals))
        out = {
            "valid_px": n_px,
            "median_vel_mmyr": round(med_v, 2),
            "mean_vel_mmyr": round(mean_v, 2),
            "p10_vel_mmyr": round(float(np.percentile(v_vals, 10)), 2),
            "p90_vel_mmyr": round(float(np.percentile(v_vals, 90)), 2),
            "peak_neg_mmyr": round(float(np.min(v_vals)), 2),
            "peak_pos_mmyr": round(float(np.max(v_vals)), 2),
            "median_std_mmyr": round(float(np.median(s_vals)), 2),
            "median_tcoh": round(float(np.median(t_vals)), 3),
            "series_mean_mm": [round(float(x), 1) for x in mean_ts],
        }
        if include_iqr:
            p25_ts = np.nanpercentile(series, 25, axis=1)
            p75_ts = np.nanpercentile(series, 75, axis=1)
            out["series_p25_mm"] = [round(float(x), 1) for x in p25_ts]
            out["series_p75_mm"] = [round(float(x), 1) for x in p75_ts]
        out.update(classify_trend(dates_yr, mean_ts, med_v))
        return out

    # 3. Extract 61-epoch series for all 49 derived Hotspots
    hotspots_path = OUT_DATA / "delhi_b0_hotspots.geojson"
    hotspots_gj = json.loads(hotspots_path.read_text(encoding="utf-8"))
    hotspot_series: dict[str, dict] = {}
    for feat in hotspots_gj["features"]:
        hid = feat["properties"]["hotspot_id"]
        mask = ~geometry_mask(
            [feat["geometry"]], out_shape=(geo_h, geo_w), transform=geo_transform, invert=False
        )
        summary = summarize_mask(mask, include_iqr=True)
        if summary:
            hotspot_series[hid] = {
                "id": hid,
                "label": f"Hotspot {hid} ({'Away / Subsiding LOS' if feat['properties']['class'] == 'subsidence_los' else 'Toward / Uplift LOS'})",
                "class": feat["properties"]["class"],
                "centroid": [
                    feat["properties"]["centroid_lon"],
                    feat["properties"]["centroid_lat"],
                ],
                **summary,
            }
    print(f"Extracted 61-epoch timeseries for {len(hotspot_series)} hotspot clusters.")

    # Reference point 3x3 pixel window control
    ref_col, ref_row = ~geo_transform * (ref_lon, ref_lat)
    rr, cc = int(round(ref_row)), int(round(ref_col))
    ref_mask = np.zeros((geo_h, geo_w), dtype=bool)
    ref_mask[max(0, rr - 2) : min(geo_h, rr + 3), max(0, cc - 2) : min(geo_w, cc + 3)] = True
    ref_summary = summarize_mask(ref_mask, include_iqr=True)

    # 4. Aggregate NCR Districts (geoBoundaries IND ADM2, ODbL-1.0)
    adm2_raw = json.loads((SCRATCH_WIN / "delhi_ncr_adm2.geojson").read_text(encoding="utf-8"))
    district_features = []
    district_series: dict[str, dict] = {}
    localities: list[dict] = []

    for feat in adm2_raw["features"]:
        name = str(feat["properties"].get("shapeName") or "").strip()
        gb_id = str(feat["properties"].get("shapeID") or name)
        bb = geom_bbox(feat["geometry"])
        if not bboxes_intersect(bb, BBOX_DELHI_B0):
            continue
        geom_r = {
            "type": feat["geometry"]["type"],
            "coordinates": round_coords(feat["geometry"]["coordinates"], 4),
        }
        mask = ~geometry_mask(
            [feat["geometry"]], out_shape=(geo_h, geo_w), transform=geo_transform, invert=False
        )
        stats = summarize_mask(mask, include_iqr=True)
        c_lon = round((bb[0] + bb[2]) / 2.0, 5)
        c_lat = round((bb[1] + bb[3]) / 2.0, 5)
        area_id = f"DIST_{name.upper().replace(' ', '_')}"
        props = {
            "area_id": area_id,
            "name": name,
            "level": "District (ADM2)",
            "shape_id": gb_id,
            "license": "ODbL-1.0 (geoBoundaries IND ADM2, 2021)",
            "centroid_lon": c_lon,
            "centroid_lat": c_lat,
            "bbox": [round(x, 4) for x in bb],
            "has_b0_coverage": stats is not None and stats["valid_px"] >= 50,
            "valid_px": stats["valid_px"] if stats else 0,
            "median_vel_mmyr": stats["median_vel_mmyr"] if stats else None,
            "mean_vel_mmyr": stats["mean_vel_mmyr"] if stats else None,
            "peak_neg_mmyr": stats["peak_neg_mmyr"] if stats else None,
            "peak_pos_mmyr": stats["peak_pos_mmyr"] if stats else None,
            "median_std_mmyr": stats["median_std_mmyr"] if stats else None,
            "median_tcoh": stats["median_tcoh"] if stats else None,
            "trend_class": stats["trend_class"] if stats else "no_coverage",
        }
        district_features.append({"type": "Feature", "properties": props, "geometry": geom_r})
        if stats and stats["valid_px"] >= 50:
            district_series[area_id] = {"id": area_id, "label": f"{name} District", **stats}
        localities.append(
            {
                "id": area_id,
                "name": name,
                "subtitle": "NCR District (geoBoundaries ADM2)",
                "kind": "district",
                "center": [c_lon, c_lat],
                "bbox": props["bbox"],
                "valid_px": props["valid_px"],
                "median_vel_mmyr": props["median_vel_mmyr"],
                "peak_neg_mmyr": props["peak_neg_mmyr"],
                "median_std_mmyr": props["median_std_mmyr"],
                "timeseries_key": area_id if area_id in district_series else None,
            }
        )

    (OUT_DATA / "delhi_ncr_districts.geojson").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "attribution": "geoBoundaries IND ADM2 (ODbL-1.0)",
                "features": district_features,
            },
            separators=(",", ":"),
        ),
        encoding="utf-8",
    )
    print(f"Wrote {len(district_features)} NCR Districts.")

    # 5. Aggregate Delhi Municipal Wards (DataMeet Delhi Wards, CC-BY-SA-2.5-IN)
    wards_raw = json.loads((SCRATCH_WIN / "datameet_delhi_wards.geojson").read_text(encoding="utf-8"))
    ward_features = []
    ward_series: dict[str, dict] = {}
    for idx, feat in enumerate(wards_raw["features"]):
        wname = str(feat["properties"].get("Ward_Name") or "").strip()
        wno = str(feat["properties"].get("Ward_No") or f"{idx}").strip()
        if not wname:
            continue
        bb = geom_bbox(feat["geometry"])
        if not bboxes_intersect(bb, BBOX_DELHI_B0):
            continue
        geom_r = {
            "type": feat["geometry"]["type"],
            "coordinates": round_coords(feat["geometry"]["coordinates"], 4),
        }
        mask = ~geometry_mask(
            [feat["geometry"]], out_shape=(geo_h, geo_w), transform=geo_transform, invert=False
        )
        stats = summarize_mask(mask, include_iqr=False)
        if not stats or stats["valid_px"] < 25:
            continue
        c_lon = round((bb[0] + bb[2]) / 2.0, 5)
        c_lat = round((bb[1] + bb[3]) / 2.0, 5)
        area_id = f"WARD_{wno}"
        pretty = wname.title()
        props = {
            "area_id": area_id,
            "ward_no": wno,
            "name": pretty,
            "level": "Delhi Ward",
            "license": "CC-BY-SA-2.5-IN (DataMeet Municipal Spatial Data)",
            "centroid_lon": c_lon,
            "centroid_lat": c_lat,
            "bbox": [round(x, 4) for x in bb],
            "valid_px": stats["valid_px"],
            "median_vel_mmyr": stats["median_vel_mmyr"],
            "mean_vel_mmyr": stats["mean_vel_mmyr"],
            "peak_neg_mmyr": stats["peak_neg_mmyr"],
            "peak_pos_mmyr": stats["peak_pos_mmyr"],
            "median_std_mmyr": stats["median_std_mmyr"],
            "median_tcoh": stats["median_tcoh"],
            "trend_class": stats["trend_class"],
        }
        ward_features.append({"type": "Feature", "properties": props, "geometry": geom_r})
        ward_series[area_id] = {"id": area_id, "label": f"{pretty} (Ward {wno})", **stats}
        localities.append(
            {
                "id": area_id,
                "name": pretty,
                "subtitle": f"Delhi Municipal Ward {wno}",
                "kind": "ward",
                "center": [c_lon, c_lat],
                "bbox": props["bbox"],
                "valid_px": stats["valid_px"],
                "median_vel_mmyr": stats["median_vel_mmyr"],
                "peak_neg_mmyr": stats["peak_neg_mmyr"],
                "median_std_mmyr": stats["median_std_mmyr"],
                "timeseries_key": area_id,
            }
        )

    (OUT_DATA / "delhi_ncr_wards.geojson").write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "attribution": "DataMeet Municipal Spatial Data (CC-BY-SA-2.5-IN)",
                "features": ward_features,
            },
            separators=(",", ":"),
        ),
        encoding="utf-8",
    )
    print(f"Wrote {len(ward_features)} overlapping Delhi Municipal Wards.")

    # Add curated named hotspots & landmark aliases for instant intuitive search
    for hid, hs in hotspot_series.items():
        feat_match = next(f for f in hotspots_gj["features"] if f["properties"]["hotspot_id"] == hid)
        p = feat_match["properties"]
        hs_bb = [round(x, 4) for x in geom_bbox(feat_match["geometry"])]
        localities.append(
            {
                "id": hid,
                "name": f"Hotspot {hid} ({'Sub-LOS' if p['class']=='subsidence_los' else 'Uplift-LOS'})",
                "subtitle": f"Derived 8-connected cluster · {p['pixel_count']} px ({p['area_km2']} km²)",
                "kind": "hotspot",
                "center": [p["centroid_lon"], p["centroid_lat"]],
                "bbox": hs_bb,
                "valid_px": p["pixel_count"],
                "median_vel_mmyr": p["median_vel_mmyr"],
                "peak_neg_mmyr": p["peak_vel_mmyr"] if p["class"] == "subsidence_los" else p["min_vel_mmyr"],
                "median_std_mmyr": p["median_std_mmyr"],
                "timeseries_key": hid,
            }
        )

    # Named SW Delhi corridor landmarks verified from study bbox / anchors
    named_places = [
        ("LOC_DWARKA_SEC", "Dwarka / Sector 9–12 Uplift Zone", "Named InSAR Reference Zone (SW Delhi)", 77.058, 28.582, "POS-01"),
        ("LOC_KAPASHERA", "Kapashera–Bijwasan Subsidence Core", "Severe Negative-LOS Corridor (SW Delhi)", 77.068, 28.526, "NEG-01"),
        ("LOC_IGI", "IGI Airport / Samalkha Corridor", "Airport & Najafgarh-Kapashera Edge", 77.088, 28.556, "WARD_143"),
        ("LOC_DWARKA_21", "Dwarka Sector 21 / Shahabad Mohammadpur", "Southwest Delhi Corridor", 77.058, 28.552, "WARD_141"),
        ("LOC_REF_PT", "Locked B0 Reference Point (NW Dwarka)", "Zero-motion MintPy anchor (-0.24 mm/yr)", ref_lon, ref_lat, "REF_POINT"),
    ]
    for pid, pname, psub, lon, lat, ts_key in named_places:
        m_cell = (np.hypot((np.arange(geo_w)[None, :] - ((lon - geo_transform.c) / geo_transform.a)),
                           (np.arange(geo_h)[:, None] - ((lat - geo_transform.f) / geo_transform.e))) <= 8.0) & valid
        localities.append(
            {
                "id": pid,
                "name": pname,
                "subtitle": psub,
                "kind": "landmark",
                "center": [round(lon, 5), round(lat, 5)],
                "bbox": [round(lon - 0.025, 4), round(lat - 0.02, 4), round(lon + 0.025, 4), round(lat + 0.02, 4)],
                "valid_px": int(np.sum(m_cell)),
                "median_vel_mmyr": round(float(np.median(vel[m_cell])), 2) if np.sum(m_cell) else None,
                "peak_neg_mmyr": round(float(np.min(vel[m_cell])), 2) if np.sum(m_cell) else None,
                "median_std_mmyr": round(float(np.median(std[m_cell])), 2) if np.sum(m_cell) else None,
                "timeseries_key": ts_key if (ts_key in hotspot_series or ts_key in ward_series or ts_key == "REF_POINT") else None,
            }
        )

    (OUT_DATA / "delhi_ncr_localities.json").write_text(
        json.dumps(localities, separators=(",", ":")), encoding="utf-8"
    )
    print(f"Wrote {len(localities)} searchable Delhi NCR localities.")

    # 6. Export full 61-epoch lookup for hotspots + districts + top wards + ref
    ts_payload = {
        "dates": dates_iso,
        "bperp_m": bperp,
        "epoch_count": len(dates_iso),
        "units": "mm",
        "geometry": "LOS (Path 27 Ascending / IW2)",
        "reference_point": ref_summary,
        "hotspots": hotspot_series,
        "districts": district_series,
        "wards": ward_series,
    }
    (OUT_DATA / "delhi_b0_timeseries.json").write_text(
        json.dumps(ts_payload, separators=(",", ":")), encoding="utf-8"
    )

    # 7. Extract ~700m x 700m (20x20 grid block on 1619x2453) spatial summary grid
    # Enables instant area summary + real 61-epoch curve anywhere user clicks on the map!
    step_y, step_x = 20, 18  # ~0.0062 deg (~690m N-S) x ~0.0074 deg (~725m E-W)
    cells = []
    for r0 in range(0, geo_h, step_y):
        r1 = min(geo_h, r0 + step_y)
        for c0 in range(0, geo_w, step_x):
            c1 = min(geo_w, c0 + step_x)
            sub_valid = valid[r0:r1, c0:c1]
            n_px = int(np.sum(sub_valid))
            if n_px < 25:
                continue
            v_sub = vel[r0:r1, c0:c1][sub_valid]
            s_sub = std[r0:r1, c0:c1][sub_valid]
            t_sub = tcoh[r0:r1, c0:c1][sub_valid]
            ts_sub = np.nanmean(ts_mm[:, r0:r1, c0:c1][:, sub_valid], axis=1)
            med_v = float(np.median(v_sub))
            rc = (r0 + r1) / 2.0
            cc_ = (c0 + c1) / 2.0
            clon, clat = geo_transform * (cc_, rc)
            trend_meta = classify_trend(dates_yr, ts_sub, med_v)
            cells.append(
                [
                    round(float(clon), 4),
                    round(float(clat), 4),
                    n_px,
                    round(med_v, 2),
                    round(float(np.mean(v_sub)), 2),
                    round(float(np.percentile(v_sub, 10)), 2),
                    round(float(np.percentile(v_sub, 90)), 2),
                    round(float(np.min(v_sub)), 2),
                    round(float(np.max(v_sub)), 2),
                    round(float(np.median(s_sub)), 2),
                    round(float(np.median(t_sub)), 3),
                    trend_meta["trend_class"],
                    [int(round(float(x) * 10.0)) for x in ts_sub],
                ]
            )

    grid_payload = {
        "cell_size_approx_m": 700,
        "radius_hint_m": 500,
        "dates": dates_iso,
        "series_scale": 0.1,
        "fields": [
            "lon",
            "lat",
            "valid_px",
            "median_vel_mmyr",
            "mean_vel_mmyr",
            "p10_vel_mmyr",
            "p90_vel_mmyr",
            "peak_neg_mmyr",
            "peak_pos_mmyr",
            "median_std_mmyr",
            "median_tcoh",
            "trend_class",
            "series_tenths_mm",
        ],
        "cells": cells,
    }
    (OUT_DATA / "delhi_b0_grid_stats.json").write_text(
        json.dumps(grid_payload, separators=(",", ":")), encoding="utf-8"
    )
    print(f"Wrote {len(cells)} ~700m spatial cells with real 61-epoch curves.")

    # 8. Write Attribution & License Manifest
    licenses_payload = {
        "updated_utc": "2026-12-14",
        "sources": [
            {
                "id": "copernicus_sentinel1",
                "title": "Copernicus Sentinel-1 IW SLC Imagery",
                "provider": "European Space Agency (ESA) / Alaska Satellite Facility",
                "license": "Copernicus Sentinel Data Terms (Open & Free, attribution required)",
                "url": "https://dataspace.copernicus.eu/",
                "used_in": "B0 61-date InSAR stack (Track 27 Ascending, IW2, 2021-01-03..2022-12-24)",
            },
            {
                "id": "geoboundaries_ind_adm2",
                "title": "geoBoundaries India ADM2 District Boundaries (2021)",
                "provider": "William & Mary geoLab / PathwaysData GeoNode",
                "license": "Open Data Commons Open Database License 1.0 (ODbL-1.0)",
                "url": "https://www.geoboundaries.org/api/current/gbOpen/IND/ADM2/",
                "used_in": "delhi_ncr_districts.geojson & District locality index",
            },
            {
                "id": "datameet_delhi_wards",
                "title": "DataMeet Delhi Municipal Ward Boundaries",
                "provider": "DataMeet India Community Municipal Spatial Data",
                "license": "Creative Commons Attribution-ShareAlike 2.5 India (CC BY-SA 2.5 IN)",
                "url": "https://github.com/datameet/Municipal_Spatial_Data/tree/master/Delhi",
                "used_in": "delhi_ncr_wards.geojson & Delhi Ward locality search",
            },
            {
                "id": "copernicus_dem",
                "title": "Copernicus DEM GLO-30 & SRTM 1-Arcsecond",
                "provider": "ESA / NASA",
                "license": "Copernicus DEM Licence (Free and Open Access)",
                "url": "https://spacedata.copernicus.eu/collections/copernicus-digital-elevation-model",
                "used_in": "ISCE2 topsStack topographic coregistration & MintPy DEM error modeling",
            },
        ],
    }
    (OUT_DATA / "attribution_licenses.json").write_text(
        json.dumps(licenses_payload, indent=2), encoding="utf-8"
    )
    print("All Phase 2 datasets generated successfully!")


if __name__ == "__main__":
    main()
