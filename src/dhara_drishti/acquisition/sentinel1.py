"""Metadata-only Sentinel-1 burst search and observed cadence audit."""

import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import pairwise

from dhara_drishti.config import CityConfig


@dataclass(frozen=True)
class BurstGap:
    burst_id: str
    before: date
    after: date
    days: int


@dataclass(frozen=True)
class AcquisitionInventory:
    catalog: dict
    gaps: tuple[BurstGap, ...]
    nominal_days: int
    observed_dates_by_burst: dict[str, tuple[date, ...]] | None = None


def query_sar_inventory(city: CityConfig, *, nominal_days: int = 12) -> AcquisitionInventory:
    """Report gaps over the chosen cadence for each burst, subswath and polarization."""
    if type(nominal_days) is not int or nominal_days < 1:
        raise ValueError("nominal_days must be a positive integer")
    import asf_search as asf

    w, s, e, n = city.aoi_bounds
    polygon = f"POLYGON(({w} {s},{e} {s},{e} {n},{w} {n},{w} {s}))"
    results = asf.geo_search(
        platform=[asf.PLATFORM.SENTINEL1],
        intersectsWith=polygon,
        processingLevel=[asf.PRODUCT_TYPE.BURST],
        relativeOrbit=city.relative_orbit,
        flightDirection=city.direction.upper(),
        start=city.start_date.isoformat(),
        end=(city.end_date + timedelta(days=1)).isoformat(),
    )
    catalog = results.geojson()
    dates_by_burst = defaultdict(set)
    selected = []
    for feature in catalog["features"]:
        properties = feature["properties"]
        acquisition_date = date.fromisoformat(properties["startTime"][:10])
        if not city.start_date <= acquisition_date <= city.end_date:
            continue
        scene = properties["sceneName"]
        match = re.match(r"^S1[A-Z]?_(\d+_IW[123])_\d{8}T\d{6}_([HV]{2})_", scene)
        if match is None:
            raise ValueError(f"Unrecognized ASF burst scene name: {scene}")
        key = "_".join(match.groups())
        dates_by_burst[key].add(acquisition_date)
        selected.append(feature)
    if not dates_by_burst:
        raise ValueError(f"No Sentinel-1 bursts found for {city.city_id} on the configured track")
    gaps = []
    dates_by_key = {key: tuple(sorted(dates)) for key, dates in sorted(dates_by_burst.items())}
    for burst_id, dates in dates_by_key.items():
        for before, after in pairwise(dates):
            days = (after - before).days
            if days > nominal_days:
                gaps.append(BurstGap(burst_id, before, after, days))
    catalog = {**catalog, "features": selected}
    return AcquisitionInventory(catalog, tuple(gaps), nominal_days, dates_by_key)
