"""CGWB NWDP CSV parser, spike screening, coordinate deduplication, and head-trend estimation.

Parses official Central Ground Water Board (CGWB) manual quarterly and 6-hourly
telemetry CSV exports from the NWIC National Water Data Portal (`nwdp.nwic.gov.in`)
and converts them into spatially deduplicated linear depth trends (`m bgl / yr`)
ready for `MOD-08` `check_cgwb_correlation()` and `MOD-09` `X2` overlays.
"""

from __future__ import annotations

import csv
import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Literal, Sequence

import numpy as np

from dhara_drishti.evaluation.align import HAS_PYPROJ, Transformer, validate_utm_epsg

_DATETIME_FORMATS: tuple[str, ...] = (
    "%d-%m-%Y %H:%M",
    "%d-%m-%Y %H:%M:%S",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d",
)


@dataclass(frozen=True)
class CGWBRawRecord:
    """Single validated groundwater depth observation from an NWDP CGWB CSV."""

    station_name: str
    district: str
    latitude: float
    longitude: float
    obs_date: date
    depth_mbgl: float
    source_mode: Literal["manual_quarterly", "telemetry_6hourly"]


@dataclass(frozen=True)
class CGWBWellTrend:
    """Aggregated linear groundwater depth trend (`m bgl / yr`) at one CGWB station."""

    station_id: str
    district: str
    latitude: float
    longitude: float
    utm_x: float
    utm_y: float
    trend_mbgl_per_yr: float
    trend_se_mbgl_per_yr: float
    mean_depth_mbgl: float
    n_raw_obs: int
    n_aggregated_epochs: int
    outliers_removed: int
    span_years: float
    observation_span: str
    source_mode: str
    source: str = "NWIC NWDP / CGWB"

    def to_mapping_well_dict(self) -> dict[str, Any]:
        """Return dict matching `MOD-09` `CGWBWellObservation` schema for X2 overlays."""
        return {
            "station_id": self.station_id,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "trend_mbgl_per_yr": self.trend_mbgl_per_yr,
            "mean_depth_mbgl": self.mean_depth_mbgl,
            "observation_span": self.observation_span,
            "source": self.source,
        }


def _coerce_date(value: date | str | None) -> date | None:
    if value is None or isinstance(value, date):
        return value
    return date.fromisoformat(str(value).strip())


def _parse_cgwb_date(raw: str | None) -> date | None:
    text = (raw or "").strip()
    if not text:
        return None
    for fmt in _DATETIME_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def _detect_level_column(
    fieldnames: Sequence[str] | None,
) -> tuple[str, Literal["manual_quarterly", "telemetry_6hourly"]]:
    if not fieldnames:
        raise ValueError("CGWB CSV header missing.")
    for col in fieldnames:
        low = col.lower()
        if "groundwater level" in low or "water level" in low:
            mode: Literal["manual_quarterly", "telemetry_6hourly"] = (
                "telemetry_6hourly" if "telemetry" in low else "manual_quarterly"
            )
            return col, mode
    raise ValueError(f"Could not find groundwater level column in {list(fieldnames)!r}.")


def _project_wgs84_to_utm(lat_deg: float, lon_deg: float, utm_epsg: int) -> tuple[float, float]:
    epsg = validate_utm_epsg(utm_epsg)
    if HAS_PYPROJ and Transformer is not None:
        transformer = Transformer.from_crs("EPSG:4326", f"EPSG:{epsg}", always_xy=True)
        easting, northing = transformer.transform(float(lon_deg), float(lat_deg))
        return (float(easting), float(northing))

    is_north = 32601 <= epsg <= 32660
    is_south = 32701 <= epsg <= 32760
    if not (is_north or is_south):
        raise ValueError(f"Pure-Python fallback requires WGS84 UTM EPSG (326xx/327xx); got {epsg}.")
    zone = epsg % 100
    lon0 = math.radians((zone - 1) * 6.0 - 180.0 + 3.0)
    phi = math.radians(float(lat_deg))
    lam = math.radians(float(lon_deg))

    a = 6378137.0
    f = 1.0 / 298.257223563
    e2 = f * (2.0 - f)
    ep2 = e2 / (1.0 - e2)
    k0 = 0.9996
    sin_phi, cos_phi, tan_phi = math.sin(phi), math.cos(phi), math.tan(phi)
    n_val = a / math.sqrt(1.0 - e2 * sin_phi * sin_phi)
    t_val = tan_phi * tan_phi
    c_val = ep2 * cos_phi * cos_phi
    a_val = cos_phi * (lam - lon0)
    e4, e6 = e2 * e2, (e2 * e2) * e2
    m_val = a * (
        (1.0 - e2 / 4.0 - 3.0 * e4 / 64.0 - 5.0 * e6 / 256.0) * phi
        - (3.0 * e2 / 8.0 + 3.0 * e4 / 32.0 + 45.0 * e6 / 1024.0) * math.sin(2.0 * phi)
        + (15.0 * e4 / 256.0 + 45.0 * e6 / 1024.0) * math.sin(4.0 * phi)
        - (35.0 * e6 / 3072.0) * math.sin(6.0 * phi)
    )
    easting = 500000.0 + k0 * n_val * (
        a_val
        + (1.0 - t_val + c_val) * (a_val**3) / 6.0
        + (5.0 - 18.0 * t_val + t_val * t_val + 72.0 * c_val - 58.0 * ep2) * (a_val**5) / 120.0
    )
    northing = (0.0 if is_north else 10000000.0) + k0 * (
        m_val
        + n_val
        * tan_phi
        * (
            0.5 * a_val * a_val
            + (5.0 - t_val + 9.0 * c_val + 4.0 * c_val * c_val) * (a_val**4) / 24.0
            + (61.0 - 58.0 * t_val + t_val * t_val + 600.0 * c_val - 330.0 * ep2)
            * (a_val**6)
            / 720.0
        )
    )
    return (float(easting), float(northing))


def parse_cgwb_nwdp_csv(
    paths: Path | str | Sequence[Path | str],
    *,
    bbox_wsen: tuple[float, float, float, float] | None = None,
    start_date: date | str | None = None,
    end_date: date | str | None = None,
) -> list[CGWBRawRecord]:
    """Parse one or more NWDP CGWB CSV files with optional spatial and date bounds."""
    path_list = [Path(paths)] if isinstance(paths, (Path, str)) else [Path(item) for item in paths]
    start_dt = _coerce_date(start_date)
    end_dt = _coerce_date(end_date)
    records: list[CGWBRawRecord] = []
    for path in path_list:
        if not path.is_file():
            raise FileNotFoundError(f"CGWB CSV file not found: {path}")
        with path.open("r", encoding="utf-8", errors="replace", newline="") as fh:
            reader = csv.DictReader(fh)
            val_col, mode = _detect_level_column(reader.fieldnames)
            for row in reader:
                station = (row.get("Station") or "").strip()
                if not station:
                    continue
                try:
                    lat = float(row.get("Latitude") or "")
                    lon = float(row.get("Longitude") or "")
                    depth = float(row.get(val_col) or "")
                except ValueError:
                    continue
                if not (math.isfinite(lat) and math.isfinite(lon) and math.isfinite(depth)):
                    continue
                if bbox_wsen is not None:
                    w, s, e, n = bbox_wsen
                    if not (s <= lat <= n and w <= lon <= e):
                        continue
                obs_dt = _parse_cgwb_date(row.get("Data Acquisition Time"))
                if obs_dt is None:
                    continue
                if start_dt is not None and obs_dt < start_dt:
                    continue
                if end_dt is not None and obs_dt > end_dt:
                    continue
                records.append(
                    CGWBRawRecord(
                        station_name=station,
                        district=(row.get("District") or "").strip(),
                        latitude=lat,
                        longitude=lon,
                        obs_date=obs_dt,
                        depth_mbgl=depth,
                        source_mode=mode,
                    )
                )
    return records


def _normalize_telemetry_sign(observations: Sequence[CGWBRawRecord]) -> list[CGWBRawRecord]:
    """Convert negative `-depth_bgl` NWDP telemetry series to positive downward `m bgl`."""
    tel_vals = [obs.depth_mbgl for obs in observations if obs.source_mode == "telemetry_6hourly"]
    if not tel_vals or float(np.median(np.asarray(tel_vals, dtype=np.float64))) >= 0.0:
        return list(observations)
    normalized: list[CGWBRawRecord] = []
    for obs in observations:
        if obs.source_mode == "telemetry_6hourly":
            normalized.append(
                CGWBRawRecord(
                    station_name=obs.station_name,
                    district=obs.district,
                    latitude=obs.latitude,
                    longitude=obs.longitude,
                    obs_date=obs.obs_date,
                    depth_mbgl=-obs.depth_mbgl,
                    source_mode=obs.source_mode,
                )
            )
        else:
            normalized.append(obs)
    return normalized


def _screen_mad_spikes(
    observations: Sequence[CGWBRawRecord],
    mad_z_thresh: float | None,
) -> tuple[list[CGWBRawRecord], int]:
    """Reject severe transient sensor spikes using robust MAD deviations."""
    if mad_z_thresh is None or len(observations) < 4:
        return list(observations), 0
    vals = np.asarray([obs.depth_mbgl for obs in observations], dtype=np.float64)
    med = float(np.median(vals))
    abs_dev = np.abs(vals - med)
    mad = float(np.median(abs_dev))
    scale = mad / 0.67448975
    if scale <= 1e-6:
        # Degenerate flat series: use IQR/std fallback only if clear multi-meter step spikes appear
        q75, q25 = float(np.percentile(vals, 75.0)), float(np.percentile(vals, 25.0))
        scale = max((q75 - q25) / 1.349, 0.5)
    keep = [
        obs for obs, dev in zip(observations, abs_dev, strict=True) if dev <= mad_z_thresh * scale
    ]
    removed = len(observations) - len(keep)
    return keep, removed


def _aggregate_records(
    observations: Sequence[CGWBRawRecord],
    cadence: Literal["monthly", "daily", "raw"],
) -> list[tuple[date, float]]:
    if cadence == "raw":
        return sorted(((obs.obs_date, obs.depth_mbgl) for obs in observations), key=lambda x: x[0])

    buckets: dict[date, list[float]] = defaultdict(list)
    for obs in observations:
        if cadence == "monthly":
            key_dt = date(obs.obs_date.year, obs.obs_date.month, 15)
        else:
            key_dt = obs.obs_date
        buckets[key_dt].append(obs.depth_mbgl)

    return sorted(
        ((dt, float(np.median(vals))) for dt, vals in buckets.items()), key=lambda x: x[0]
    )


def estimate_cgwb_head_trends(
    records: Sequence[CGWBRawRecord],
    *,
    utm_epsg: int,
    min_epochs: int = 3,
    min_span_years: float = 0.5,
    aggregate_cadence: Literal["monthly", "daily", "raw"] = "monthly",
    deduplicate_coords_4dp: bool = True,
    outlier_mad_z: float | None = 4.5,
) -> list[CGWBWellTrend]:
    """Estimate linear groundwater depth trends (`m bgl / yr`) with spike and duplicate guards.

    Positive trend indicates falling water table (increasing depth below ground level).
    """
    validate_utm_epsg(utm_epsg)
    by_station: dict[str, list[CGWBRawRecord]] = defaultdict(list)
    for rec in records:
        by_station[rec.station_name].append(rec)

    trends: list[CGWBWellTrend] = []
    for station_id, raw_obs in sorted(by_station.items()):
        norm_obs = _normalize_telemetry_sign(raw_obs)
        screened, removed = _screen_mad_spikes(norm_obs, outlier_mad_z)
        aggregated = _aggregate_records(screened, aggregate_cadence)
        if len(aggregated) < min_epochs:
            continue
        dates = [pt[0] for pt in aggregated]
        span_years = (max(dates) - min(dates)).days / 365.25
        if span_years < min_span_years:
            continue

        t_years = np.asarray([(d - dates[0]).days / 365.25 for d in dates], dtype=np.float64)
        depths = np.asarray([pt[1] for pt in aggregated], dtype=np.float64)
        t_mean = float(np.mean(t_years))
        y_mean = float(np.mean(depths))
        dt = t_years - t_mean
        sxx = float(np.sum(dt * dt))
        if sxx <= 0.0:
            continue
        slope = float(np.sum(dt * (depths - y_mean)) / sxx)
        resid = (depths - y_mean) - slope * dt
        dof = max(1, len(aggregated) - 2)
        se_slope = math.sqrt(max(0.0, float(np.sum(resid * resid)) / (dof * sxx)))

        lat = raw_obs[0].latitude
        lon = raw_obs[0].longitude
        ux, uy = _project_wgs84_to_utm(lat, lon, utm_epsg)
        modes = {obs.source_mode for obs in raw_obs}
        mode_str = "combined" if len(modes) > 1 else next(iter(modes))

        trends.append(
            CGWBWellTrend(
                station_id=station_id,
                district=raw_obs[0].district,
                latitude=lat,
                longitude=lon,
                utm_x=ux,
                utm_y=uy,
                trend_mbgl_per_yr=slope,
                trend_se_mbgl_per_yr=se_slope,
                mean_depth_mbgl=y_mean,
                n_raw_obs=len(raw_obs),
                n_aggregated_epochs=len(aggregated),
                outliers_removed=removed,
                span_years=span_years,
                observation_span=f"{min(dates).isoformat()}..{max(dates).isoformat()}",
                source_mode=mode_str,
            )
        )

    if not deduplicate_coords_4dp:
        return trends

    best_by_cluster: dict[str, CGWBWellTrend] = {}
    for tr in trends:
        cluster = f"{tr.latitude:.4f},{tr.longitude:.4f}"
        prev = best_by_cluster.get(cluster)
        if prev is None or (tr.n_aggregated_epochs, tr.span_years, tr.n_raw_obs) > (
            prev.n_aggregated_epochs,
            prev.span_years,
            prev.n_raw_obs,
        ):
            best_by_cluster[cluster] = tr
    return sorted(best_by_cluster.values(), key=lambda t: t.station_id)


def build_cgwb_correlation_inputs(
    trends: Sequence[CGWBWellTrend],
) -> tuple[dict[str, tuple[float, float]], dict[str, float]]:
    """Build `(well_utm_xy, well_head_trend_mbgl_yr)` dicts for `check_cgwb_correlation()`."""
    xy = {t.station_id: (t.utm_x, t.utm_y) for t in trends}
    slopes = {t.station_id: t.trend_mbgl_per_yr for t in trends}
    return xy, slopes
