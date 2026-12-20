"""WGS84 GeoJSON validation and pure-Python northern WGS84 UTM transforms.

Matches the pixel-is-area northern UTM contract used by MOD-09 and the frontend
spatial analyzer without requiring compiled GDAL/pyproj in minimal CPU envs.
"""

from __future__ import annotations

import math
from typing import Any

WGS84_A = 6378137.0
WGS84_F = 1.0 / 298.257223563
WGS84_E2 = 2.0 * WGS84_F - WGS84_F * WGS84_F
WGS84_EP2 = WGS84_E2 / (1.0 - WGS84_E2)
UTM_K0 = 0.9996
UTM43_LON0_RAD = math.radians(75.0)
EARTH_RADIUS_M = 6371008.8  # Turf mean radius for map area and distance only.
MAX_RING_COORDS = 1500


class GeoJsonValidationError(ValueError):
    """Raised when caller geometry fails WGS84 or topological rules."""


def latlon_to_utm43n(lat_deg: float, lon_deg: float) -> tuple[float, float]:
    return latlon_to_utm(lat_deg, lon_deg, 32643)


def latlon_to_utm(lat_deg: float, lon_deg: float, epsg: int) -> tuple[float, float]:
    """WGS84 to the release's northern UTM zone (metres)."""
    if not 32601 <= epsg <= 32660:
        raise ValueError("Expected northern UTM")
    lon0 = math.radians(6 * (epsg - 32600) - 183)
    lat = math.radians(lat_deg)
    lon = math.radians(lon_deg)
    sin_lat = math.sin(lat)
    cos_lat = math.cos(lat)
    tan_lat = math.tan(lat)

    n_val = WGS84_A / math.sqrt(1.0 - WGS84_E2 * sin_lat * sin_lat)
    t_val = tan_lat * tan_lat
    c_val = WGS84_EP2 * cos_lat * cos_lat
    a_val = cos_lat * (lon - lon0)

    e2 = WGS84_E2
    e4 = e2 * e2
    e6 = e4 * e2
    m_val = WGS84_A * (
        (1.0 - e2 / 4.0 - 3.0 * e4 / 64.0 - 5.0 * e6 / 256.0) * lat
        - (3.0 * e2 / 8.0 + 3.0 * e4 / 32.0 + 45.0 * e6 / 1024.0) * math.sin(2.0 * lat)
        + (15.0 * e4 / 256.0 + 45.0 * e6 / 1024.0) * math.sin(4.0 * lat)
        - (35.0 * e6 / 3072.0) * math.sin(6.0 * lat)
    )

    a2 = a_val * a_val
    a3 = a2 * a_val
    a4 = a2 * a2
    a5 = a4 * a_val
    a6 = a4 * a2

    easting = 500000.0 + UTM_K0 * n_val * (
        a_val
        + (1.0 - t_val + c_val) * a3 / 6.0
        + (5.0 - 18.0 * t_val + t_val * t_val + 72.0 * c_val - 58.0 * WGS84_EP2) * a5 / 120.0
    )
    northing = UTM_K0 * (
        m_val
        + n_val
        * tan_lat
        * (
            a2 / 2.0
            + (5.0 - t_val + 9.0 * c_val + 4.0 * c_val * c_val) * a4 / 24.0
            + (61.0 - 58.0 * t_val + t_val * t_val + 600.0 * c_val - 330.0 * WGS84_EP2) * a6 / 720.0
        )
    )
    return easting, northing


def utm43n_to_latlon(easting: float, northing: float) -> tuple[float, float]:
    """Inverse EPSG:32643 Easting/Northing (m) back to WGS84 (lat, lon) degrees."""
    e1 = (1.0 - math.sqrt(1.0 - WGS84_E2)) / (1.0 + math.sqrt(1.0 - WGS84_E2))
    m_val = northing / UTM_K0
    e2 = WGS84_E2
    e4 = e2 * e2
    e6 = e4 * e2
    mu = m_val / (WGS84_A * (1.0 - e2 / 4.0 - 3.0 * e4 / 64.0 - 5.0 * e6 / 256.0))

    phi1 = (
        mu
        + (3.0 * e1 / 2.0 - 27.0 * (e1**3) / 32.0) * math.sin(2.0 * mu)
        + (21.0 * (e1**2) / 16.0 - 55.0 * (e1**4) / 32.0) * math.sin(4.0 * mu)
        + (151.0 * (e1**3) / 96.0) * math.sin(6.0 * mu)
        + (1097.0 * (e1**4) / 512.0) * math.sin(8.0 * mu)
    )

    sin_phi1 = math.sin(phi1)
    cos_phi1 = math.cos(phi1)
    tan_phi1 = math.tan(phi1)
    n1 = WGS84_A / math.sqrt(1.0 - WGS84_E2 * sin_phi1 * sin_phi1)
    t1 = tan_phi1 * tan_phi1
    c1 = WGS84_EP2 * cos_phi1 * cos_phi1
    r1 = WGS84_A * (1.0 - WGS84_E2) / ((1.0 - WGS84_E2 * sin_phi1 * sin_phi1) ** 1.5)
    d_val = (easting - 500000.0) / (n1 * UTM_K0)

    d2 = d_val * d_val
    d3 = d2 * d_val
    d4 = d2 * d2
    d5 = d4 * d_val
    d6 = d4 * d2

    lat = phi1 - (n1 * tan_phi1 / r1) * (
        d2 / 2.0
        - (5.0 + 3.0 * t1 + 10.0 * c1 - 4.0 * c1 * c1 - 9.0 * WGS84_EP2) * d4 / 24.0
        + (61.0 + 90.0 * t1 + 298.0 * c1 + 45.0 * t1 * t1 - 252.0 * WGS84_EP2 - 3.0 * c1 * c1)
        * d6
        / 720.0
    )
    lon = (
        UTM43_LON0_RAD
        + (
            d_val
            - (1.0 + 2.0 * t1 + c1) * d3 / 6.0
            + (5.0 - 2.0 * c1 + 28.0 * t1 - 3.0 * c1 * c1 + 8.0 * WGS84_EP2 + 24.0 * t1 * t1)
            * d5
            / 120.0
        )
        / cos_phi1
    )
    return math.degrees(lat), math.degrees(lon)


def _is_valid_coord(coord: Any) -> bool:
    if not isinstance(coord, (list, tuple)) or len(coord) != 2:
        return False
    lon, lat = coord
    if type(lon) not in (int, float) or type(lat) not in (int, float):
        return False
    if not (math.isfinite(lon) and math.isfinite(lat)):
        return False
    return abs(lon) <= 180.0 and abs(lat) <= 85.0


def _ring_area_m2(ring: list[list[float]]) -> float:
    if len(ring) < 4:
        return 0.0
    total = 0.0
    for i in range(len(ring) - 1):
        lon1, lat1 = math.radians(ring[i][0]), math.radians(ring[i][1])
        lon2, lat2 = math.radians(ring[i + 1][0]), math.radians(ring[i + 1][1])
        total += (lon2 - lon1) * (2.0 + math.sin(lat1) + math.sin(lat2))
    return abs(total * EARTH_RADIUS_M * EARTH_RADIUS_M / 2.0)


def polygon_area_m2(rings: list[list[list[float]]]) -> float:
    """Spherical polygon area in square metres minus interior holes."""
    if not rings:
        return 0.0
    outer = _ring_area_m2(rings[0])
    holes = sum(_ring_area_m2(hole) for hole in rings[1:])
    return max(0.0, outer - holes)


def _haversine_km(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2.0) ** 2
    return (2.0 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(a)))) / 1000.0


def polygon_perimeter_km(ring: list[list[float]]) -> float:
    return sum(
        _haversine_km(ring[i][0], ring[i][1], ring[i + 1][0], ring[i + 1][1])
        for i in range(len(ring) - 1)
    )


def _ccw(ax: float, ay: float, bx: float, by: float, cx: float, cy: float) -> float:
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)


def _on_segment(ax: float, ay: float, bx: float, by: float, px: float, py: float) -> bool:
    return min(ax, bx) - 1e-12 <= px <= max(ax, bx) + 1e-12 and (
        min(ay, by) - 1e-12 <= py <= max(ay, by) + 1e-12
    )


def _segments_intersect(
    a1: tuple[float, float],
    a2: tuple[float, float],
    b1: tuple[float, float],
    b2: tuple[float, float],
) -> bool:
    d1 = _ccw(b1[0], b1[1], b2[0], b2[1], a1[0], a1[1])
    d2 = _ccw(b1[0], b1[1], b2[0], b2[1], a2[0], a2[1])
    d3 = _ccw(a1[0], a1[1], a2[0], a2[1], b1[0], b1[1])
    d4 = _ccw(a1[0], a1[1], a2[0], a2[1], b2[0], b2[1])
    if ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and (
        (d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0)
    ):
        return True
    if abs(d1) < 1e-12 and _on_segment(b1[0], b1[1], b2[0], b2[1], a1[0], a1[1]):
        return True
    if abs(d2) < 1e-12 and _on_segment(b1[0], b1[1], b2[0], b2[1], a2[0], a2[1]):
        return True
    if abs(d3) < 1e-12 and _on_segment(a1[0], a1[1], a2[0], a2[1], b1[0], b1[1]):
        return True
    if abs(d4) < 1e-12 and _on_segment(a1[0], a1[1], a2[0], a2[1], b2[0], b2[1]):
        return True
    return False


def point_in_ring(x: float, y: float, ring: list[tuple[float, float]]) -> bool:
    """Half-open scanline point-in-polygon check."""
    inside = False
    for i in range(len(ring) - 1):
        x1, y1 = ring[i]
        x2, y2 = ring[i + 1]
        if (y1 > y) != (y2 > y):
            x_int = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < x_int:
                inside = not inside
    return inside


def _validate_ring(raw_ring: Any, ring_index: int) -> list[list[float]]:
    if not isinstance(raw_ring, list) or len(raw_ring) < 4:
        raise GeoJsonValidationError(
            f"Polygon ring {ring_index} must be a closed ring of at least 4 coordinates."
        )
    ring: list[list[float]] = []
    for pt in raw_ring:
        if not _is_valid_coord(pt):
            raise GeoJsonValidationError(
                "Coordinates must be WGS84 [longitude, latitude] with finite |lat| <= 85, |lon| <= 180."
            )
        ring.append([float(pt[0]), float(pt[1])])
    if ring[0] != ring[-1]:
        raise GeoJsonValidationError(
            f"Polygon ring {ring_index} must close cleanly (first == last)."
        )

    n_seg = len(ring) - 1
    # Reject self-intersections between non-adjacent ring edges before area check
    for i in range(n_seg):
        a1 = (ring[i][0], ring[i][1])
        a2 = (ring[i + 1][0], ring[i + 1][1])
        for j in range(i + 2, n_seg):
            if i == 0 and j == n_seg - 1:
                continue
            b1 = (ring[j][0], ring[j][1])
            b2 = (ring[j + 1][0], ring[j + 1][1])
            if _segments_intersect(a1, a2, b1, b2):
                raise GeoJsonValidationError(
                    f"Polygon ring {ring_index} has a self-intersecting boundary."
                )

    if _ring_area_m2(ring) <= 0.0:
        raise GeoJsonValidationError(f"Polygon ring {ring_index} has zero area.")
    return ring


def validate_geojson_geometry(raw: Any) -> dict[str, Any]:
    """Validate WGS84 Point/Polygon/Feature/single-FeatureCollection and return clean Geometry."""
    if not isinstance(raw, dict) or "crs" in raw:
        raise GeoJsonValidationError("Provide a WGS84 GeoJSON Point or Polygon without 'crs'.")

    kind = raw.get("type")
    if kind == "FeatureCollection":
        features = raw.get("features")
        if not isinstance(features, list) or len(features) != 1:
            raise GeoJsonValidationError("FeatureCollection must contain exactly one Feature.")
        return validate_geojson_geometry(features[0])

    if kind == "Feature":
        if isinstance(raw.get("properties"), dict) and "crs" in raw["properties"]:
            raise GeoJsonValidationError("Alternative CRS declarations are not permitted.")
        return validate_geojson_geometry(raw.get("geometry"))

    if kind == "Point":
        coords = raw.get("coordinates")
        if not _is_valid_coord(coords):
            raise GeoJsonValidationError(
                "Point requires finite WGS84 [longitude, latitude] with |lat| <= 85, |lon| <= 180."
            )
        return {"type": "Point", "coordinates": [float(coords[0]), float(coords[1])]}

    if kind == "Polygon":
        raw_rings = raw.get("coordinates")
        if not isinstance(raw_rings, list) or not raw_rings:
            raise GeoJsonValidationError("Polygon requires at least one coordinate ring.")
        total_vertices = sum(len(r) for r in raw_rings if isinstance(r, list))
        if total_vertices > MAX_RING_COORDS:
            raise GeoJsonValidationError(
                f"Polygon exceeds maximum supported vertex count ({MAX_RING_COORDS})."
            )
        rings = [_validate_ring(r, idx) for idx, r in enumerate(raw_rings)]
        outer_pts = [(p[0], p[1]) for p in rings[0]]
        for hole in rings[1:]:
            if not point_in_ring(hole[0][0], hole[0][1], outer_pts):
                raise GeoJsonValidationError(
                    "Polygon interior holes must lie within the outer ring."
                )
        for i, ring in enumerate(rings):
            for j, previous in enumerate(rings[:i]):
                if j and (point_in_ring(*ring[0], previous) or point_in_ring(*previous[0], ring)):
                    raise GeoJsonValidationError("Polygon holes must not be nested.")
                if any(
                    _segments_intersect(a, b, c, d)
                    for a, b in zip(ring, ring[1:])
                    for c, d in zip(previous, previous[1:])
                ):
                    raise GeoJsonValidationError("Polygon rings cannot cross or touch.")
        return {"type": "Polygon", "coordinates": rings}

    raise GeoJsonValidationError("Unsupported geometry type; expected WGS84 Point or Polygon.")
