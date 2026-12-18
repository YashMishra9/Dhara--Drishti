"""MOD-09 X2 Screening Helpers: OSM Infrastructure Proximity & Hydromet Context.

Pure-Python / NumPy screening helpers implementing REC-6.2 without extra binary GIS
dependencies so minimal CPU installs and CI environments run identically to WSL2.

Scientific guardrail (AVOID-2 / AVOID-3):
- Geographic proximity to rail or transit corridors is strictly spatial context, NOT a
  structural safety evaluation, engineering rating, or proof of causation.
- Regional monsoon precipitation alignment is background hydrological context only, NOT
  direct proof of seasonal poroelastic recharge vs. persistent overdraft.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Literal, Mapping, Sequence

import numpy as np

from dhara_drishti.mapping.schemas import MappingError

EARTH_MEAN_RADIUS_M = 6371008.8

INFRA_PROXIMITY_CAVEAT = (
    "Geographic proximity screening only (WGS84 local tangent-plane distance between "
    "OpenStreetMap rail/metro corridors and derived B0 LOS hotspot outlines/centroids). "
    "Proximity does NOT establish structural distress, tunnel-induced settlement, or "
    "track/building safety."
)

HYDROMET_CONTEXT_CAVEAT = (
    "Regional ERA5/Open-Meteo precipitation and CGWB groundwater depth summaries provide "
    "hydrological screening context only. Coincidence between monsoon rainfall and LOS "
    "time-series trajectories does not isolate aquifer compaction from building load "
    "or unmodeled tropospheric delay in single-track Sentinel-1 InSAR."
)


@dataclass(frozen=True)
class CorridorPolyline:
    """OpenStreetMap rail or transit corridor geometry in WGS84 (lon, lat)."""

    corridor_id: str
    name: str
    corridor_type: Literal["metro", "light_rail", "rail"]
    network: str
    segments_lonlat: tuple[tuple[tuple[float, float], ...], ...]


@dataclass(frozen=True)
class HotspotFeatureSummary:
    """Minimal verified B0 hotspot attributes needed for perimeter proximity screening."""

    hotspot_id: str
    class_name: str
    centroid_lonlat: tuple[float, float]
    median_vel_mmyr: float
    peak_vel_mmyr: float
    area_km2: float
    boundary_lonlat: tuple[tuple[float, float], ...] = ()


def haversine_distance_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """Return great-circle distance in meters between two WGS84 points."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi * 0.5) ** 2 + math.cos(phi1) * math.cos(phi2) * (math.sin(dlmb * 0.5) ** 2)
    return 2.0 * EARTH_MEAN_RADIUS_M * math.asin(min(1.0, math.sqrt(max(0.0, a))))


def point_to_segment_distance_m(
    lon: float,
    lat: float,
    lon1: float,
    lat1: float,
    lon2: float,
    lat2: float,
) -> float:
    """Shortest distance (meters) from WGS84 point `(lon, lat)` to segment `(lon1,lat1)-(lon2,lat2)`.

    Uses a local equirectangular tangent-plane projection centered at segment midpoint latitude,
    accurate to < 0.2% across metropolitan spans (< 100 km) without external GEOS binaries.
    """
    lat0_rad = math.radians((lat1 + lat2 + lat) / 3.0)
    cos_lat0 = max(1e-6, math.cos(lat0_rad))
    deg_to_m_lat = math.radians(1.0) * EARTH_MEAN_RADIUS_M
    deg_to_m_lon = deg_to_m_lat * cos_lat0

    ax = (lon1 - lon) * deg_to_m_lon
    ay = (lat1 - lat) * deg_to_m_lat
    bx = (lon2 - lon) * deg_to_m_lon
    by = (lat2 - lat) * deg_to_m_lat

    vx = bx - ax
    vy = by - ay
    seg_len_sq = vx * vx + vy * vy
    if seg_len_sq <= 1e-12:
        return math.hypot(ax, ay)

    t = -(ax * vx + ay * vy) / seg_len_sq
    t = max(0.0, min(1.0, t))
    cx = ax + t * vx
    cy = ay + t * vy
    return math.hypot(cx, cy)


def polyline_length_km(segments_lonlat: Sequence[Sequence[tuple[float, float]]]) -> float:
    """Compute total polyline length in kilometers across multi-segment corridors."""
    total_m = 0.0
    for seg in segments_lonlat:
        for i in range(len(seg) - 1):
            lon1, lat1 = seg[i]
            lon2, lat2 = seg[i + 1]
            total_m += haversine_distance_m(lon1, lat1, lon2, lat2)
    return total_m / 1000.0


def min_distance_point_to_corridor_m(
    lon: float,
    lat: float,
    corridor: CorridorPolyline,
) -> float:
    """Minimum distance (meters) from a WGS84 point to any vertex/segment of `corridor`."""
    best = math.inf
    for seg in corridor.segments_lonlat:
        if len(seg) == 0:
            continue
        if len(seg) == 1:
            d = haversine_distance_m(lon, lat, seg[0][0], seg[0][1])
            if d < best:
                best = d
            continue
        for i in range(len(seg) - 1):
            d = point_to_segment_distance_m(
                lon,
                lat,
                seg[i][0],
                seg[i][1],
                seg[i + 1][0],
                seg[i + 1][1],
            )
            if d < best:
                best = d
    return best


def compute_infrastructure_proximity_screening(
    corridors: Sequence[CorridorPolyline],
    hotspots: Sequence[HotspotFeatureSummary],
    *,
    buffer_thresholds_m: Sequence[float] = (250.0, 500.0, 1000.0),
) -> dict[str, Any]:
    """Screen spatial proximity between verified B0 hotspots and rail/metro corridors (`REC-6.2`).

    Returns per-hotspot nearest-corridor distances, per-corridor buffer counts at each threshold
    in `buffer_thresholds_m`, and explicit non-causation caveats.
    """
    if not corridors:
        raise MappingError("At least one CorridorPolyline is required for proximity screening.")
    if not hotspots:
        raise MappingError(
            "At least one HotspotFeatureSummary is required for proximity screening."
        )
    thresholds = sorted(float(t) for t in buffer_thresholds_m)
    if not thresholds or any(not math.isfinite(t) or t <= 0.0 for t in thresholds):
        raise MappingError("buffer_thresholds_m must contain finite positive distances in meters.")

    valid_corridors = [c for c in corridors if any(len(seg) >= 1 for seg in c.segments_lonlat)]
    if not valid_corridors:
        raise MappingError("All provided corridors contain empty coordinate geometries.")

    max_threshold = thresholds[-1]
    corridor_nearby: dict[str, list[dict[str, Any]]] = {c.corridor_id: [] for c in valid_corridors}
    hotspot_records: list[dict[str, Any]] = []

    for hs in hotspots:
        pts_to_test: list[tuple[float, float]] = [hs.centroid_lonlat]
        if hs.boundary_lonlat:
            pts_to_test.extend(hs.boundary_lonlat)

        best_cid = ""
        best_cname = ""
        best_ctype = ""
        best_edge_m = math.inf
        best_centroid_m = math.inf

        for c in valid_corridors:
            cent_m = min_distance_point_to_corridor_m(
                hs.centroid_lonlat[0], hs.centroid_lonlat[1], c
            )
            edge_m = cent_m
            for b_lon, b_lat in hs.boundary_lonlat:
                d = min_distance_point_to_corridor_m(b_lon, b_lat, c)
                if d < edge_m:
                    edge_m = d

            if edge_m < best_edge_m:
                best_edge_m = edge_m
                best_centroid_m = cent_m
                best_cid = c.corridor_id
                best_cname = c.name
                best_ctype = c.corridor_type

            if edge_m <= max_threshold:
                corridor_nearby[c.corridor_id].append(
                    {
                        "hotspot_id": hs.hotspot_id,
                        "class": hs.class_name,
                        "distance_m": round(edge_m, 1),
                        "median_vel_mmyr": round(float(hs.median_vel_mmyr), 2),
                        "peak_vel_mmyr": round(float(hs.peak_vel_mmyr), 2),
                    }
                )

        hotspot_records.append(
            {
                "hotspot_id": hs.hotspot_id,
                "class": hs.class_name,
                "median_vel_mmyr": round(float(hs.median_vel_mmyr), 2),
                "peak_vel_mmyr": round(float(hs.peak_vel_mmyr), 2),
                "area_km2": round(float(hs.area_km2), 4),
                "nearest_corridor_id": best_cid,
                "nearest_corridor_name": best_cname,
                "nearest_corridor_type": best_ctype,
                "nearest_edge_distance_m": round(best_edge_m, 1),
                "centroid_distance_m": round(best_centroid_m, 1),
                "within_thresholds_m": {str(int(t)): bool(best_edge_m <= t) for t in thresholds},
            }
        )

    hotspot_records.sort(key=lambda r: (r["nearest_edge_distance_m"], r["hotspot_id"]))

    corridor_records: list[dict[str, Any]] = []
    for c in valid_corridors:
        hits = sorted(corridor_nearby[c.corridor_id], key=lambda h: h["distance_m"])
        sub_counts = {
            str(int(t)): sum(1 for h in hits if h["distance_m"] <= t and "subsidence" in h["class"])
            for t in thresholds
        }
        up_counts = {
            str(int(t)): sum(1 for h in hits if h["distance_m"] <= t and "uplift" in h["class"])
            for t in thresholds
        }
        # Compute nearest distance across all hotspots for this corridor
        global_min_m = min(
            (
                min(
                    (
                        min_distance_point_to_corridor_m(pt[0], pt[1], c)
                        for pt in ([hs.centroid_lonlat] + list(hs.boundary_lonlat))
                    ),
                    default=math.inf,
                )
                for hs in hotspots
            ),
            default=math.inf,
        )
        corridor_records.append(
            {
                "corridor_id": c.corridor_id,
                "name": c.name,
                "corridor_type": c.corridor_type,
                "network": c.network,
                "length_km": round(polyline_length_km(c.segments_lonlat), 2),
                "min_hotspot_distance_m": round(global_min_m, 1)
                if math.isfinite(global_min_m)
                else None,
                "subsidence_hotspots_within_m": sub_counts,
                "uplift_hotspots_within_m": up_counts,
                "nearby_hotspots": hits,
            }
        )

    corridor_records.sort(
        key=lambda r: (
            r["min_hotspot_distance_m"] if r["min_hotspot_distance_m"] is not None else 1e9,
            r["name"],
        )
    )

    summary_counts = {
        str(int(t)): {
            "total_hotspots": sum(1 for h in hotspot_records if h["nearest_edge_distance_m"] <= t),
            "subsidence_los": sum(
                1
                for h in hotspot_records
                if h["nearest_edge_distance_m"] <= t and "subsidence" in h["class"]
            ),
            "uplift_los": sum(
                1
                for h in hotspot_records
                if h["nearest_edge_distance_m"] <= t and "uplift" in h["class"]
            ),
        }
        for t in thresholds
    }

    return {
        "overlay_type": "X2_INFRA_PROXIMITY",
        "thresholds_m": thresholds,
        "corridor_count": len(corridor_records),
        "hotspot_count": len(hotspot_records),
        "summary_counts_by_threshold_m": summary_counts,
        "corridors": corridor_records,
        "hotspots": hotspot_records,
        "caveat": INFRA_PROXIMITY_CAVEAT,
    }


def _classify_delhi_season(month: int) -> str:
    if month in (6, 7, 8, 9):
        return "monsoon_jjas"
    if month in (10, 11):
        return "post_monsoon_on"
    if month in (12, 1, 2):
        return "winter_djf"
    return "pre_monsoon_mam"


def aggregate_hydromet_context(
    dates: Sequence[str],
    precip_mm: Sequence[float | None],
    epoch_dates: Sequence[str],
    cumulative_los_mm: Sequence[float] | None = None,
    *,
    reference_well_summary: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Align daily precipitation (Open-Meteo/ERA5) with Sentinel-1 acquisition epochs (`REC-6.2`)."""
    if not dates or len(dates) != len(precip_mm):
        raise MappingError("dates and precip_mm must be non-empty sequences of equal length.")
    if not epoch_dates:
        raise MappingError("epoch_dates must contain at least one YYYY-MM-DD acquisition date.")
    if cumulative_los_mm is not None and len(cumulative_los_mm) != len(epoch_dates):
        raise MappingError("cumulative_los_mm length must match epoch_dates.")

    daily_records: list[tuple[str, float]] = []
    for d_str, p_val in zip(dates, precip_mm):
        if p_val is None:
            val = 0.0
        else:
            val = float(p_val)
            if not math.isfinite(val) or val < 0.0:
                raise MappingError(f"Invalid precipitation value {p_val!r} on {d_str}.")
        daily_records.append((str(d_str), val))

    daily_records.sort(key=lambda item: item[0])

    # Monthly and seasonal aggregations
    monthly_map: dict[str, dict[str, Any]] = {}
    seasonal_map: dict[str, dict[str, Any]] = {}
    for d_str, val in daily_records:
        ym = d_str[:7]
        year = int(d_str[:4])
        month = int(d_str[5:7])
        m_rec = monthly_map.setdefault(
            ym,
            {
                "month": ym,
                "total_precip_mm": 0.0,
                "rainy_days_ge_1mm": 0,
                "max_daily_mm": 0.0,
            },
        )
        m_rec["total_precip_mm"] += val
        if val >= 1.0:
            m_rec["rainy_days_ge_1mm"] += 1
        if val > m_rec["max_daily_mm"]:
            m_rec["max_daily_mm"] = val

        season = _classify_delhi_season(month)
        s_key = f"{year}_{season}"
        s_rec = seasonal_map.setdefault(
            s_key,
            {
                "year": year,
                "season": season,
                "total_precip_mm": 0.0,
                "days": 0,
                "rainy_days_ge_1mm": 0,
            },
        )
        s_rec["total_precip_mm"] += val
        s_rec["days"] += 1
        if val >= 1.0:
            s_rec["rainy_days_ge_1mm"] += 1

    monthly_series = [
        {
            "month": rec["month"],
            "total_precip_mm": round(rec["total_precip_mm"], 2),
            "rainy_days_ge_1mm": rec["rainy_days_ge_1mm"],
            "max_daily_mm": round(rec["max_daily_mm"], 2),
        }
        for _, rec in sorted(monthly_map.items())
    ]

    seasonal_summary = [
        {
            "year": rec["year"],
            "season": rec["season"],
            "total_precip_mm": round(rec["total_precip_mm"], 2),
            "days": rec["days"],
            "rainy_days_ge_1mm": rec["rainy_days_ge_1mm"],
        }
        for _, rec in sorted(seasonal_map.items())
    ]

    # Epoch-aligned cumulative precipitation
    sorted_epochs = [str(e) for e in epoch_dates]
    epoch_alignment: list[dict[str, Any]] = []
    running_cum = 0.0
    prev_epoch: str | None = None
    for idx, ep in enumerate(sorted_epochs):
        if idx == 0:
            interval_sum = sum(v for d, v in daily_records if d == ep)
        else:
            interval_sum = sum(v for d, v in daily_records if prev_epoch < d <= ep)
        running_cum += interval_sum
        row: dict[str, Any] = {
            "epoch_index": idx,
            "date": ep,
            "interval_precip_mm": round(interval_sum, 2),
            "cumulative_precip_since_first_epoch_mm": round(running_cum, 2),
        }
        if cumulative_los_mm is not None:
            row["cumulative_los_mm"] = round(float(cumulative_los_mm[idx]), 2)
        epoch_alignment.append(row)
        prev_epoch = ep

    total_precip = float(np.sum([v for _, v in daily_records]))
    return {
        "overlay_type": "X2_HYDROMET_CONTEXT",
        "start_date": daily_records[0][0],
        "end_date": daily_records[-1][0],
        "day_count": len(daily_records),
        "total_precip_mm": round(total_precip, 2),
        "epoch_count": len(epoch_alignment),
        "monthly": monthly_series,
        "seasonal": seasonal_summary,
        "epoch_aligned": epoch_alignment,
        "reference_well_summary": dict(reference_well_summary)
        if reference_well_summary is not None
        else None,
        "caveat": HYDROMET_CONTEXT_CAVEAT,
    }
