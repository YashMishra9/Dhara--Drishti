"""Inventory public Sentinel-1 IW VV bursts over the three PH-02 audit boxes."""

import argparse
import csv
import json
import re
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests
from shapely.geometry import Polygon, box, shape
from shapely.ops import unary_union

AOIS = {
    "delhi_ncr": (77.00, 28.48, 77.13, 28.62),
    "kolkata": (88.30, 22.47, 88.45, 22.63),
    "ahmedabad": (72.50, 22.95, 72.65, 23.10),
}
START = date(2021, 1, 1)
END = date(2026, 12, 7)
CDSE = "https://catalogue.dataspace.copernicus.eu/odata/v1/Bursts"
LICSAR = "https://cometarchive.leeds.ac.uk/licsar/LiCSAR_portal.html"
INVENTORY_FIELDS = (
    "city",
    "provider",
    "direction",
    "track",
    "platform",
    "orbit",
    "day",
    "start_utc",
    "burst_id",
    "catalog_id",
    "parent_scene",
    "full_aoi",
)


def asf_rows(aoi, start, end):
    import asf_search as asf

    return asf.geo_search(
        platform=[asf.PLATFORM.SENTINEL1],
        intersectsWith=aoi.wkt,
        processingLevel=[asf.PRODUCT_TYPE.BURST],
        start=f"{start}T00:00:00Z",
        end=f"{end}T23:59:59Z",
    ).geojson()["features"]


def cdse_rows(aoi, start, end):
    filters = [
        f"OData.CSC.Intersects(area=geography'SRID=4326;{aoi.wkt}')",
        f"ContentDate/Start ge {start}T00:00:00.000Z",
        f"ContentDate/Start lt {end + timedelta(days=1)}T00:00:00.000Z",
        "ParentProductType eq 'IW_SLC__1S'",
        "PolarisationChannels eq 'VV'",
    ]
    url = CDSE
    params = {
        "$filter": " and ".join(filters),
        "$count": "true",
        "$top": 1000,
        "$orderby": "ContentDate/Start asc,Id asc",
    }
    rows = []
    expected = None
    with requests.Session() as session:
        while url:
            response = session.get(url, params=params, timeout=120)
            response.raise_for_status()
            page = response.json()
            if expected is None:
                expected = page["@odata.count"]
            rows.extend(page["value"])
            url = page.get("@odata.nextLink")
            params = None
    unique_count = len({row["Id"] for row in rows})
    if len(rows) != expected or unique_count != expected:
        raise ValueError(
            f"CDSE expected {expected} bursts, got {len(rows)} rows ({unique_count} unique)"
        )
    return rows


def normalized_asf(feature):
    row = feature["properties"]
    if row["polarization"] != "VV":
        return None
    return (
        row["flightDirection"],
        row["pathNumber"],
        row["platform"][-1],
        row["orbit"],
        row["startTime"],
        row["burst"]["fullBurstID"],
        row["sceneName"],
        row["url"].split("/")[-4] + ".SAFE",
        shape(feature["geometry"]),
    )


def normalized_cdse(row):
    parent = row["ParentProductName"]
    orbit = int(re.search(r"_(\d{6})_[0-9A-F]{6}_[0-9A-F]{4}(?:\.SAFE)?$", parent)[1])
    track = row["RelativeOrbitNumber"]
    footprint = row.get("GeoFootprint")
    return (
        row["OrbitDirection"],
        track,
        row["PlatformSerialIdentifier"],
        orbit,
        row["ContentDate"]["Start"],
        f"{track:03d}_{row['BurstId']:06d}_{row['SwathIdentifier']}",
        row["Name"],
        parent + ".SAFE" if not parent.endswith(".SAFE") else parent,
        shape(footprint) if footprint else None,
    )


def inventory(city, provider, aoi, records):
    acquisitions = defaultdict(dict)
    for record in records:
        if record is None:
            continue
        direction, track, platform, orbit, start, _, item_id, _, _ = record
        acquisitions[direction, track, platform, orbit, start[:10]][item_id] = record
    for key, items in sorted(acquisitions.items()):
        footprints = [record[-1] for record in items.values() if record[-1] is not None]
        coverage = (
            "unknown"
            if len(footprints) != len(items)
            else "yes"
            if unary_union(footprints).covers(aoi)
            else "no"
        )
        for record in sorted(items.values(), key=lambda row: row[6]):
            yield (city, provider, *key, *record[4:-1], coverage)


def write_csv(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def acquisition_gaps(rows):
    days = defaultdict(set)
    for city, provider, direction, track, platform, _, day, *_, coverage in rows:
        days[city, provider, direction, track, platform, "intersects"].add(day)
        if coverage == "yes":
            days[city, provider, direction, track, platform, "full_aoi"].add(day)
    for key, values in sorted(days.items()):
        epochs = sorted(map(date.fromisoformat, values))
        for earlier, later in zip(epochs, epochs[1:]):
            interval = (later - earlier).days
            if interval > 12:
                nominal = (
                    " ".join(
                        str(earlier + timedelta(days=offset)) for offset in range(12, interval, 12)
                    )
                    if interval % 12 == 0
                    else ""
                )
                yield (*key, earlier, later, interval, nominal)


def licsar_frames(html):
    widget = re.search(r"<script[^>]+data-for=[^>]+>(.*?)</script>", html, re.S)
    layers = json.loads(widget[1])["x"]["calls"]
    seen = set()
    for layer in layers:
        if layer["method"] != "addPolygons":
            continue
        for parts, popup in zip(layer["args"][0], layer["args"][4], strict=True):
            frame = re.search(r"Frame ID:([0-9A-Z_]+)", popup)[1]
            if frame in seen:
                continue
            seen.add(frame)

            def ring(item):
                return list(zip(item["lng"], item["lat"], strict=True))

            geometry = unary_union(
                [
                    Polygon(ring(part[0]), [ring(hole) for hole in part[1:]]).buffer(0)
                    for part in parts
                ]
            )
            fields = (
                re.search(r"Products:(\d+)", popup)[1],
                re.search(r"Epochs processed \(%\):(\d+)", popup)[1],
                re.search(r"Maximum network length \(years\):([\d.]+)", popup)[1],
                re.search(r"Download:<a href='([^']+)'", popup)[1],
            )
            for city, bounds in AOIS.items():
                aoi = box(*bounds)
                if geometry.intersects(aoi):
                    yield (city, frame, geometry.covers(aoi), *fields)


def licsar_epochs(frame):
    city, name, _, *_, directory = frame
    url = directory + "epochs/"
    response = requests.get(url, timeout=60)
    response.raise_for_status()
    dates = sorted(set(re.findall(r'href=["\'](\d{8})/?["\']', response.text)))
    if not dates:
        raise ValueError(f"No dated LiCSAR directories listed for {name}")
    return [(city, name, datetime.strptime(day, "%Y%m%d").date()) for day in dates]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--end", type=date.fromisoformat, default=END)
    args = parser.parse_args()
    if not START <= args.end <= datetime.now(timezone.utc).date():
        parser.error("end must be between the audit start and the current UTC date")
    args.output.mkdir(parents=True, exist_ok=True)

    def query(job):
        city, provider = job
        aoi = box(*AOIS[city])
        if provider == "ASF":
            records = map(normalized_asf, asf_rows(aoi, START, args.end))
        else:
            records = map(normalized_cdse, cdse_rows(aoi, START, args.end))
        return list(inventory(city, provider, aoi, records))

    jobs = [(city, provider) for city in AOIS for provider in ("ASF", "CDSE")]
    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        rows = sorted(row for group in pool.map(query, jobs) for row in group)
    write_csv(args.output / "bursts.csv", INVENTORY_FIELDS, rows)
    write_csv(
        args.output / "gaps.csv",
        (*INVENTORY_FIELDS[:5], "coverage", "earlier", "later", "days", "nominal_missing_days"),
        acquisition_gaps(rows),
    )
    response = requests.get(LICSAR, timeout=120)
    response.raise_for_status()
    frames = sorted(licsar_frames(response.text))
    write_csv(
        args.output / "licsar_frames.csv",
        (
            "city",
            "frame",
            "full_aoi",
            "portal_products",
            "portal_epochs_pct",
            "portal_max_network_years",
            "product_directory",
        ),
        frames,
    )
    with ThreadPoolExecutor() as pool:
        epochs = [row for group in pool.map(licsar_epochs, frames) for row in group]
    write_csv(args.output / "licsar_epochs.csv", ("city", "frame", "day"), epochs)


if __name__ == "__main__":
    main()
