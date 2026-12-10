"""Audit CGWB groundwater monitoring well availability and density for PH-02.

Queries or reads official Central Ground Water Board (CGWB) CSV datasets from
the National Water Informatics Centre (NWIC) National Water Data Portal
(https://nwdp.nwic.gov.in) over strictly verified TLS, and summarizes well
counts, unique coordinate clusters, spatial density (/100 km^2), and
2021-2022 vs 2023-2025 temporal coverage for the Delhi NCR, Ahmedabad, and
Kolkata audit boxes.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import socket
import ssl
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    import certifi
except ImportError:  # pragma: no cover - optional in bare stdlib envs
    certifi = None  # type: ignore[assignment]


@dataclass(frozen=True)
class AuditBox:
    """Bounding box for CGWB spatial well-density audit."""

    city: str
    box_id: str
    scope: str
    west: float
    south: float
    east: float
    north: float
    states: tuple[str, ...]


AUDIT_BOXES: tuple[AuditBox, ...] = (
    AuditBox(
        "delhi_ncr", "delhi_ncr_pilot_sw", "pilot_aoi", 77.00, 28.48, 77.13, 28.62, ("DL", "HR")
    ),
    AuditBox(
        "delhi_ncr", "delhi_ncr_metro", "metro_context", 76.84, 28.40, 77.35, 28.88, ("DL", "HR")
    ),
    AuditBox("ahmedabad", "ahmedabad_audit", "audit_box", 72.50, 22.95, 72.65, 23.10, ("GJ",)),
    AuditBox("ahmedabad", "ahmedabad_metro", "metro_context", 72.45, 22.90, 72.70, 23.15, ("GJ",)),
    AuditBox("kolkata", "kolkata_audit", "audit_box", 88.30, 22.47, 88.45, 22.63, ("WB",)),
    AuditBox("kolkata", "kolkata_metro", "metro_context", 88.25, 22.42, 88.50, 22.68, ("WB",)),
)


@dataclass(frozen=True)
class NwdpResourceSpec:
    """Canonical NWDP CKAN resource metadata for CGWB CSV exports."""

    resource_key: str
    mode: str
    state_code: str
    local_aliases: tuple[str, ...]
    url: str
    package_id: str
    resource_id: str


NWDP_RESOURCES: tuple[NwdpResourceSpec, ...] = (
    NwdpResourceSpec(
        resource_key="manual_dl_2021_2025",
        mode="manual_quarterly",
        state_code="DL",
        local_aliases=("gwl_manual_quarterly_cgwb_dl_2021_2025.csv", "manual_dl_2021_2025.csv"),
        url=(
            "https://nwdp.nwic.gov.in/dataset/956add67-cba9-41a5-9d5c-96d73db44aef/"
            "resource/f9d6022f-934e-4835-a0ff-8abd30d20ed9/download/gwl_manual_quarterly_cgwb_dl_2021_2025.csv"
        ),
        package_id="956add67-cba9-41a5-9d5c-96d73db44aef",
        resource_id="f9d6022f-934e-4835-a0ff-8abd30d20ed9",
    ),
    NwdpResourceSpec(
        resource_key="manual_hr_2021_2025",
        mode="manual_quarterly",
        state_code="HR",
        local_aliases=("gwl_manual_quarterly_cgwb_hr_2021_2025.csv", "manual_hr_2021_2025.csv"),
        url=(
            "https://nwdp.nwic.gov.in/dataset/956add67-cba9-41a5-9d5c-96d73db44aef/"
            "resource/62fe9597-ddd1-4372-a7f5-bd62481beab3/download/gwl_manual_quarterly_cgwb_hr_2021_2025.csv"
        ),
        package_id="956add67-cba9-41a5-9d5c-96d73db44aef",
        resource_id="62fe9597-ddd1-4372-a7f5-bd62481beab3",
    ),
    NwdpResourceSpec(
        resource_key="manual_gj_2021_2025",
        mode="manual_quarterly",
        state_code="GJ",
        local_aliases=("gwl_manual_quarterly_cgwb_gj_2021_2025.csv", "manual_gj_2021_2025.csv"),
        url=(
            "https://nwdp.nwic.gov.in/dataset/956add67-cba9-41a5-9d5c-96d73db44aef/"
            "resource/ef17ded9-be74-48e6-9359-f3a19daeea4a/download/gwl_manual_quarterly_cgwb_gj_2021_2025.csv"
        ),
        package_id="956add67-cba9-41a5-9d5c-96d73db44aef",
        resource_id="ef17ded9-be74-48e6-9359-f3a19daeea4a",
    ),
    NwdpResourceSpec(
        resource_key="manual_wb_2021_2025",
        mode="manual_quarterly",
        state_code="WB",
        local_aliases=("gwl_manual_quarterly_cgwb_wb_2021_2025.csv", "manual_wb_2021_2025.csv"),
        url=(
            "https://nwdp.nwic.gov.in/dataset/956add67-cba9-41a5-9d5c-96d73db44aef/"
            "resource/69032f56-0a2c-404b-ad55-b6ae8e1e0df5/download/gwl_manual_quarterly_cgwb_wb_2021_2025.csv"
        ),
        package_id="956add67-cba9-41a5-9d5c-96d73db44aef",
        resource_id="69032f56-0a2c-404b-ad55-b6ae8e1e0df5",
    ),
    NwdpResourceSpec(
        resource_key="tel_dl_2021_2025",
        mode="telemetry_6hourly",
        state_code="DL",
        local_aliases=("gwl_tel_6_hourly_cgwb_dl_2021_2025.csv", "tel_dl_2021_2025.csv"),
        url=(
            "https://nwdp.nwic.gov.in/dataset/3782ba15-9b12-46a8-ae44-410b1f84020e/"
            "resource/9d2e7887-084c-458c-a6c8-29a280de2b19/download/gwl_tel_6_hourly_cgwb_dl_2021_2025.csv"
        ),
        package_id="3782ba15-9b12-46a8-ae44-410b1f84020e",
        resource_id="9d2e7887-084c-458c-a6c8-29a280de2b19",
    ),
    NwdpResourceSpec(
        resource_key="tel_gj_2021_2025",
        mode="telemetry_6hourly",
        state_code="GJ",
        local_aliases=("gwl_tel_6_hourly_cgwb_gj_2021_2025.csv", "tel_gj_2021_2025.csv"),
        url=(
            "https://nwdp.nwic.gov.in/dataset/3782ba15-9b12-46a8-ae44-410b1f84020e/"
            "resource/6ea9ef6b-8a90-47d0-bd12-ac90272a2650/download/gwl_tel_6_hourly_cgwb_gj_2021_2025.csv"
        ),
        package_id="3782ba15-9b12-46a8-ae44-410b1f84020e",
        resource_id="6ea9ef6b-8a90-47d0-bd12-ac90272a2650",
    ),
    NwdpResourceSpec(
        resource_key="tel_wb_2021_2025",
        mode="telemetry_6hourly",
        state_code="WB",
        local_aliases=("gwl_tel_6_hourly_cgwb_wb_2021_2025.csv", "tel_wb_2021_2025.csv"),
        url=(
            "https://nwdp.nwic.gov.in/dataset/3782ba15-9b12-46a8-ae44-410b1f84020e/"
            "resource/44852272-b1f8-46a9-8198-2d00c6afac12/download/gwl_tel_6_hourly_cgwb_wb_2021_2025.csv"
        ),
        package_id="3782ba15-9b12-46a8-ae44-410b1f84020e",
        resource_id="44852272-b1f8-46a9-8198-2d00c6afac12",
    ),
)

STATION_FIELDS: tuple[str, ...] = (
    "city",
    "box_id",
    "scope",
    "source_mode",
    "state_code",
    "station_name",
    "district",
    "lat",
    "lon",
    "coord_cluster_4dp",
    "rows",
    "valid_obs",
    "valid_2021_2022",
    "valid_2023_2025",
    "min_date",
    "max_date",
)

_DATETIME_FORMATS: tuple[str, ...] = (
    "%d-%m-%Y %H:%M",
    "%d-%m-%Y %H:%M:%S",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d",
)


def box_area_km2(bounds: tuple[float, float, float, float]) -> float:
    """Approximate WGS84 bounding-box area in km^2 at mid-latitude."""
    west, south, east, north = bounds
    mid_lat = 0.5 * (south + north)
    dx_km = (east - west) * 111.320 * math.cos(math.radians(mid_lat))
    dy_km = (north - south) * 110.574
    return dx_km * dy_km


def parse_cgwb_datetime(raw: str | None) -> datetime | None:
    """Parse CGWB acquisition timestamps (`DD-MM-YYYY HH:MM` or ISO)."""
    text = (raw or "").strip()
    if not text:
        return None
    for fmt in _DATETIME_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def _is_finite_float(raw: str | None) -> bool:
    text = (raw or "").strip()
    if not text:
        return False
    try:
        return math.isfinite(float(text))
    except ValueError:
        return False


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _detect_value_column(fieldnames: list[str] | tuple[str, ...] | None) -> str:
    if not fieldnames:
        raise ValueError("CSV header missing")
    for col in fieldnames:
        low = col.lower()
        if "groundwater level" in low or "water level" in low:
            return col
    raise ValueError(f"Could not identify groundwater level column in {fieldnames!r}")


def audit_cgwb_csv(
    path: Path,
    spec: NwdpResourceSpec,
    boxes: tuple[AuditBox, ...] = AUDIT_BOXES,
    *,
    compute_sha256: bool = True,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Summarize state-wide and per-box well coverage from one NWDP CGWB CSV."""
    stations: dict[str, dict[str, Any]] = {}
    years_all: dict[int, int] = {}
    total_rows = 0
    invalid_coord_rows = 0

    with path.open("r", encoding="utf-8", errors="replace", newline="") as fh:
        reader = csv.DictReader(fh)
        val_col = _detect_value_column(reader.fieldnames)
        for row in reader:
            total_rows += 1
            sid = (row.get("Station") or "").strip()
            if not sid:
                continue
            try:
                lat = float(row.get("Latitude") or "")
                lon = float(row.get("Longitude") or "")
            except ValueError:
                invalid_coord_rows += 1
                continue
            if not (math.isfinite(lat) and math.isfinite(lon)):
                invalid_coord_rows += 1
                continue

            dt = parse_cgwb_datetime(row.get("Data Acquisition Time"))
            valid_val = _is_finite_float(row.get(val_col))
            if dt is not None:
                years_all[dt.year] = years_all.get(dt.year, 0) + 1

            entry = stations.get(sid)
            if entry is None:
                entry = {
                    "station_name": sid,
                    "district": (row.get("District") or "").strip(),
                    "lat": lat,
                    "lon": lon,
                    "rows": 0,
                    "valid_obs": 0,
                    "valid_2021_2022": 0,
                    "valid_2023_2025": 0,
                    "min_dt": dt,
                    "max_dt": dt,
                }
                stations[sid] = entry
            entry["rows"] += 1
            if valid_val:
                entry["valid_obs"] += 1
                if dt is not None:
                    if 2021 <= dt.year <= 2022:
                        entry["valid_2021_2022"] += 1
                    elif 2023 <= dt.year <= 2025:
                        entry["valid_2023_2025"] += 1
            if dt is not None:
                if entry["min_dt"] is None or dt < entry["min_dt"]:
                    entry["min_dt"] = dt
                if entry["max_dt"] is None or dt > entry["max_dt"]:
                    entry["max_dt"] = dt

    box_summaries: dict[str, dict[str, Any]] = {}
    station_rows: list[dict[str, Any]] = []
    for box in boxes:
        if spec.state_code not in box.states:
            continue
        area = box_area_km2((box.west, box.south, box.east, box.north))
        matched = [
            entry
            for entry in stations.values()
            if box.south <= entry["lat"] <= box.north and box.west <= entry["lon"] <= box.east
        ]
        matched.sort(key=lambda item: item["station_name"])
        unique_coords_all = {f"{item['lat']:.4f},{item['lon']:.4f}" for item in matched}
        active_21_22 = [item for item in matched if item["valid_2021_2022"] > 0]
        unique_coords_21_22 = {f"{item['lat']:.4f},{item['lon']:.4f}" for item in active_21_22}
        active_23_25 = [item for item in matched if item["valid_2023_2025"] > 0]

        box_summaries[box.box_id] = {
            "city": box.city,
            "scope": box.scope,
            "bounds": [box.west, box.south, box.east, box.north],
            "area_km2": round(area, 2),
            "station_names": len(matched),
            "unique_coord_clusters_4dp": len(unique_coords_all),
            "density_stations_per_100km2": round(len(matched) / area * 100.0, 2),
            "density_unique_coords_per_100km2": round(len(unique_coords_all) / area * 100.0, 2),
            "active_2021_2022_stations": len(active_21_22),
            "active_2021_2022_unique_coords": len(unique_coords_21_22),
            "density_2021_2022_per_100km2": round(len(active_21_22) / area * 100.0, 2),
            "active_2023_2025_stations": len(active_23_25),
            "valid_obs_total": sum(item["valid_obs"] for item in matched),
            "valid_obs_2021_2022": sum(item["valid_2021_2022"] for item in matched),
            "valid_obs_2023_2025": sum(item["valid_2023_2025"] for item in matched),
        }
        for item in matched:
            station_rows.append(
                {
                    "city": box.city,
                    "box_id": box.box_id,
                    "scope": box.scope,
                    "source_mode": spec.mode,
                    "state_code": spec.state_code,
                    "station_name": item["station_name"],
                    "district": item["district"],
                    "lat": f"{item['lat']:.5f}",
                    "lon": f"{item['lon']:.5f}",
                    "coord_cluster_4dp": f"{item['lat']:.4f},{item['lon']:.4f}",
                    "rows": item["rows"],
                    "valid_obs": item["valid_obs"],
                    "valid_2021_2022": item["valid_2021_2022"],
                    "valid_2023_2025": item["valid_2023_2025"],
                    "min_date": item["min_dt"].strftime("%Y-%m-%d") if item["min_dt"] else "",
                    "max_date": item["max_dt"].strftime("%Y-%m-%d") if item["max_dt"] else "",
                }
            )

    resource_report: dict[str, Any] = {
        "resource_key": spec.resource_key,
        "mode": spec.mode,
        "state_code": spec.state_code,
        "url": spec.url,
        "package_id": spec.package_id,
        "resource_id": spec.resource_id,
        "filename": path.name,
        "bytes": path.stat().st_size,
        "sha256": _file_sha256(path) if compute_sha256 else None,
        "total_rows": total_rows,
        "invalid_coord_rows": invalid_coord_rows,
        "unique_geocoded_stations": len(stations),
        "rows_by_year": {str(yr): cnt for yr, cnt in sorted(years_all.items())},
        "boxes": box_summaries,
    }
    return resource_report, station_rows


def _combine_city_box_summaries(
    resources: list[dict[str, Any]], station_rows: list[dict[str, Any]]
) -> dict[str, Any]:
    """Compute city+box rollups across multiple states (e.g. DL + HR) and modes."""
    combined: dict[str, Any] = {}
    for box in AUDIT_BOXES:
        area = box_area_km2((box.west, box.south, box.east, box.north))
        by_mode: dict[str, Any] = {}
        for mode in ("manual_quarterly", "telemetry_6hourly"):
            mode_rows = [
                r for r in station_rows if r["box_id"] == box.box_id and r["source_mode"] == mode
            ]
            names = {r["station_name"] for r in mode_rows}
            coords = {r["coord_cluster_4dp"] for r in mode_rows}
            act_21_22 = {r["station_name"] for r in mode_rows if int(r["valid_2021_2022"]) > 0}
            coords_21_22 = {
                r["coord_cluster_4dp"] for r in mode_rows if int(r["valid_2021_2022"]) > 0
            }
            act_23_25 = {r["station_name"] for r in mode_rows if int(r["valid_2023_2025"]) > 0}
            by_mode[mode] = {
                "states_included": [
                    res["state_code"]
                    for res in resources
                    if res["mode"] == mode and box.box_id in res["boxes"]
                ],
                "station_names": len(names),
                "unique_coord_clusters_4dp": len(coords),
                "density_stations_per_100km2": round(len(names) / area * 100.0, 2),
                "density_unique_coords_per_100km2": round(len(coords) / area * 100.0, 2),
                "active_2021_2022_stations": len(act_21_22),
                "active_2021_2022_unique_coords": len(coords_21_22),
                "density_2021_2022_per_100km2": round(len(act_21_22) / area * 100.0, 2),
                "active_2023_2025_stations": len(act_23_25),
            }
        all_rows = [r for r in station_rows if r["box_id"] == box.box_id]
        union_coords = {r["coord_cluster_4dp"] for r in all_rows}
        union_21_22_coords = {
            r["coord_cluster_4dp"] for r in all_rows if int(r["valid_2021_2022"]) > 0
        }
        combined[box.box_id] = {
            "city": box.city,
            "scope": box.scope,
            "bounds": [box.west, box.south, box.east, box.north],
            "area_km2": round(area, 2),
            "by_mode": by_mode,
            "union_unique_coord_clusters_4dp": len(union_coords),
            "union_density_coords_per_100km2": round(len(union_coords) / area * 100.0, 2),
            "union_2021_2022_coord_clusters": len(union_21_22_coords),
        }
    return combined


def probe_tls_endpoints() -> list[dict[str, Any]]:
    """Run read-only strict TLS verification checks without any verify bypass."""
    probes = [
        ("indiawris_certifi", "https://indiawris.gov.in/wris/", "certifi"),
        ("indiawris_os_default", "https://indiawris.gov.in/wris/", "os_default"),
        ("nwdp_certifi", "https://nwdp.nwic.gov.in/api/3/action/status_show", "certifi"),
        ("nwdp_os_default", "https://nwdp.nwic.gov.in/api/3/action/status_show", "os_default"),
    ]
    results: list[dict[str, Any]] = []
    for name, url, trust_mode in probes:
        if trust_mode == "certifi":
            if certifi is None:
                results.append(
                    {
                        "probe": name,
                        "url": url,
                        "trust_mode": trust_mode,
                        "status": "SKIPPED_NO_CERTIFI",
                    }
                )
                continue
            ctx = ssl.create_default_context(cafile=certifi.where())
        else:
            ctx = ssl.create_default_context()
        try:
            with urllib.request.urlopen(url, timeout=15, context=ctx) as resp:
                results.append(
                    {
                        "probe": name,
                        "url": url,
                        "trust_mode": trust_mode,
                        "status": f"HTTP_{resp.status}",
                    }
                )
        except (urllib.error.URLError, ssl.SSLError, TimeoutError, socket.error) as exc:
            results.append(
                {
                    "probe": name,
                    "url": url,
                    "trust_mode": trust_mode,
                    "status": "ERROR",
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                }
            )
    return results


def _resolve_local_csv(input_dir: Path, spec: NwdpResourceSpec, *, fetch: bool) -> Path | None:
    for alias in spec.local_aliases:
        candidate = input_dir / alias
        if candidate.is_file():
            return candidate
    if not fetch:
        return None
    input_dir.mkdir(parents=True, exist_ok=True)
    target = input_dir / spec.local_aliases[0]
    ctx = (
        ssl.create_default_context(cafile=certifi.where())
        if certifi is not None
        else ssl.create_default_context()
    )
    req = urllib.request.Request(spec.url, headers={"User-Agent": "Dhara-Drishti-CGWB-Audit/1.0"})
    with urllib.request.urlopen(req, timeout=120, context=ctx) as resp, target.open("wb") as out:
        while True:
            chunk = resp.read(1024 * 1024)
            if not chunk:
                break
            out.write(chunk)
    return target


def run_audit(
    input_dir: Path,
    output_dir: Path,
    *,
    fetch: bool = False,
    probe_tls: bool = False,
) -> dict[str, Any]:
    """Run CGWB multi-city audit and write JSON + CSV evidence artifacts."""
    output_dir.mkdir(parents=True, exist_ok=True)
    resource_reports: list[dict[str, Any]] = []
    all_station_rows: list[dict[str, Any]] = []
    missing_resources: list[str] = []

    for spec in NWDP_RESOURCES:
        csv_path = _resolve_local_csv(input_dir, spec, fetch=fetch)
        if csv_path is None:
            missing_resources.append(spec.resource_key)
            continue
        rep, s_rows = audit_cgwb_csv(csv_path, spec)
        resource_reports.append(rep)
        all_station_rows.extend(s_rows)

    all_station_rows.sort(
        key=lambda r: (r["city"], r["box_id"], r["source_mode"], r["state_code"], r["station_name"])
    )

    stations_csv_path = output_dir / "cgwb_stations_in_boxes.csv"
    with stations_csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=STATION_FIELDS)
        writer.writeheader()
        writer.writerows(all_station_rows)

    payload: dict[str, Any] = {
        "schema_version": "1.0",
        "source_portal": {
            "primary_api_portal": "https://nwdp.nwic.gov.in",
            "web_portal": "https://indiawris.gov.in/wris/",
            "organization": "CGWB (Central Ground Water Board) via NWIC (Ministry of Jal Shakti, Govt. of India)",
            "license_title": "Other (Open)",
            "license_id": "other-open",
            "isopen": True,
            "copyright_policy_url": "https://nwdp.nwic.gov.in/footer/copyrightPolicy",
            "data_unit": "m_bgl",
            "tls_resolution_note": (
                "indiawris.gov.in omits its Sectigo intermediate CA in the TLS handshake, causing strict "
                "certifi/OpenSSL verification failure (unable to get local issuer certificate) and returns "
                "HTTP 404 on /swagger-ui/index.html. NWIC National Water Data Portal (nwdp.nwic.gov.in) "
                "serves the same official CGWB CSV exports and CKAN API with a complete TLS chain verified "
                "by both certifi and OS trust stores."
            ),
        },
        "audit_boxes": [asdict(box) for box in AUDIT_BOXES],
        "missing_resources": missing_resources,
        "tls_probes": probe_tls_endpoints() if probe_tls else [],
        "resources": resource_reports,
        "city_box_summary": _combine_city_box_summaries(resource_reports, all_station_rows),
    }
    audit_json_path = output_dir / "cgwb_well_audit.json"
    audit_json_path.write_text(
        json.dumps(payload, indent=2, sort_keys=False) + "\n", encoding="utf-8"
    )
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input-dir", type=Path, required=True, help="Directory with NWDP CGWB CSV exports"
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("docs/evidence/ph02"),
        help="Output directory for compact JSON + CSV evidence artifacts",
    )
    parser.add_argument(
        "--fetch", action="store_true", help="Fetch missing CGWB CSVs from NWDP over verified TLS"
    )
    parser.add_argument(
        "--probe-tls",
        action="store_true",
        help="Record live strict-TLS checks on India-WRIS & NWDP",
    )
    args = parser.parse_args(argv)
    run_audit(args.input_dir, args.output_dir, fetch=args.fetch, probe_tls=args.probe_tls)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
