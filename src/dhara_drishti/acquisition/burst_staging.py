"""Opt-in ASF burst acquisition and staging for the ISCE2 candidate."""

import json
import netrc
import os
import re
import shutil
import subprocess
import time
from dataclasses import asdict, dataclass
from datetime import date, datetime
from hashlib import sha256
from pathlib import Path

from dhara_drishti.config import CityConfig
from dhara_drishti.telemetry.manifest import write_json
from dhara_drishti.telemetry.profiler import CostLedger, profile_stage

from .manifest import Artifact, verify_artifacts
from .sentinel1 import query_sar_inventory

BURST_ID = re.compile(r"S1[A-Z]?_(\d+)_IW([123])_(\d{8})T\d{6}_(VV|HH)_[A-Z0-9]+-BURST")


@dataclass(frozen=True)
class BurstPlan:
    groups: tuple[tuple[str, ...], ...]
    dates: tuple[date, ...]
    swath: int
    polarization: str
    dem: Artifact
    dem_sidecars: tuple[Artifact, ...]
    orbits: tuple[Artifact, ...]
    aux: tuple[Artifact, ...]
    min_free_bytes: int


def load_burst_plan(raw: dict, path: Path, city: CityConfig) -> BurstPlan:
    groups = tuple(tuple(group) for group in raw["burst_groups"])
    if len(groups) < 3 or any(not group for group in groups):
        raise ValueError("Need at least three non-empty burst groups")
    dates = []
    footprint = None
    for group in groups:
        matches = [BURST_ID.fullmatch(granule) for granule in group]
        if any(match is None for match in matches):
            raise ValueError("Invalid ASF co-polarized burst granule ID")
        ids, swaths, days, polarizations = zip(*(match.groups() for match in matches))
        numbers = sorted(map(int, ids))
        if (
            len(set(swaths)) != 1
            or len(set(days)) != 1
            or len(set(polarizations)) != 1
            or numbers != list(range(numbers[0], numbers[0] + len(numbers)))
        ):
            raise ValueError(
                "Each group must contain contiguous bursts in one swath, date and polarization"
            )
        key = (tuple(numbers), int(swaths[0]), polarizations[0])
        if footprint is not None and footprint != key:
            raise ValueError("Every epoch must cover the same burst footprint and polarization")
        footprint = key
        day = datetime.strptime(days[0], "%Y%m%d").date()
        if not city.start_date <= day <= city.end_date or (dates and day <= dates[-1]):
            raise ValueError(
                "Burst groups must be ordered by unique dates in the configured window"
            )
        dates.append(day)

    def artifact(item):
        target = (path.parent / item["path"]).resolve()
        digest = item["sha256"]
        if (
            not target.is_file()
            or not target.stat().st_size
            or not re.fullmatch(r"[0-9a-f]{64}", digest)
        ):
            raise ValueError(f"Missing/empty local input or invalid SHA-256: {target}")
        return Artifact(target, digest)

    dem = artifact(raw["dem"])
    sidecars = tuple(map(artifact, raw["dem_sidecars"]))
    orbits = tuple(map(artifact, raw["orbits"]))
    aux = tuple(map(artifact, raw["aux"]))
    if {item.path for item in sidecars} != {
        Path(str(dem.path) + suffix) for suffix in (".xml", ".vrt")
    }:
        raise ValueError("Supply ISCE WGS84 DEM .xml and .vrt sidecars alongside the DEM")
    if not orbits or any(item.path.suffix.upper() != ".EOF" for item in orbits) or not aux:
        raise ValueError("Supply Sentinel-1 EOF orbits and auxiliary calibration files")
    for files in (orbits, aux):
        if len({item.path.name.casefold() for item in files}) != len(files):
            raise ValueError("Auxiliary inputs must have unique filenames within their group")
    free = raw["min_free_bytes"]
    if type(free) is not int or free <= 0:
        raise ValueError("Set a positive min_free_bytes based on the pilot stack size")
    return BurstPlan(
        groups, tuple(dates), footprint[1], footprint[2], dem, sidecars, orbits, aux, free
    )


def earthdata_configured() -> bool:
    if os.getenv("EARTHDATA_USERNAME") and os.getenv("EARTHDATA_PASSWORD"):
        return True
    try:
        credentials = netrc.netrc().authenticators("urs.earthdata.nasa.gov")
        return bool(credentials and credentials[0] and credentials[2])
    except (OSError, netrc.NetrcParseError):
        return False


def repackage(executable: str, granules: tuple[str, ...], target: Path) -> Path:
    for attempt in range(3):
        with subprocess.Popen(
            [executable, *granules, "--output-dir", str(target)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            errors="replace",
        ) as process:
            _, stderr = process.communicate()
        if process.returncode == 0:
            break
        if not re.search(
            r"\b5\d\d (?:Server Error|Service Unavailable|Bad Gateway|Gateway Timeout)",
            stderr,
            re.I,
        ):
            raise RuntimeError(
                f"burst2safe exited {process.returncode}; check Earthdata access and burst IDs"
            )
        if attempt == 2:
            raise RuntimeError("burst2safe HTTP 5xx persisted after three attempts")
        for child in target.glob("*.SAFE"):
            shutil.rmtree(child)
        time.sleep(2**attempt)
    safes = list(target.glob("*.SAFE"))
    if len(safes) != 1 or not (safes[0] / "manifest.safe").is_file():
        raise ValueError("Expected one SAFE with manifest.safe per acquisition")
    if not list((safes[0] / "measurement").glob("*.tiff")) or not list(
        (safes[0] / "annotation").glob("*.xml")
    ):
        raise ValueError("Burst SAFE is missing measurement TIFFs or annotation XML")
    return safes[0]


def stage_bursts(plan: BurstPlan, city: CityConfig, root: Path, ledger: CostLedger) -> Path:
    executable = shutil.which("burst2safe")
    if not earthdata_configured() or executable is None:
        raise RuntimeError(
            "Set Earthdata username/password or ~/.netrc and install burst2safe on PATH"
        )
    if shutil.disk_usage(root.parent).free < plan.min_free_bytes:
        raise OSError("Free space below min_free_bytes")
    with profile_stage("asf_catalog", root.parent, ledger, module_id="MOD-03"):
        inventory = query_sar_inventory(city)
        ids = {feature["properties"]["sceneName"] for feature in inventory.catalog["features"]}
        missing = set().union(*map(set, plan.groups)) - ids
        if missing:
            raise ValueError(
                f"Selected bursts absent from city/track ASF inventory: {sorted(missing)}"
            )
        verify_artifacts((plan.dem, *plan.dem_sidecars, *plan.orbits, *plan.aux))
    root.mkdir()
    ledger.raw_download_gb = None  # burst2safe does not report transport byte totals.
    with profile_stage(
        "authenticated_burst_staging", root, ledger, module_id="MOD-03", kind="combined_staging"
    ):
        for day, group in zip(plan.dates, plan.groups):
            target = root / day.isoformat()
            target.mkdir()
            repackage(executable, group, target)
    with profile_stage("fingerprint_staged_bursts", root, ledger, module_id="MOD-03"):
        files = []
        for path in sorted(root.rglob("*")):
            if path.is_file():
                with path.open("rb") as file:
                    digest = sha256()
                    for data in iter(lambda: file.read(1024 * 1024), b""):
                        digest.update(data)
                if not path.stat().st_size:
                    raise ValueError(f"Empty staged artifact: {path}")
                files.append(
                    {"path": path.relative_to(root).as_posix(), "sha256": digest.hexdigest()}
                )
        write_json(
            root / "acquisition_manifest.json",
            {
                "files": files,
                "burst_groups": plan.groups,
                "nominal_days": inventory.nominal_days,
                "gaps": json.loads(
                    json.dumps([asdict(gap) for gap in inventory.gaps], default=str)
                ),
                "staged_bytes": sum((root / item["path"]).stat().st_size for item in files),
                "download_bytes": None,
            },
        )
    return root
