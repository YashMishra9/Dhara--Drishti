"""Build verified static REC-6.2 X2 infrastructure proximity and hydromet context assets.

Reads (or fetches via --fetch) open OpenStreetMap transit/rail corridor geometries from
QLever OSM Planet (ODbL-1.0) and daily precipitation from Open-Meteo / Copernicus ERA5
(CC-BY-4.0) for 2021-01-01..2022-12-31 over Delhi NCR, runs MOD-09 pure-Python proximity
and hydrological alignment helpers against the verified B0 hotspots, 61-epoch timeseries,
and 15 CGWB wells, and writes lightweight static files into `frontend/public/data/` plus an
archival evidence summary under `docs/evidence/ph09/`.

Usage:
    python scripts/build_x2_context.py --cache-dir <scratch_dir>
    python scripts/build_x2_context.py --fetch
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from dhara_drishti.mapping.proximity import (  # noqa: E402
    INFRA_PROXIMITY_CAVEAT,
    CorridorPolyline,
    HotspotFeatureSummary,
    aggregate_hydromet_context,
    compute_infrastructure_proximity_screening,
)

USER_AGENT = "Dhara-Drishti-Research/1.0 (https://github.com/YashMishra9/Dhara--Drishti)"
OPEN_METEO_URL = (
    "https://archive-api.open-meteo.com/v1/archive"
    "?latitude=28.55&longitude=77.06"
    "&start_date=2021-01-01&end_date=2022-12-31"
    "&daily=precipitation_sum&timezone=UTC"
)
QLEVER_ENDPOINT = "https://qlever.dev/api/osm-planet"

QLEVER_METRO_SPARQL = """
PREFIX osmkey: <https://www.openstreetmap.org/wiki/Key:>
PREFIX geo: <http://www.opengis.net/ont/geosparql#>
SELECT ?rel ?name ?route ?net ?colour ?geom WHERE {
  ?rel osmkey:route ?route .
  VALUES ?route { "subway" "light_rail" }
  ?rel osmkey:network ?net .
  FILTER(REGEX(?net, "DMRC|Delhi Metro|NMRC|Noida Metro|Rapid Metro|RRTS|Namo Bharat|NCRTC", "i"))
  OPTIONAL { ?rel osmkey:name ?name . }
  OPTIONAL { ?rel osmkey:colour ?colour . }
  ?rel geo:hasGeometry/geo:asWKT ?geom .
}
"""

QLEVER_RAIL_SPARQL = """
PREFIX osmkey: <https://www.openstreetmap.org/wiki/Key:>
PREFIX geo: <http://www.opengis.net/ont/geosparql#>
SELECT ?rel ?name ?route ?net ?geom WHERE {
  ?rel osmkey:route ?route .
  VALUES ?route { "railway" "tracks" }
  ?rel osmkey:name ?name .
  FILTER(REGEX(?name, "(Delhi|Nizamuddin|Anand Vihar|Tughlakabad|Rewari|Rohtak|RRTS|Namo Bharat)", "i"))
  OPTIONAL { ?rel osmkey:network ?net . }
  ?rel geo:hasGeometry/geo:asWKT ?geom .
}
LIMIT 50
"""

# Slight expansion around Delhi B0 WGS84 quad [76.587, 28.264, 77.620, 28.799]
CLIP_BOUNDS = (76.55, 28.23, 77.65, 28.83)

METRO_LINE_COLOURS = {
    "red line": "#ef4444",
    "yellow line": "#eab308",
    "blue line": "#3b82f6",
    "green line": "#22c55e",
    "violet line": "#8b5cf6",
    "pink line": "#ec4899",
    "magenta line": "#d946ef",
    "grey line": "#94a3b8",
    "airport express line": "#f97316",
    "aqua line": "#06b6d4",
    "rapid metrorail gurgaon": "#14b8a6",
}


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _http_get_json(url: str) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=45) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _qlever_query(sparql: str) -> list[dict[str, Any]]:
    req = urllib.request.Request(
        QLEVER_ENDPOINT,
        data=urllib.parse.urlencode({"query": sparql}).encode("utf-8"),
        headers={"User-Agent": USER_AGENT, "Accept": "application/sparql-results+json"},
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    return list(payload.get("results", {}).get("bindings", []))


def _extract_clipped_linestrings(
    wkt: str,
    bounds: tuple[float, float, float, float] = CLIP_BOUNDS,
    *,
    stride: int = 1,
) -> list[tuple[tuple[float, float], ...]]:
    """Extract LINESTRING parts inside `bounds`, splitting runs cleanly without inventing points."""
    min_lon, min_lat, max_lon, max_lat = bounds
    parts: list[tuple[tuple[float, float], ...]] = []
    idx = 0
    needle = "LINESTRING("
    while True:
        start = wkt.find(needle, idx)
        if start == -1:
            break
        end = wkt.find(")", start + len(needle))
        if end == -1:
            break
        idx = end + 1
        body = wkt[start + len(needle) : end]
        current_run: list[tuple[float, float]] = []
        tokens = body.split(",")
        for t_i, tok in enumerate(tokens):
            fields = tok.strip().split()
            if len(fields) < 2:
                continue
            lon = round(float(fields[0]), 5)
            lat = round(float(fields[1]), 5)
            inside = min_lon <= lon <= max_lon and min_lat <= lat <= max_lat
            if inside:
                is_endpoint = t_i == 0 or t_i == len(tokens) - 1
                if stride <= 1 or is_endpoint or (t_i % stride == 0):
                    if not current_run or current_run[-1] != (lon, lat):
                        current_run.append((lon, lat))
            else:
                if len(current_run) >= 2:
                    parts.append(tuple(current_run))
                current_run = []
        if len(current_run) >= 2:
            parts.append(tuple(current_run))
    return parts


def _canonical_corridor_key(name: str, route_type: str) -> str:
    """Group opposing directions (`A -> B` and `B -> A`) of the same branch together."""
    clean = name.strip()
    if "(" in clean and clean.endswith(")"):
        prefix, paren = clean.split("(", 1)
        endpoints_raw = paren[:-1]
        for sep in ("→", "=>", "–", "-"):
            if sep in endpoints_raw:
                ends = sorted(part.strip().lower() for part in endpoints_raw.split(sep, 1))
                return f"{route_type}:{prefix.strip().lower()}::{ends[0]}::{ends[1]}"
    if ":" in clean and "→" in clean:
        prefix, ends_raw = clean.split(":", 1)
        ends = sorted(part.strip().lower() for part in ends_raw.split("→", 1))
        return f"{route_type}:{prefix.strip().lower()}::{ends[0]}::{ends[1]}"
    return f"{route_type}:{clean.lower()}"


def _pick_corridor_colour(name: str, explicit_colour: str | None, route_type: str) -> str:
    if explicit_colour and explicit_colour.startswith("#") and len(explicit_colour) in (4, 7):
        return explicit_colour
    low = name.lower()
    for key, col in METRO_LINE_COLOURS.items():
        if key in low:
            return col
    if route_type == "rail":
        return "#f59e0b"
    return "#38bdf8"


def build_corridors(
    metro_rows: list[dict[str, Any]],
    rail_rows: list[dict[str, Any]],
) -> tuple[list[CorridorPolyline], dict[str, str]]:
    """Build canonical deduplicated Delhi NCR transit + surface rail corridors inside Delhi B0."""
    grouped: dict[str, tuple[int, CorridorPolyline, str]] = {}

    all_rows = [(r, "metro") for r in metro_rows] + [(r, "rail") for r in rail_rows]
    for row, kind in all_rows:
        name = str(row.get("name", {}).get("value", "")).strip()
        if not name:
            continue
        rel_id = str(row["rel"]["value"]).split("/")[-1]
        net = str(
            row.get("net", {}).get("value", "") or ("Indian Railways" if kind == "rail" else "DMRC")
        )
        wkt = str(row.get("geom", {}).get("value", ""))
        colour_raw = row.get("colour", {}).get("value")
        route_raw = str(row.get("route", {}).get("value", kind))
        ctype = (
            "light_rail" if route_raw == "light_rail" else ("metro" if kind == "metro" else "rail")
        )

        stride = 2 if kind == "rail" else 1
        parts = _extract_clipped_linestrings(wkt, CLIP_BOUNDS, stride=stride)
        if not parts:
            continue

        point_total = sum(len(seg) for seg in parts)
        if point_total < 4:
            continue

        key = _canonical_corridor_key(name, ctype)
        corridor = CorridorPolyline(
            corridor_id=f"osm_rel_{rel_id}",
            name=name.replace("→", "<->").replace("=>", "<->"),
            corridor_type=ctype,  # type: ignore[arg-type]
            network=net,
            segments_lonlat=tuple(parts),
        )
        colour = _pick_corridor_colour(name, str(colour_raw) if colour_raw else None, ctype)
        prev = grouped.get(key)
        if prev is None or point_total > prev[0]:
            grouped[key] = (point_total, corridor, colour)

    corridors = [item[1] for item in grouped.values()]
    colours = {item[1].corridor_id: item[2] for item in grouped.values()}
    corridors.sort(key=lambda c: (c.corridor_type, c.name))
    return corridors, colours


def load_verified_hotspots(
    path: Path,
) -> tuple[list[HotspotFeatureSummary], dict[str, dict[str, Any]]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    summaries: list[HotspotFeatureSummary] = []
    props_by_id: dict[str, dict[str, Any]] = {}

    for feat in payload.get("features", []):
        props = dict(feat.get("properties", {}))
        hid = str(props["hotspot_id"])
        props_by_id[hid] = props
        geom = feat.get("geometry", {})
        ring_pts: list[tuple[float, float]] = []
        gtype = geom.get("type")
        coords = geom.get("coordinates", [])
        if gtype == "Polygon" and coords:
            ring_pts = [(float(p[0]), float(p[1])) for p in coords[0]]
        elif gtype == "MultiPolygon" and coords:
            for poly in coords:
                if poly:
                    ring_pts.extend((float(p[0]), float(p[1])) for p in poly[0])

        # Decimate huge boundary polygons cleanly to <= 180 evenly spaced perimeter vertices
        if len(ring_pts) > 180:
            step = max(1, len(ring_pts) // 180)
            ring_pts = ring_pts[::step]

        summaries.append(
            HotspotFeatureSummary(
                hotspot_id=hid,
                class_name=str(props["class"]),
                centroid_lonlat=(float(props["centroid_lon"]), float(props["centroid_lat"])),
                median_vel_mmyr=float(props["median_vel_mmyr"]),
                peak_vel_mmyr=float(props["peak_vel_mmyr"]),
                area_km2=float(props["area_km2"]),
                boundary_lonlat=tuple(ring_pts),
            )
        )
    return summaries, props_by_id


def summarize_cgwb_geojson(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    trends = [
        float(f["properties"]["trend_mbgl_per_yr"])
        for f in payload.get("features", [])
        if f.get("properties", {}).get("trend_mbgl_per_yr") is not None
    ]
    depths = [
        float(f["properties"]["mean_depth_mbgl"])
        for f in payload.get("features", [])
        if f.get("properties", {}).get("mean_depth_mbgl") is not None
    ]
    rising_water_count = sum(1 for t in trends if t < 0)
    deepening_water_count = sum(1 for t in trends if t > 0)
    return {
        "well_count": len(trends),
        "source": "CGWB via India NWIC NWDP",
        "rising_water_table_wells": rising_water_count,
        "deepening_water_table_wells": deepening_water_count,
        "median_depth_mbgl": round(sorted(depths)[len(depths) // 2], 2) if depths else None,
        "min_trend_mbgl_per_yr": round(min(trends), 3) if trends else None,
        "max_trend_mbgl_per_yr": round(max(trends), 3) if trends else None,
        "note": "Negative CGWB trend (m/yr) means shallower water table (water level rising); positive trend means deeper water table (depletion).",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build verified X2 REC-6.2 context datasets.")
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=None,
        help="Optional directory with cached `qlever_delhi_metro_routes.json`, `qlever_delhi_railway_named.json`, and `open_meteo_delhi_2021_2022.json`.",
    )
    parser.add_argument(
        "--fetch",
        action="store_true",
        help="Force fresh downloads from QLever OSM Planet and Open-Meteo Archive API.",
    )
    args = parser.parse_args(argv)

    data_dir = REPO_ROOT / "frontend" / "public" / "data"
    evidence_dir = REPO_ROOT / "docs" / "evidence" / "ph09"
    evidence_dir.mkdir(parents=True, exist_ok=True)

    if args.fetch or args.cache_dir is None:
        metro_rows = _qlever_query(QLEVER_METRO_SPARQL)
        rail_rows = _qlever_query(QLEVER_RAIL_SPARQL)
        om_raw = _http_get_json(OPEN_METEO_URL)
    else:
        metro_rows = json.loads(
            (args.cache_dir / "qlever_delhi_metro_routes.json").read_text(encoding="utf-8")
        )
        rail_rows = json.loads(
            (args.cache_dir / "qlever_delhi_railway_named.json").read_text(encoding="utf-8")
        )
        om_raw = json.loads(
            (args.cache_dir / "open_meteo_delhi_2021_2022.json").read_text(encoding="utf-8")
        )

    hotspots, _ = load_verified_hotspots(data_dir / "delhi_b0_hotspots.geojson")
    corridors, corridor_colours = build_corridors(metro_rows, rail_rows)
    proximity_summary = compute_infrastructure_proximity_screening(
        corridors, hotspots, buffer_thresholds_m=(250.0, 500.0, 1000.0)
    )

    corridor_stats_by_id = {c["corridor_id"]: c for c in proximity_summary["corridors"]}
    geo_features: list[dict[str, Any]] = []
    for c in corridors:
        st = corridor_stats_by_id[c.corridor_id]
        nearest_hs = st["nearby_hotspots"][0]["hotspot_id"] if st["nearby_hotspots"] else None
        geo_features.append(
            {
                "type": "Feature",
                "properties": {
                    "corridor_id": c.corridor_id,
                    "name": c.name,
                    "corridor_type": c.corridor_type,
                    "network": c.network,
                    "colour": corridor_colours.get(c.corridor_id, "#38bdf8"),
                    "length_km": st["length_km"],
                    "min_hotspot_distance_m": st["min_hotspot_distance_m"],
                    "nearby_hotspots_within_1000m": len(st["nearby_hotspots"]),
                    "subsidence_within_250m": st["subsidence_hotspots_within_m"]["250"],
                    "subsidence_within_500m": st["subsidence_hotspots_within_m"]["500"],
                    "subsidence_within_1000m": st["subsidence_hotspots_within_m"]["1000"],
                    "uplift_within_1000m": st["uplift_hotspots_within_m"]["1000"],
                    "nearest_hotspot_id": nearest_hs,
                    "source_attribution": "OpenStreetMap contributors via QLever OSM Planet (ODbL-1.0)",
                    "disclaimer": INFRA_PROXIMITY_CAVEAT,
                },
                "geometry": {
                    "type": "MultiLineString",
                    "coordinates": [[list(pt) for pt in seg] for seg in c.segments_lonlat],
                },
            }
        )

    infra_geojson_path = data_dir / "delhi_infra_proximity.geojson"
    infra_geojson_path.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "name": "delhi_ncr_transit_and_rail_proximity_screening",
                "license": "ODbL-1.0 (OpenStreetMap contributors)",
                "bounds_wgs84": list(CLIP_BOUNDS),
                "caveat": INFRA_PROXIMITY_CAVEAT,
                "summary_counts_by_threshold_m": proximity_summary["summary_counts_by_threshold_m"],
                "features": geo_features,
            },
            separators=(",", ":"),
        ),
        encoding="utf-8",
    )

    ts_payload = json.loads((data_dir / "delhi_b0_timeseries.json").read_text(encoding="utf-8"))
    epoch_dates = list(ts_payload["dates"])
    daily = om_raw["daily"]
    well_summary = summarize_cgwb_geojson(data_dir / "cgwb.geojson")
    hydromet = aggregate_hydromet_context(
        daily["time"],
        daily["precipitation_sum"],
        epoch_dates,
        cumulative_los_mm=None,
        reference_well_summary=well_summary,
    )

    # Attach exemplar cumulative LOS trajectories for context overlay charts
    neg01 = ts_payload["hotspots"].get("NEG-01", {})
    pos01 = ts_payload["hotspots"].get("POS-01", {})
    for idx, row in enumerate(hydromet["epoch_aligned"]):
        if idx < len(neg01.get("series_mean_mm", [])):
            row["neg01_bijwasan_los_mm"] = round(float(neg01["series_mean_mm"][idx]), 2)
        if idx < len(pos01.get("series_mean_mm", [])):
            row["pos01_dwarka_los_mm"] = round(float(pos01["series_mean_mm"][idx]), 2)

    hydromet["location"] = {
        "name": "Delhi NCR B0 Study Center",
        "latitude": om_raw.get("latitude", 28.55),
        "longitude": om_raw.get("longitude", 77.06),
        "source": "Open-Meteo Historical Weather API (Copernicus ERA5)",
        "license": "CC-BY-4.0",
    }

    hydromet_path = data_dir / "delhi_monsoon_hydromet.json"
    hydromet_path.write_text(json.dumps(hydromet, indent=2), encoding="utf-8")

    evidence_payload = {
        "generated_by": "scripts/build_x2_context.py",
        "sources": {
            "osm_planet_sparql": QLEVER_ENDPOINT,
            "open_meteo_archive": OPEN_METEO_URL,
            "verified_hotspots": "frontend/public/data/delhi_b0_hotspots.geojson",
            "verified_timeseries": "frontend/public/data/delhi_b0_timeseries.json",
            "verified_cgwb": "frontend/public/data/cgwb.geojson",
        },
        "artifacts": {
            "delhi_infra_proximity_geojson": {
                "path": "frontend/public/data/delhi_infra_proximity.geojson",
                "bytes": infra_geojson_path.stat().st_size,
                "sha256": _sha256_file(infra_geojson_path),
            },
            "delhi_monsoon_hydromet_json": {
                "path": "frontend/public/data/delhi_monsoon_hydromet.json",
                "bytes": hydromet_path.stat().st_size,
                "sha256": _sha256_file(hydromet_path),
            },
        },
        "proximity_screening": proximity_summary,
        "hydromet_summary": {
            "start_date": hydromet["start_date"],
            "end_date": hydromet["end_date"],
            "day_count": hydromet["day_count"],
            "total_precip_mm": hydromet["total_precip_mm"],
            "seasonal": hydromet["seasonal"],
            "reference_well_summary": well_summary,
            "caveat": hydromet["caveat"],
        },
    }
    evidence_path = evidence_dir / "x2_infra_hydromet_summary.json"
    evidence_path.write_text(json.dumps(evidence_payload, indent=2), encoding="utf-8")

    print(
        f"Built X2 REC-6.2 assets: corridors={len(corridors)}, "
        f"infra_kb={infra_geojson_path.stat().st_size / 1024:.1f}, "
        f"hydromet_kb={hydromet_path.stat().st_size / 1024:.1f}, "
        f"precip_mm={hydromet['total_precip_mm']}"
    )
    print("Thresholds summary:", json.dumps(proximity_summary["summary_counts_by_threshold_m"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
